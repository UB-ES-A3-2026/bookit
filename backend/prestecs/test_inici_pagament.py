"""Tests de l'inici del pagament del cost d'enviament (US29-T2).

Cap test crida Stripe: el client se substitueix per un de fals que recorda els
paràmetres amb què s'ha creat la sessió.
"""

from decimal import Decimal
from types import SimpleNamespace

import pytest
import stripe
from django.test import override_settings
from rest_framework.test import APIClient

from cataleg.models import ExemplarBiblioteca, Llibre
from prestecs.models import Comanda, Pagament
from prestecs.pagaments import PagamentNoDisponible, client_stripe, crea_sessio_pagament
from usuaris.models import Biblioteca, Usuari

pytestmark = pytest.mark.django_db

URL = "/api/prestecs/pagaments/"
CLAU_PROVA = "sk_test_clau_de_prova"
URL_STRIPE = "https://checkout.stripe.com/c/pay/cs_test_123"


class SessionsFalses:
    def __init__(self, error=None):
        self.error = error
        self.parametres = []

    def create(self, params):
        self.parametres.append(params)
        if self.error:
            raise self.error
        return SimpleNamespace(id=f"cs_test_{len(self.parametres)}", url=URL_STRIPE)


@pytest.fixture
def stripe_fals(monkeypatch, settings):
    """Substitueix el client de Stripe i configura una clau de prova."""
    settings.STRIPE_SECRET_KEY = CLAU_PROVA
    sessions = SessionsFalses()
    claus = []

    def client(clau):
        claus.append(clau)
        return SimpleNamespace(v1=SimpleNamespace(checkout=SimpleNamespace(sessions=sessions)))

    monkeypatch.setattr("prestecs.pagaments.stripe.StripeClient", client)
    sessions.claus = claus
    return sessions


def crea_usuari(correu, rol=Usuari.Role.USUARI, adreca="C/ Major 1"):
    return Usuari.objects.create_user(
        correu,
        "Llibres-de-tardor-24",
        {"name": correu.split("@")[0], "address": adreca, "library_card_number": correu, "role": rol},
    )


@pytest.fixture
def lector():
    return crea_usuari("lector@example.com", adreca="C/ de la Muntanya 12, Barcelona")


@pytest.fixture
def client(lector):
    client = APIClient()
    client.force_authenticate(lector)
    return client


@pytest.fixture
def biblioteca():
    usuari = crea_usuari("biblioteca@example.com", Usuari.Role.BIBLIOTECA)
    Biblioteca.objects.create(usuari=usuari, nom="Biblioteca Montbau")
    usuari.is_active = True
    usuari.save(update_fields=["is_active"])
    return usuari


def crea_llibre(biblioteca, isbn="9788475882574", quantitat=3):
    llibre = Llibre.objects.create(titol=f"Llibre {isbn}", autor="Víctor Català", isbn=isbn)
    ExemplarBiblioteca.objects.create(llibre=llibre, biblioteca=biblioteca, quantitat=quantitat)
    return llibre


@pytest.fixture
def llibre(biblioteca):
    return crea_llibre(biblioteca)


def paga(client, biblioteca, llibres, **dades):
    return client.post(
        URL,
        {"biblioteca": biblioteca.pk, "llibres": [llibre.pk for llibre in llibres], **dades},
        format="json",
    )


