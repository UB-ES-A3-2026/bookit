"""Tests de l'adreça predeterminada a les comandes i les devolucions (US33-T1).

Quan una comanda o una devolució a domicili no porta adreça, es fa servir
l'adreça predeterminada de l'usuari i, si no en té, la del perfil.
"""

from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from cataleg.models import ExemplarBiblioteca, Llibre
from prestecs.models import Comanda, Devolucio, LiniaComanda, Pagament, Prestec
from usuaris.adreces import adreca_per_defecte, text_adreca
from usuaris.models import Adreca, Biblioteca, Usuari

pytestmark = pytest.mark.django_db

URL_COMANDES = "/api/prestecs/comandes/"
URL_PAGAMENTS = "/api/prestecs/pagaments/"
URL_DEVOLUCIONS = "/api/prestecs/devolucions/"
ADRECA_PERFIL = "C/ de la Muntanya 12, Barcelona"
ADRECA_PREDETERMINADA = "C/ de Sants 20, 2n 1a, 08014 Barcelona"


def crea_usuari(correu, rol=Usuari.Role.USUARI, adreca=ADRECA_PERFIL):
    return Usuari.objects.create_user(
        correu,
        "Llibres-de-tardor-24",
        {"name": correu.split("@")[0], "address": adreca, "library_card_number": correu, "role": rol},
    )


