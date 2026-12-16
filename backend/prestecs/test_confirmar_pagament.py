"""Tests de la confirmació del pagament i la creació de la comanda (US29-T3).

Els avisos del webhook se signen com ho fa Stripe (HMAC-SHA256 amb el secret del
webhook), així que també es prova la verificació real de la signatura. Les
crides a Stripe (sessions i devolucions) són falses: vegeu `conftest.py`.
"""

import hashlib
import hmac
import json
import time
from decimal import Decimal

import pytest
import stripe
from django.test import override_settings
from rest_framework.test import APIClient

from cataleg.models import ExemplarBiblioteca, Llibre
from prestecs.models import Comanda, Notificacio, Pagament
from prestecs.serveis import MOTIU_SENSE_ESTOC_PAGAT, text_notificacio
from usuaris.models import Biblioteca, Usuari

pytestmark = pytest.mark.django_db

URL_PAGAMENTS = "/api/prestecs/pagaments/"
URL_WEBHOOK = "/api/prestecs/pagaments/webhook/"
SECRET = "whsec_secret_de_prova"


@pytest.fixture(autouse=True)
def secret_del_webhook(settings):
    settings.STRIPE_WEBHOOK_SECRET = SECRET


def crea_usuari(correu, rol=Usuari.Role.USUARI, adreca="C/ Major 1"):
    return Usuari.objects.create_user(
        correu,
        "Llibres-de-tardor-24",
        {"name": correu.split("@")[0], "address": adreca, "library_card_number": correu, "role": rol},
    )


def client_de(usuari):
    client = APIClient()
    client.force_authenticate(usuari)
    return client


@pytest.fixture
def lector():
    return crea_usuari("lector@example.com", adreca="C/ de la Muntanya 12, Barcelona")


@pytest.fixture
def biblioteca():
    usuari = crea_usuari("biblioteca@example.com", Usuari.Role.BIBLIOTECA)
    Biblioteca.objects.create(usuari=usuari, nom="Biblioteca Montbau")
    usuari.is_active = True
    usuari.save(update_fields=["is_active"])
    return usuari


def crea_llibre(biblioteca, isbn, titol, quantitat=3):
    llibre = Llibre.objects.create(titol=titol, autor="Autora", isbn=isbn)
    ExemplarBiblioteca.objects.create(llibre=llibre, biblioteca=biblioteca, quantitat=quantitat)
    return llibre


@pytest.fixture
def llibres(biblioteca):
    return [
        crea_llibre(biblioteca, "9788475882574", "Solitud"),
        crea_llibre(biblioteca, "9788429740011", "La plaça del Diamant"),
    ]


@pytest.fixture
def pagament(lector, biblioteca, llibres, stripe_fals):
    """Pagament pendent iniciat per l'API, amb els llibres en l'ordre triat."""
    resposta = client_de(lector).post(
        URL_PAGAMENTS,
        {"biblioteca": biblioteca.pk, "llibres": [llibres[1].pk, llibres[0].pk]},
        format="json",
    )
    assert resposta.status_code == 201
    return Pagament.objects.get(pk=resposta.json()["id"])


def signa(cos, secret=SECRET, moment=None):
    moment = int(time.time()) if moment is None else moment
    signatura = hmac.new(secret.encode(), f"{moment}.{cos}".encode(), hashlib.sha256).hexdigest()
    return f"t={moment},v1={signatura}"


def avisa(tipus, sessio, payment_status="paid", payment_intent="pi_test_1", **capcaleres):
    cos = json.dumps(
        {
            "id": "evt_test_1",
            "object": "event",
            "type": tipus,
            "data": {
                "object": {
                    "id": sessio,
                    "object": "checkout.session",
                    "payment_status": payment_status,
                    "payment_intent": payment_intent,
                }
            },
        }
    )
    capcaleres.setdefault("HTTP_STRIPE_SIGNATURE", signa(cos))
    return APIClient().post(URL_WEBHOOK, cos, content_type="application/json", **capcaleres)


def quantitats(llibres):
    return [ExemplarBiblioteca.objects.get(llibre=llibre).quantitat for llibre in llibres]


