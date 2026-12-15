"""Flux complet del pagament de l'enviament per l'API (US29-T5).

Els tests de la T2, la T3 i la T4 proven cada pas per separat. Aquí se segueix el
camí sencer que fa el frontend, només amb crides a l'API: iniciar el pagament,
rebre l'avís de Stripe pel webhook, consultar-ne l'estat, veure la comanda i
cancel·lar-la. Stripe és fals (`conftest.py`) i els avisos se signen com ho fa
Stripe.
"""

import hashlib
import hmac
import json
import time

import pytest
from rest_framework.test import APIClient

from cataleg.models import ExemplarBiblioteca, Llibre
from prestecs.models import Comanda, Pagament
from usuaris.models import Biblioteca, Usuari

pytestmark = pytest.mark.django_db

URL_PAGAMENTS = "/api/prestecs/pagaments/"
URL_WEBHOOK = "/api/prestecs/pagaments/webhook/"
URL_COMANDES = "/api/prestecs/comandes/"
SECRET = "whsec_secret_de_prova"

MOTIU_CADUCADA = "El pagament no s'ha completat a temps i s'ha cancel·lat."
MOTIU_REBUTJAT = "El pagament no s'ha pogut fer."
MOTIU_SENSE_ESTOC = (
    "Mentre pagaves s'han esgotat alguns dels llibres. No s'ha creat la comanda "
    "i se't retornarà l'import."
)
MOTIU_CANCELLADA = "Has cancel·lat la comanda i se t'ha retornat l'import de l'enviament."


@pytest.fixture(autouse=True)
def secret_del_webhook(settings):
    settings.STRIPE_WEBHOOK_SECRET = SECRET


def crea_usuari(correu, rol=Usuari.Role.USUARI):
    return Usuari.objects.create_user(
        correu,
        "Llibres-de-tardor-24",
        {"name": correu.split("@")[0], "address": "C/ Major 1", "library_card_number": correu, "role": rol},
    )


def client_de(usuari):
    client = APIClient()
    client.force_authenticate(usuari)
    return client


@pytest.fixture
def lector():
    return client_de(crea_usuari("lector@example.com"))


@pytest.fixture
def biblioteca():
    usuari = crea_usuari("biblioteca@example.com", Usuari.Role.BIBLIOTECA)
    Biblioteca.objects.create(usuari=usuari, nom="Biblioteca Montbau")
    Usuari.objects.filter(pk=usuari.pk).update(is_active=True)
    return usuari


def crea_llibre(biblioteca, quantitat=2):
    llibre = Llibre.objects.create(
        titol="Solitud", autor="Víctor Català", isbn=f"978{Llibre.objects.count():010d}"
    )
    ExemplarBiblioteca.objects.create(llibre=llibre, biblioteca=biblioteca, quantitat=quantitat)
    return llibre


@pytest.fixture
def llibre(biblioteca):
    return crea_llibre(biblioteca)


def estoc(llibre):
    return ExemplarBiblioteca.objects.get(llibre=llibre).quantitat


def inicia(client, biblioteca, llibre):
    resposta = client.post(
        URL_PAGAMENTS, {"biblioteca": biblioteca.pk, "llibres": [llibre.pk]}, format="json"
    )
    assert resposta.status_code == 201, resposta.json()
    return resposta.json()


def sessio_de(dades_pagament):
    return Pagament.objects.get(pk=dades_pagament["id"]).sessio_stripe


def avisa(tipus, sessio, payment_status="paid", payment_intent="pi_test_1"):
    """Envia al webhook un avís de Stripe signat amb el secret de prova."""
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
    moment = int(time.time())
    signatura = hmac.new(SECRET.encode(), f"{moment}.{cos}".encode(), hashlib.sha256).hexdigest()
    resposta = APIClient().post(
        URL_WEBHOOK, cos, content_type="application/json", HTTP_STRIPE_SIGNATURE=f"t={moment},v1={signatura}"
    )
    assert resposta.status_code == 200, resposta.content
    return resposta


def estat_de(client, dades_pagament):
    resposta = client.get(f"{URL_PAGAMENTS}{dades_pagament['id']}/")
    assert resposta.status_code == 200
    return resposta.json()


class TestPagamentCorrecte:
    def test_de_pagar_a_cancel_lar_la_comanda(self, lector, biblioteca, llibre, stripe_fals):
        pagament = inicia(lector, biblioteca, llibre)
        assert pagament["estat"] == "pendent"
        assert estat_de(lector, pagament)["comanda"] is None
        assert estoc(llibre) == 2

        avisa("checkout.session.completed", sessio_de(pagament), payment_intent="pi_test_flux")

        estat = estat_de(lector, pagament)
        assert estat["estat"] == "pagat"
        [comanda] = lector.get(URL_COMANDES).json()
        assert comanda["id"] == estat["comanda"]
        assert comanda["tipus_lliurament"] == "domicili"
        assert estoc(llibre) == 1

        resposta = lector.post(f"{URL_COMANDES}{comanda['id']}/cancellar/")

        assert resposta.status_code == 200
        assert stripe_fals.devolucions == [{"payment_intent": "pi_test_flux"}]
        estat = estat_de(lector, pagament)
        assert estat["estat"] == "retornat"
        assert estat["motiu"] == MOTIU_CANCELLADA
        assert estoc(llibre) == 2

    def test_amb_pagament_asincron_la_comanda_arriba_quan_es_cobra(self, lector, biblioteca, llibre, stripe_fals):
        pagament = inicia(lector, biblioteca, llibre)

        avisa("checkout.session.completed", sessio_de(pagament), payment_status="unpaid")
        assert estat_de(lector, pagament)["estat"] == "pendent"
        assert lector.get(URL_COMANDES).json() == []

        avisa("checkout.session.async_payment_succeeded", sessio_de(pagament))
        assert estat_de(lector, pagament)["estat"] == "pagat"
        assert len(lector.get(URL_COMANDES).json()) == 1

    def test_si_stripe_repeteix_l_avis_despres_de_cancel_lar_no_passa_res(
        self, lector, biblioteca, llibre, stripe_fals
    ):
        pagament = inicia(lector, biblioteca, llibre)
        avisa("checkout.session.completed", sessio_de(pagament))
        comanda = estat_de(lector, pagament)["comanda"]
        lector.post(f"{URL_COMANDES}{comanda}/cancellar/")

        avisa("checkout.session.completed", sessio_de(pagament))

        assert estat_de(lector, pagament)["estat"] == "retornat"
        assert [c["estat"] for c in lector.get(URL_COMANDES).json()] == ["cancellada"]
        assert len(stripe_fals.devolucions) == 1
        assert estoc(llibre) == 2