class TestIniciCorrecte:
    @override_settings(COST_ENVIAMENT_DOMICILI=Decimal("2.50"))
    def test_crea_el_pagament_pendent_i_retorna_l_adreca_de_stripe(
        self, client, lector, biblioteca, llibre, stripe_fals
    ):
        resposta = paga(client, biblioteca, [llibre], adreca_lliurament="C/ Gran 3, Girona")

        assert resposta.status_code == 201
        pagament = Pagament.objects.get()
        assert resposta.json() == {
            "id": pagament.pk,
            "estat": "pendent",
            "cost_enviament": "2.50",
            "url_pagament": URL_STRIPE,
        }
        assert pagament.usuari == lector
        assert pagament.biblioteca == biblioteca
        assert list(pagament.llibres.all()) == [llibre]
        assert pagament.adreca_lliurament == "C/ Gran 3, Girona"
        assert pagament.sessio_stripe == "cs_test_1"
        assert pagament.comanda is None

    def test_encara_no_crea_la_comanda_ni_reserva_exemplars(
        self, client, biblioteca, llibre, stripe_fals
    ):
        paga(client, biblioteca, [llibre])

        assert not Comanda.objects.exists()
        assert ExemplarBiblioteca.objects.get(llibre=llibre).quantitat == 3

    def test_sense_adreca_fa_servir_la_del_perfil(self, client, biblioteca, llibre, stripe_fals):
        paga(client, biblioteca, [llibre])

        assert Pagament.objects.get().adreca_lliurament == "C/ de la Muntanya 12, Barcelona"

    @override_settings(COST_ENVIAMENT_DOMICILI=Decimal("3.75"))
    def test_l_import_a_stripe_es_el_cost_d_enviament_en_centims(
        self, client, biblioteca, llibre, stripe_fals
    ):
        paga(client, biblioteca, [llibre])

        parametres = stripe_fals.parametres[0]
        assert parametres["mode"] == "payment"
        [linia] = parametres["line_items"]
        assert linia["quantity"] == 1
        assert linia["price_data"]["currency"] == "eur"
        assert linia["price_data"]["unit_amount"] == 375
        assert stripe_fals.claus == [CLAU_PROVA]

    def test_s_ignora_un_import_enviat_pel_client(self, client, biblioteca, llibre, stripe_fals):
        resposta = paga(client, biblioteca, [llibre], cost_enviament="0.01", unit_amount=1)

        assert resposta.json()["cost_enviament"] == "2.50"
        assert stripe_fals.parametres[0]["line_items"][0]["price_data"]["unit_amount"] == 250

    @override_settings(FRONTEND_URL="https://bookit.example.com")
    def test_la_sessio_porta_el_pagament_i_torna_al_frontend(
        self, client, biblioteca, llibre, stripe_fals
    ):
        resposta = paga(client, biblioteca, [llibre])

        id_pagament = str(resposta.json()["id"])
        parametres = stripe_fals.parametres[0]
        assert parametres["client_reference_id"] == id_pagament
        assert parametres["metadata"] == {"pagament": id_pagament}
        assert parametres["success_url"] == (
            "https://bookit.example.com/pagament/correcte?sessio={CHECKOUT_SESSION_ID}"
        )
        assert parametres["cancel_url"] == (
            f"https://bookit.example.com/pagament/cancellat?pagament={id_pagament}"
        )

    def test_cada_intent_crea_un_pagament_nou(self, client, biblioteca, llibre, stripe_fals):
        paga(client, biblioteca, [llibre])
        paga(client, biblioteca, [llibre])

        assert Pagament.objects.count() == 2
        assert set(Pagament.objects.values_list("sessio_stripe", flat=True)) == {
            "cs_test_1",
            "cs_test_2",
        }