class TestPagamentCorrecte:
    def test_crea_la_comanda_i_reserva_els_exemplars(self, pagament, lector, biblioteca, llibres):
        resposta = avisa("checkout.session.completed", pagament.sessio_stripe)

        assert resposta.status_code == 200
        pagament.refresh_from_db()
        comanda = pagament.comanda
        assert pagament.estat == Pagament.Estat.PAGAT
        assert pagament.pagament_stripe == "pi_test_1"
        assert comanda.usuari == lector
        assert comanda.biblioteca == biblioteca
        assert comanda.tipus_lliurament == Comanda.TipusLliurament.DOMICILI
        assert comanda.adreca_lliurament == "C/ de la Muntanya 12, Barcelona"
        assert comanda.estat == Comanda.Estat.REBUDA
        assert quantitats(llibres) == [2, 2]

    def test_els_llibres_queden_en_l_ordre_en_que_es_van_triar(self, pagament, llibres):
        avisa("checkout.session.completed", pagament.sessio_stripe)

        comanda = Pagament.objects.get(pk=pagament.pk).comanda
        titols = [linia.llibre.titol for linia in comanda.linies.order_by("pk")]
        assert titols == ["La plaça del Diamant", "Solitud"]

    def test_l_usuari_rep_la_notificacio_de_comanda_rebuda(self, pagament, lector):
        avisa("checkout.session.completed", pagament.sessio_stripe)

        assert list(Notificacio.objects.filter(usuari=lector).values_list("text", flat=True)) == [
            text_notificacio(Comanda.Estat.REBUDA)
        ]

    def test_la_comanda_porta_el_cost_cobrat_encara_que_la_tarifa_canvii(self, pagament):
        with override_settings(COST_ENVIAMENT_DOMICILI=Decimal("9.99")):
            avisa("checkout.session.completed", pagament.sessio_stripe)

        assert Pagament.objects.get(pk=pagament.pk).comanda.cost_enviament == Decimal("2.50")

    def test_si_stripe_repeteix_l_avis_no_es_duplica_res(self, pagament, llibres):
        avisa("checkout.session.completed", pagament.sessio_stripe)
        segona = avisa("checkout.session.completed", pagament.sessio_stripe)

        assert segona.status_code == 200
        assert Comanda.objects.count() == 1
        assert quantitats(llibres) == [2, 2]

    def test_amb_pagament_asincron_espera_el_cobrament(self, pagament):
        avisa("checkout.session.completed", pagament.sessio_stripe, payment_status="unpaid")

        pagament.refresh_from_db()
        assert pagament.estat == Pagament.Estat.PENDENT
        assert not Comanda.objects.exists()

        avisa("checkout.session.async_payment_succeeded", pagament.sessio_stripe)

        pagament.refresh_from_db()
        assert pagament.estat == Pagament.Estat.PAGAT
        assert pagament.comanda is not None


class TestPagamentQueNoAcaba:
    def test_una_sessio_caducada_cancel_la_el_pagament(self, pagament, llibres):
        resposta = avisa("checkout.session.expired", pagament.sessio_stripe, payment_status="unpaid")

        assert resposta.status_code == 200
        pagament.refresh_from_db()
        assert pagament.estat == Pagament.Estat.CANCELLAT
        assert pagament.motiu == "El pagament no s'ha completat a temps i s'ha cancel·lat."
        assert not Comanda.objects.exists()
        assert quantitats(llibres) == [3, 3]

    def test_un_pagament_asincron_rebutjat_queda_fallit(self, pagament):
        avisa("checkout.session.async_payment_failed", pagament.sessio_stripe, payment_status="unpaid")

        pagament.refresh_from_db()
        assert pagament.estat == Pagament.Estat.FALLIT
        assert pagament.motiu == "El pagament no s'ha pogut fer."
        assert not Comanda.objects.exists()

    def test_un_pagament_ja_cobrat_no_es_cancel_la(self, pagament):
        avisa("checkout.session.completed", pagament.sessio_stripe)
        avisa("checkout.session.expired", pagament.sessio_stripe)

        assert Pagament.objects.get(pk=pagament.pk).estat == Pagament.Estat.PAGAT


class TestSenseEstocEnCobrar:
    def test_no_crea_la_comanda_i_retorna_l_import(self, pagament, llibres, stripe_fals):
        ExemplarBiblioteca.objects.filter(llibre=llibres[0]).update(quantitat=0)

        resposta = avisa("checkout.session.completed", pagament.sessio_stripe)

        assert resposta.status_code == 200
        pagament.refresh_from_db()
        assert pagament.estat == Pagament.Estat.FALLIT
        assert pagament.motiu == MOTIU_SENSE_ESTOC_PAGAT
        assert pagament.comanda is None
        assert stripe_fals.devolucions == [{"payment_intent": "pi_test_1"}]
        assert pagament.devolucio_stripe == "re_test_1"
        assert not Comanda.objects.exists()
        assert quantitats(llibres) == [0, 3]

    def test_si_la_devolucio_falla_ho_deixa_al_registre(self, pagament, llibres, stripe_fals, caplog):
        ExemplarBiblioteca.objects.filter(llibre=llibres[0]).update(quantitat=0)
        stripe_fals.error = stripe.APIConnectionError("Stripe no respon")

        resposta = avisa("checkout.session.completed", pagament.sessio_stripe)

        assert resposta.status_code == 200
        pagament.refresh_from_db()
        assert pagament.estat == Pagament.Estat.FALLIT
        assert pagament.devolucio_stripe == ""
        assert f"No s'ha pogut retornar l'import del pagament {pagament.pk}" in caplog.text