class TestPagamentQueNoAcaba:
    def test_l_usuari_abandona_el_pagament(self, lector, biblioteca, llibre, stripe_fals):
        pagament = inicia(lector, biblioteca, llibre)

        avisa("checkout.session.expired", sessio_de(pagament), payment_status="unpaid", payment_intent=None)

        estat = estat_de(lector, pagament)
        assert estat["estat"] == "cancellat"
        assert estat["motiu"] == MOTIU_CADUCADA
        assert estat["comanda"] is None
        assert lector.get(URL_COMANDES).json() == []
        assert estoc(llibre) == 2
        assert stripe_fals.devolucions == []

    def test_despres_d_abandonar_pot_tornar_a_pagar(self, lector, biblioteca, llibre, stripe_fals):
        primer = inicia(lector, biblioteca, llibre)
        avisa("checkout.session.expired", sessio_de(primer), payment_status="unpaid", payment_intent=None)

        segon = inicia(lector, biblioteca, llibre)
        avisa("checkout.session.completed", sessio_de(segon))

        assert estat_de(lector, primer)["estat"] == "cancellat"
        assert estat_de(lector, segon)["estat"] == "pagat"
        assert len(lector.get(URL_COMANDES).json()) == 1

    def test_un_pagament_rebutjat_no_crea_la_comanda(self, lector, biblioteca, llibre, stripe_fals):
        pagament = inicia(lector, biblioteca, llibre)
        avisa("checkout.session.completed", sessio_de(pagament), payment_status="unpaid")

        avisa("checkout.session.async_payment_failed", sessio_de(pagament), payment_status="unpaid")

        estat = estat_de(lector, pagament)
        assert estat["estat"] == "fallit"
        assert estat["motiu"] == MOTIU_REBUTJAT
        assert lector.get(URL_COMANDES).json() == []
        assert estoc(llibre) == 2

    def test_dos_lectors_paguen_l_ultim_exemplar(self, biblioteca, stripe_fals):
        ultim = crea_llibre(biblioteca, quantitat=1)
        primer = client_de(crea_usuari("primer@example.com"))
        segon = client_de(crea_usuari("segon@example.com"))
        pagament_primer = inicia(primer, biblioteca, ultim)
        pagament_segon = inicia(segon, biblioteca, ultim)

        avisa("checkout.session.completed", sessio_de(pagament_primer), payment_intent="pi_primer")
        avisa("checkout.session.completed", sessio_de(pagament_segon), payment_intent="pi_segon")

        assert estat_de(primer, pagament_primer)["estat"] == "pagat"
        estat = estat_de(segon, pagament_segon)
        assert estat["estat"] == "fallit"
        assert estat["motiu"] == MOTIU_SENSE_ESTOC
        assert segon.get(URL_COMANDES).json() == []
        assert stripe_fals.devolucions == [{"payment_intent": "pi_segon"}]
        assert estoc(ultim) == 0


class TestRecollidesSensePagament:
    def test_una_recollida_no_passa_per_stripe(self, lector, biblioteca, llibre, stripe_fals):
        resposta = lector.post(
            URL_COMANDES,
            {"biblioteca": biblioteca.pk, "llibres": [llibre.pk], "tipus_lliurament": "recollida"},
            format="json",
        )

        assert resposta.status_code == 201
        assert resposta.json()["tipus_lliurament"] == "recollida"
        assert stripe_fals.parametres == []
        assert not Pagament.objects.exists()

    def test_sense_stripe_configurat_les_recollides_funcionen(self, lector, biblioteca, llibre, settings):
        settings.STRIPE_SECRET_KEY = ""

        recollida = lector.post(
            URL_COMANDES,
            {"biblioteca": biblioteca.pk, "llibres": [llibre.pk], "tipus_lliurament": "recollida"},
            format="json",
        )
        domicili = lector.post(
            URL_COMANDES,
            {"biblioteca": biblioteca.pk, "llibres": [llibre.pk], "tipus_lliurament": "domicili"},
            format="json",
        )
        pagament = lector.post(URL_PAGAMENTS, {"biblioteca": biblioteca.pk, "llibres": [llibre.pk]}, format="json")

        assert recollida.status_code == 201
        assert domicili.status_code == 400
        assert pagament.status_code == 503
        assert Comanda.objects.count() == 1

    def test_cancel_lar_una_recollida_no_retorna_res(self, lector, biblioteca, llibre, stripe_fals):
        comanda = lector.post(
            URL_COMANDES,
            {"biblioteca": biblioteca.pk, "llibres": [llibre.pk], "tipus_lliurament": "recollida"},
            format="json",
        ).json()

        resposta = lector.post(f"{URL_COMANDES}{comanda['id']}/cancellar/")

        assert resposta.status_code == 200
        assert stripe_fals.devolucions == []
        assert estoc(llibre) == 2
