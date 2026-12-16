"""Consultar la meva llista d'espera i qui s'hi pot apuntar (US30-T2)."""

from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from cataleg.models import Llibre, LlistaEspera
from usuaris.models import Biblioteca, Usuari

pytestmark = pytest.mark.django_db

URL = "/api/cataleg/llista-espera/"
SENSE_PERMISOS = {"detail": "No té permisos per realitzar aquesta acció."}


def url_llibre(llibre):
    return f"/api/cataleg/llibres/{llibre.pk}/llista-espera/"


def crea_usuari(correu, rol=Usuari.Role.USUARI):
    return Usuari.objects.create_user(
        correu,
        "Llibres-de-tardor-24",
        {
            "name": correu.split("@")[0],
            "address": "C/ Major 1",
            "library_card_number": correu,
            "role": rol,
        },
    )


def client_de(usuari):
    client = APIClient()
    client.force_authenticate(usuari)
    return client


def crea_llibre(titol, isbn):
    return Llibre.objects.create(titol=titol, autor="Mercè Rodoreda", isbn=isbn, portada="")


@pytest.fixture
def lector():
    return crea_usuari("lector@example.com")


@pytest.fixture
def llibre():
    return crea_llibre("La plaça del Diamant", "9788429740011")


def biblioteca():
    usuari = crea_usuari("biblioteca@example.com", Usuari.Role.BIBLIOTECA)
    Biblioteca.objects.create(usuari=usuari, nom="Biblioteca Montbau")
    Usuari.objects.filter(pk=usuari.pk).update(is_active=True)
    usuari.refresh_from_db()
    return usuari


def desactivat():
    usuari = crea_usuari("desactivat@example.com")
    Usuari.objects.filter(pk=usuari.pk).update(is_active=False)
    usuari.refresh_from_db()
    return usuari


ALTRES_COMPTES = {
    "biblioteca": biblioteca,
    "repartidor": lambda: crea_usuari("repartidor@example.com", Usuari.Role.REPARTIDOR),
    "desactivat": desactivat,
}


class TestConsultar:
    def test_llista_els_llibres_del_mes_recent_al_mes_antic(self, lector, llibre):
        altre = crea_llibre("Mirall trencat", "9788429750027")
        antiga = LlistaEspera.objects.create(usuari=lector, llibre=llibre)
        LlistaEspera.objects.filter(pk=antiga.pk).update(data_alta=timezone.now() - timedelta(days=2))
        LlistaEspera.objects.create(usuari=lector, llibre=altre)

        resposta = client_de(lector).get(URL)

        assert resposta.status_code == 200
        dades = resposta.json()
        assert [entrada["llibre"]["titol"] for entrada in dades] == ["Mirall trencat", "La plaça del Diamant"]
        assert dades[1]["llibre"] == {
            "id": llibre.pk,
            "titol": "La plaça del Diamant",
            "autor": "Mercè Rodoreda",
            "portada": "",
        }
        assert set(dades[1]) == {"llibre", "data_alta"}

    def test_buida_si_no_s_ha_apuntat_a_res(self, lector):
        resposta = client_de(lector).get(URL)

        assert resposta.status_code == 200
        assert resposta.json() == []

    def test_no_veu_la_llista_d_altres_usuaris(self, lector, llibre):
        LlistaEspera.objects.create(usuari=crea_usuari("altre@example.com"), llibre=llibre)

        assert client_de(lector).get(URL).json() == []

    def test_reflecteix_apuntar_se_i_sortir_ne(self, lector, llibre):
        client = client_de(lector)

        client.post(url_llibre(llibre))
        assert [e["llibre"]["id"] for e in client.get(URL).json()] == [llibre.pk]

        client.delete(url_llibre(llibre))
        assert client.get(URL).json() == []

    def test_sense_autenticacio_retorna_401(self):
        assert APIClient().get(URL).status_code == 401

    @pytest.mark.parametrize("compte", ALTRES_COMPTES)
    def test_altres_comptes_reben_403(self, compte):
        resposta = client_de(ALTRES_COMPTES[compte]()).get(URL)

        assert resposta.status_code == 403
        assert resposta.json() == SENSE_PERMISOS

    def test_no_accepta_altres_metodes(self, lector):
        assert client_de(lector).post(URL, {}, format="json").status_code == 405


class TestApuntarSeISortirNe:
    @pytest.mark.parametrize("compte", ALTRES_COMPTES)
    @pytest.mark.parametrize("metode", ["post", "delete"])
    def test_altres_comptes_reben_403_i_no_es_desa_res(self, compte, metode, llibre):
        usuari = ALTRES_COMPTES[compte]()

        resposta = getattr(client_de(usuari), metode)(url_llibre(llibre))

        assert resposta.status_code == 403
        assert resposta.json() == SENSE_PERMISOS
        assert not LlistaEspera.objects.exists()

    def test_un_usuari_s_hi_pot_apuntar(self, lector, llibre):
        resposta = client_de(lector).post(url_llibre(llibre))

        assert resposta.status_code == 201
        assert LlistaEspera.objects.filter(usuari=lector, llibre=llibre).exists()