def crea_adreca(usuari, carrer, predeterminada, pis="2n 1a", codi_postal="08014", municipi="Barcelona"):
    return Adreca.objects.create(
        usuari=usuari,
        carrer=carrer,
        pis=pis,
        codi_postal=codi_postal,
        municipi=municipi,
        predeterminada=predeterminada,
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
    usuari = crea_usuari("biblioteca@example.com", Usuari.Role.BIBLIOTECA, adreca="C/ Major 1")
    Biblioteca.objects.create(usuari=usuari, nom="Biblioteca Montbau")
    usuari.is_active = True
    usuari.save(update_fields=["is_active"])
    return usuari


@pytest.fixture
def llibre(biblioteca):
    llibre = Llibre.objects.create(titol="Solitud", autor="Víctor Català", isbn="9788475882574")
    ExemplarBiblioteca.objects.create(llibre=llibre, biblioteca=biblioteca, quantitat=3)
    return llibre


def crea_prestec(usuari, biblioteca):
    llibre = Llibre.objects.create(
        titol="La plaça del Diamant", autor="Mercè Rodoreda", isbn=f"978{Llibre.objects.count():010d}"
    )
    comanda = Comanda.objects.create(usuari=usuari, biblioteca=biblioteca, estat=Comanda.Estat.LLIURADA)
    linia = LiniaComanda.objects.create(comanda=comanda, llibre=llibre)
    data_limit = timezone.localdate() + timedelta(days=10)
    return Prestec.objects.create(
        linia=linia,
        usuari=usuari,
        llibre=llibre,
        biblioteca=biblioteca,
        data_inici=data_limit - timedelta(days=30),
        data_limit=data_limit,
    )


class TestAdrecaPerDefecte:
    def test_es_la_predeterminada_escrita_com_a_text(self, lector):
        crea_adreca(lector, "C/ de Sants 20", predeterminada=True)

        assert adreca_per_defecte(lector) == ADRECA_PREDETERMINADA

    def test_sense_predeterminada_es_la_del_perfil(self, lector):
        crea_adreca(lector, "C/ de Sants 20", predeterminada=False)

        assert adreca_per_defecte(lector) == ADRECA_PERFIL

    def test_sense_cap_adreca_desada_es_la_del_perfil(self, lector):
        assert adreca_per_defecte(lector) == ADRECA_PERFIL

    def test_sense_predeterminada_ni_perfil_es_buida(self):
        usuari = crea_usuari("sense@example.com", adreca="")

        assert adreca_per_defecte(usuari) == ""

    def test_no_agafa_la_predeterminada_d_un_altre_usuari(self, lector):
        altre = crea_usuari("altre@example.com", adreca="C/ Gran 3, Girona")
        crea_adreca(altre, "C/ de Sants 20", predeterminada=True)

        assert adreca_per_defecte(lector) == ADRECA_PERFIL

    def test_el_text_porta_carrer_pis_codi_postal_i_municipi(self, lector):
        adreca = crea_adreca(
            lector, "Pg. de Gràcia 5", predeterminada=False, pis="3r", codi_postal="17001", municipi="Girona"
        )

        assert text_adreca(adreca) == "Pg. de Gràcia 5, 3r, 17001 Girona"


class TestComanda:
    @pytest.mark.parametrize("adreca", [None, "", "   "])
    def test_sense_adreca_es_porta_a_la_predeterminada(self, client, lector, biblioteca, llibre, paga_comanda, adreca):
        crea_adreca(lector, "C/ de Sants 20", predeterminada=True)
        dades = {"biblioteca": biblioteca.pk, "llibres": [llibre.pk]}
        if adreca is not None:
            dades["adreca_lliurament"] = adreca

        comanda = paga_comanda(client, **dades)

        assert comanda["adreca_lliurament"] == ADRECA_PREDETERMINADA

    def test_sense_predeterminada_es_porta_a_la_del_perfil(self, client, lector, biblioteca, llibre, paga_comanda):
        crea_adreca(lector, "C/ de Sants 20", predeterminada=False)

        comanda = paga_comanda(client, biblioteca=biblioteca.pk, llibres=[llibre.pk])

        assert comanda["adreca_lliurament"] == ADRECA_PERFIL

    def test_l_adreca_indicada_te_prioritat(self, client, lector, biblioteca, llibre, paga_comanda):
        crea_adreca(lector, "C/ de Sants 20", predeterminada=True)

        comanda = paga_comanda(
            client, biblioteca=biblioteca.pk, llibres=[llibre.pk], adreca_lliurament="C/ Gran 3, Girona"
        )

        assert comanda["adreca_lliurament"] == "C/ Gran 3, Girona"

    def test_canviar_la_predeterminada_canvia_la_propera_comanda(
        self, client, lector, biblioteca, llibre, paga_comanda
    ):
        sants = crea_adreca(lector, "C/ de Sants 20", predeterminada=True)
        gracia = crea_adreca(lector, "Pg. de Gràcia 5", predeterminada=False, pis="3r")
        primera = paga_comanda(client, biblioteca=biblioteca.pk, llibres=[llibre.pk])

        resposta = client.post(f"/api/usuaris/adreces/{gracia.pk}/predeterminada/", {}, format="json")
        assert resposta.status_code == 200
        segona = paga_comanda(client, biblioteca=biblioteca.pk, llibres=[llibre.pk])

        assert primera["adreca_lliurament"] == text_adreca(sants)
        assert segona["adreca_lliurament"] == "Pg. de Gràcia 5, 3r, 08014 Barcelona"
        # La comanda que ja s'havia fet conserva l'adreça amb què es va fer.
        assert Comanda.objects.get(pk=primera["id"]).adreca_lliurament == text_adreca(sants)

    def test_el_pagament_desa_la_predeterminada(self, client, lector, biblioteca, llibre, stripe_fals):
        crea_adreca(lector, "C/ de Sants 20", predeterminada=True)

        resposta = client.post(URL_PAGAMENTS, {"biblioteca": biblioteca.pk, "llibres": [llibre.pk]}, format="json")

        assert resposta.status_code == 201
        assert Pagament.objects.get(pk=resposta.json()["id"]).adreca_lliurament == ADRECA_PREDETERMINADA

    def test_sense_predeterminada_ni_perfil_dona_error(self, biblioteca, llibre):
        usuari = crea_usuari("sense@example.com", adreca="")
        crea_adreca(usuari, "C/ de Sants 20", predeterminada=False)
        client = APIClient()
        client.force_authenticate(usuari)

        resposta = client.post(
            URL_COMANDES,
            {"biblioteca": biblioteca.pk, "llibres": [llibre.pk], "tipus_lliurament": "domicili"},
            format="json",
        )

        assert resposta.status_code == 400
        assert resposta.json() == {"adreca_lliurament": ["Indica l'adreça de lliurament."]}
        assert not Comanda.objects.exists()

    def test_la_recollida_no_porta_la_predeterminada(self, client, lector, biblioteca, llibre):
        crea_adreca(lector, "C/ de Sants 20", predeterminada=True)

        resposta = client.post(
            URL_COMANDES,
            {"biblioteca": biblioteca.pk, "llibres": [llibre.pk], "tipus_lliurament": "recollida"},
            format="json",
        )

        assert resposta.status_code == 201
        assert resposta.json()["adreca_lliurament"] == ""


class TestDevolucio:
    @pytest.mark.parametrize("adreca", [None, "", "   "])
    def test_sense_adreca_es_recull_a_la_predeterminada(self, client, lector, biblioteca, adreca):
        crea_adreca(lector, "C/ de Sants 20", predeterminada=True)
        prestec = crea_prestec(lector, biblioteca)
        dades = {"prestecs": [prestec.pk], "tipus": "domicili"}
        if adreca is not None:
            dades["adreca_recollida"] = adreca

        resposta = client.post(URL_DEVOLUCIONS, dades, format="json")

        assert resposta.status_code == 201
        assert resposta.json()["adreca_recollida"] == ADRECA_PREDETERMINADA
        assert Devolucio.objects.get().adreca_recollida == ADRECA_PREDETERMINADA

    def test_sense_predeterminada_es_recull_a_la_del_perfil(self, client, lector, biblioteca):
        crea_adreca(lector, "C/ de Sants 20", predeterminada=False)
        prestec = crea_prestec(lector, biblioteca)

        resposta = client.post(URL_DEVOLUCIONS, {"prestecs": [prestec.pk], "tipus": "domicili"}, format="json")

        assert resposta.status_code == 201
        assert resposta.json()["adreca_recollida"] == ADRECA_PERFIL

    def test_l_adreca_indicada_te_prioritat(self, client, lector, biblioteca):
        crea_adreca(lector, "C/ de Sants 20", predeterminada=True)
        prestec = crea_prestec(lector, biblioteca)

        resposta = client.post(
            URL_DEVOLUCIONS,
            {"prestecs": [prestec.pk], "tipus": "domicili", "adreca_recollida": "C/ Gran 3, Girona"},
            format="json",
        )

        assert resposta.status_code == 201
        assert resposta.json()["adreca_recollida"] == "C/ Gran 3, Girona"

    def test_sense_predeterminada_ni_perfil_dona_error(self, biblioteca):
        usuari = crea_usuari("sense@example.com", adreca="")
        prestec = crea_prestec(usuari, biblioteca)
        client = APIClient()
        client.force_authenticate(usuari)

        resposta = client.post(URL_DEVOLUCIONS, {"prestecs": [prestec.pk], "tipus": "domicili"}, format="json")

        assert resposta.status_code == 400
        assert resposta.json() == {
            "adreca_recollida": ["Indica l'adreça on s'han de recollir els llibres."]
        }
        assert not Devolucio.objects.exists()

    def test_a_la_biblioteca_no_porta_la_predeterminada(self, client, lector, biblioteca):
        crea_adreca(lector, "C/ de Sants 20", predeterminada=True)
        prestec = crea_prestec(lector, biblioteca)

        resposta = client.post(URL_DEVOLUCIONS, {"prestecs": [prestec.pk], "tipus": "biblioteca"}, format="json")

        assert resposta.status_code == 201
        assert resposta.json()["adreca_recollida"] == ""