class TestAvisosQueNoFanRes:
    def test_una_sessio_desconeguda_rep_200(self, pagament):
        resposta = avisa("checkout.session.completed", "cs_test_desconeguda")

        assert resposta.status_code == 200
        assert not Comanda.objects.exists()

    def test_un_altre_tipus_d_avis_rep_200(self, pagament):
        resposta = avisa("payment_intent.created", pagament.sessio_stripe)

        assert resposta.status_code == 200
        assert Pagament.objects.get(pk=pagament.pk).estat == Pagament.Estat.PENDENT


class TestSignatura:
    def test_sense_signatura_es_rebutja(self, pagament):
        cos = json.dumps({"type": "checkout.session.completed"})

        resposta = APIClient().post(URL_WEBHOOK, cos, content_type="application/json")

        assert resposta.status_code == 400

    @pytest.mark.parametrize(
        "signatura",
        [
            "t=1,v1=signatura-inventada",
            "no-te-format",
        ],
    )
    def test_una_signatura_falsa_es_rebutja(self, pagament, signatura):
        resposta = avisa(
            "checkout.session.completed", pagament.sessio_stripe, HTTP_STRIPE_SIGNATURE=signatura
        )

        assert resposta.status_code == 400
        assert not Comanda.objects.exists()

    def test_signat_amb_un_altre_secret_es_rebutja(self, pagament):
        cos = json.dumps({"type": "checkout.session.completed"})

        resposta = APIClient().post(
            URL_WEBHOOK,
            cos,
            content_type="application/json",
            HTTP_STRIPE_SIGNATURE=signa(cos, secret="whsec_un_altre"),
        )

        assert resposta.status_code == 400

    def test_una_signatura_antiga_es_rebutja(self, pagament):
        cos = json.dumps({"type": "checkout.session.completed"})

        resposta = APIClient().post(
            URL_WEBHOOK,
            cos,
            content_type="application/json",
            HTTP_STRIPE_SIGNATURE=signa(cos, moment=int(time.time()) - 3600),
        )

        assert resposta.status_code == 400

    def test_sense_secret_configurat_es_rebutja_tot(self, pagament, settings):
        settings.STRIPE_WEBHOOK_SECRET = ""

        resposta = avisa("checkout.session.completed", pagament.sessio_stripe)

        assert resposta.status_code == 400
        assert not Comanda.objects.exists()

    def test_un_cos_que_no_es_json_es_rebutja(self, pagament):
        cos = "no es json"

        resposta = APIClient().post(
            URL_WEBHOOK, cos, content_type="application/json", HTTP_STRIPE_SIGNATURE=signa(cos)
        )

        assert resposta.status_code == 400

    def test_no_cal_cap_token(self, pagament):
        # Stripe no envia cap token: la signatura n'hi ha prou.
        resposta = avisa("checkout.session.completed", pagament.sessio_stripe)

        assert resposta.status_code == 200

    def test_get_no_esta_permes(self):
        assert APIClient().get(URL_WEBHOOK).status_code == 405


class TestEstatDelPagament:
    def test_el_lector_veu_com_ha_acabat_el_seu_pagament(self, pagament, lector):
        avisa("checkout.session.completed", pagament.sessio_stripe)

        resposta = client_de(lector).get(f"{URL_PAGAMENTS}{pagament.pk}/")

        assert resposta.status_code == 200
        pagament.refresh_from_db()
        assert resposta.json() == {
            "id": pagament.pk,
            "estat": "pagat",
            "cost_enviament": "2.50",
            "motiu": "",
            "comanda": pagament.comanda_id,
        }

    def test_un_pagament_pendent_encara_no_te_comanda(self, pagament, lector):
        resposta = client_de(lector).get(f"{URL_PAGAMENTS}{pagament.pk}/")

        assert resposta.json()["estat"] == "pendent"
        assert resposta.json()["comanda"] is None

    def test_un_pagament_fallit_porta_el_motiu(self, pagament, lector, llibres):
        ExemplarBiblioteca.objects.filter(llibre=llibres[0]).update(quantitat=0)
        avisa("checkout.session.completed", pagament.sessio_stripe)

        resposta = client_de(lector).get(f"{URL_PAGAMENTS}{pagament.pk}/")

        assert resposta.json()["estat"] == "fallit"
        assert resposta.json()["motiu"] == MOTIU_SENSE_ESTOC_PAGAT

    def test_el_pagament_d_un_altre_usuari_rep_404(self, pagament):
        altre = crea_usuari("altre@example.com")

        resposta = client_de(altre).get(f"{URL_PAGAMENTS}{pagament.pk}/")

        assert resposta.status_code == 404

    def test_un_pagament_que_no_existeix_rep_404(self, lector):
        assert client_de(lector).get(f"{URL_PAGAMENTS}999999/").status_code == 404

    def test_sense_autenticacio_rep_401(self, pagament):
        assert APIClient().get(f"{URL_PAGAMENTS}{pagament.pk}/").status_code == 401

    def test_una_biblioteca_rep_403(self, pagament, biblioteca):
        assert client_de(biblioteca).get(f"{URL_PAGAMENTS}{pagament.pk}/").status_code == 403
