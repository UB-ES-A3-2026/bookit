"""Tests de la devolució de l'import en cancel·lar una comanda pagada (US29-T4).

La comanda es demana pagant (fixture `paga_comanda`) i Stripe és fals (fixture
`stripe_fals`): vegeu `conftest.py`.
"""

import pytest
import stripe
from rest_framework.test import APIClient

from cataleg.models import ExemplarBiblioteca, Llibre
from prestecs.models import Comanda, Pagament
from prestecs.serveis import MOTIU_COMANDA_CANCELLADA, confirma_comanda
from usuaris.models import Biblioteca, Usuari

pytestmark = pytest.mark.django_db

JA_HA_SORTIT = "Aquesta comanda ja ha sortit i no es pot cancel·lar"


def url_cancellar(comanda_id):
    return f"/api/prestecs/comandes/{comanda_id}/cancellar/"


def crea_usuari(correu, rol=Usuari.Role.USUARI):
    return Usuari.objects.create_user(
        correu,
        "Llibres-de-tardor-24",
        {"name": correu.split("@")[0], "address": "C/ Major 1", "library_card_number": correu, "role": rol},
    )


@pytest.fixture
def lector():
    return crea_usuari("lector@example.com")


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


@pytest.fixture
def llibre(biblioteca):
    llibre = Llibre.objects.create(titol="Solitud", autor="Víctor Català", isbn="9788475882574")
    ExemplarBiblioteca.objects.create(llibre=llibre, biblioteca=biblioteca, quantitat=2)
    return llibre


@pytest.fixture
def comanda_pagada(client, biblioteca, llibre, paga_comanda):
    dades = paga_comanda(client, biblioteca=biblioteca.pk, llibres=[llibre.pk])
    return Comanda.objects.get(pk=dades["id"])


def pagament_de(comanda):
    return Pagament.objects.get(comanda=comanda)


class TestCancellarUnaComandaPagada:
    def test_es_cancel_la_i_es_retorna_l_import(self, client, comanda_pagada, llibre, stripe_fals):
        resposta = client.post(url_cancellar(comanda_pagada.pk))

        assert resposta.status_code == 200
        assert resposta.json()["estat"] == "cancellada"
        pagament = pagament_de(comanda_pagada)
        assert stripe_fals.devolucions == [{"payment_intent": f"pi_test_{pagament.pk}"}]
        assert pagament.estat == Pagament.Estat.RETORNAT
        assert pagament.devolucio_stripe == "re_test_1"
        assert pagament.motiu == MOTIU_COMANDA_CANCELLADA
        assert ExemplarBiblioteca.objects.get(llibre=llibre).quantitat == 2

    def test_es_pot_cancel_lar_quan_ja_esta_preparada(self, client, comanda_pagada, stripe_fals):
        Comanda.objects.filter(pk=comanda_pagada.pk).update(estat=Comanda.Estat.PREPARADA)

        resposta = client.post(url_cancellar(comanda_pagada.pk))

        assert resposta.status_code == 200
        assert pagament_de(comanda_pagada).estat == Pagament.Estat.RETORNAT

    def test_l_usuari_veu_que_se_li_ha_retornat(self, client, comanda_pagada, stripe_fals):
        client.post(url_cancellar(comanda_pagada.pk))
        pagament = pagament_de(comanda_pagada)

        resposta = client.get(f"/api/prestecs/pagaments/{pagament.pk}/")

        assert resposta.json()["estat"] == "retornat"
        assert resposta.json()["motiu"] == MOTIU_COMANDA_CANCELLADA

    def test_cancel_lar_dues_vegades_nomes_retorna_un_cop(self, client, comanda_pagada, stripe_fals):
        client.post(url_cancellar(comanda_pagada.pk))
        segona = client.post(url_cancellar(comanda_pagada.pk))

        assert segona.status_code == 409
        assert len(stripe_fals.devolucions) == 1


class TestSiStripeNoPotRetornar:
    def test_la_comanda_es_cancel_la_igualment(self, client, comanda_pagada, llibre, stripe_fals, caplog):
        stripe_fals.error = stripe.APIConnectionError("Stripe no respon")

        resposta = client.post(url_cancellar(comanda_pagada.pk))

        assert resposta.status_code == 200
        comanda_pagada.refresh_from_db()
        assert comanda_pagada.estat == Comanda.Estat.CANCELLADA
        assert ExemplarBiblioteca.objects.get(llibre=llibre).quantitat == 2
        pagament = pagament_de(comanda_pagada)
        assert pagament.estat == Pagament.Estat.PAGAT
        assert pagament.devolucio_stripe == ""
        assert f"No s'ha pogut retornar l'import del pagament {pagament.pk}" in caplog.text


class TestComandesSenseDevolucio:
    def test_una_comanda_que_ja_ha_sortit_no_es_cancel_la_ni_es_retorna(
        self, client, comanda_pagada, stripe_fals
    ):
        Comanda.objects.filter(pk=comanda_pagada.pk).update(estat=Comanda.Estat.EN_CAMI)

        resposta = client.post(url_cancellar(comanda_pagada.pk))

        assert resposta.status_code == 409
        assert resposta.json() == {"detail": JA_HA_SORTIT}
        assert stripe_fals.devolucions == []
        assert pagament_de(comanda_pagada).estat == Pagament.Estat.PAGAT

    def test_una_recollida_no_te_res_a_retornar(self, client, lector, biblioteca, llibre, stripe_fals):
        comanda = confirma_comanda(
            lector, biblioteca, [llibre], tipus_lliurament=Comanda.TipusLliurament.RECOLLIDA
        )

        resposta = client.post(url_cancellar(comanda.pk))

        assert resposta.status_code == 200
        assert stripe_fals.devolucions == []

    def test_una_comanda_d_abans_dels_pagaments_no_te_res_a_retornar(
        self, client, lector, biblioteca, llibre, stripe_fals
    ):
        comanda = confirma_comanda(lector, biblioteca, [llibre])

        resposta = client.post(url_cancellar(comanda.pk))

        assert resposta.status_code == 200
        assert stripe_fals.devolucions == []
        assert not Pagament.objects.exists()

    def test_la_comanda_d_un_altre_no_es_cancel_la_ni_es_retorna(self, comanda_pagada, stripe_fals):
        altre = APIClient()
        altre.force_authenticate(crea_usuari("altre@example.com"))

        resposta = altre.post(url_cancellar(comanda_pagada.pk))

        assert resposta.status_code == 404
        assert stripe_fals.devolucions == []