class TestErrorsDeLaPeticio:
    def test_una_comanda_de_recollida_no_es_paga(self, client, biblioteca, llibre, stripe_fals):
        resposta = paga(client, biblioteca, [llibre], tipus_lliurament="recollida")

        assert resposta.status_code == 400
        assert resposta.json() == {
            "tipus_lliurament": ["Les comandes de recollida a la biblioteca no tenen cap pagament."]
        }
        assert stripe_fals.parametres == []
        assert not Pagament.objects.exists()

    def test_sense_estoc_no_es_crea_cap_pagament(self, client, biblioteca, stripe_fals):
        amb_estoc = crea_llibre(biblioteca, "9788429740011")
        esgotat = crea_llibre(biblioteca, "9788499302515", quantitat=0)

        resposta = paga(client, biblioteca, [amb_estoc, esgotat])

        assert resposta.status_code == 400
        assert resposta.json()["sense_estoc"] == [esgotat.pk]
        assert stripe_fals.parametres == []
        assert not Pagament.objects.exists()

    def test_dades_invalides_retornen_400(self, client, biblioteca, stripe_fals):
        resposta = client.post(URL, {"biblioteca": biblioteca.pk, "llibres": []}, format="json")

        assert resposta.status_code == 400
        assert "llibres" in resposta.json()
        assert not Pagament.objects.exists()

    def test_sense_adreca_enlloc_retorna_400(self, biblioteca, llibre, stripe_fals):
        lector = crea_usuari("sense-adreca@example.com", adreca="")
        client = APIClient()
        client.force_authenticate(lector)

        resposta = paga(client, biblioteca, [llibre])

        assert resposta.status_code == 400
        assert "adreca_lliurament" in resposta.json()


class TestStripeNoDisponible:
    @pytest.mark.parametrize("clau", ["", "sk_live_clau_real", "rk_test_restringida"])
    def test_sense_clau_de_prova_no_es_crida_stripe(
        self, client, biblioteca, llibre, stripe_fals, settings, clau
    ):
        settings.STRIPE_SECRET_KEY = clau

        resposta = paga(client, biblioteca, [llibre])

        assert resposta.status_code == 503
        assert resposta.json() == {
            "detail": "Ara mateix no es pot pagar. Torna-ho a provar d'aquí a una estona."
        }
        assert stripe_fals.claus == []
        assert not Pagament.objects.exists()

    def test_si_stripe_falla_el_pagament_queda_fallit(
        self, client, biblioteca, llibre, stripe_fals
    ):
        stripe_fals.error = stripe.APIConnectionError("Stripe no respon")

        resposta = paga(client, biblioteca, [llibre])

        assert resposta.status_code == 503
        pagament = Pagament.objects.get()
        assert pagament.estat == Pagament.Estat.FALLIT
        assert "Stripe no respon" in pagament.motiu
        assert pagament.sessio_stripe is None
        assert not Comanda.objects.exists()


class TestPermisos:
    def test_sense_autenticacio_retorna_401(self, biblioteca, llibre, stripe_fals):
        resposta = paga(APIClient(), biblioteca, [llibre])

        assert resposta.status_code == 401

    @pytest.mark.parametrize("rol", [Usuari.Role.BIBLIOTECA, Usuari.Role.REPARTIDOR])
    def test_nomes_un_lector_pot_pagar(self, biblioteca, llibre, stripe_fals, rol):
        client = APIClient()
        client.force_authenticate(crea_usuari(f"altre-{rol}@example.com", rol))

        resposta = paga(client, biblioteca, [llibre])

        assert resposta.status_code == 403
        assert not Pagament.objects.exists()

    def test_get_no_esta_permes(self, client, stripe_fals):
        assert client.get(URL).status_code == 405


class TestClientStripe:
    def test_amb_una_clau_de_prova_crea_el_client(self, settings):
        settings.STRIPE_SECRET_KEY = CLAU_PROVA

        assert isinstance(client_stripe(), stripe.StripeClient)

    def test_amb_una_clau_live_no_crea_el_client(self, settings):
        settings.STRIPE_SECRET_KEY = "sk_live_clau_real"

        with pytest.raises(PagamentNoDisponible):
            client_stripe()

    def test_un_error_de_stripe_es_converteix_en_pagament_no_disponible(
        self, lector, biblioteca, stripe_fals
    ):
        stripe_fals.error = stripe.InvalidRequestError("Paràmetre invàlid", "line_items")
        pagament = Pagament.objects.create(
            usuari=lector,
            biblioteca=biblioteca,
            adreca_lliurament="C/ Major 1",
            cost_enviament=Decimal("2.50"),
        )

        with pytest.raises(PagamentNoDisponible):
            crea_sessio_pagament(pagament)
