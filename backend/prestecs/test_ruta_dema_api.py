"""Tests de l'endpoint de la ruta de demà del repartidor (US25-T2).

GET /api/prestecs/repartidor/ruta-dema/ retorna les parades de la ruta del dia
següent en l'ordre en què s'han de fer, només al repartidor validat que la té
assignada i sense barrejar-hi les d'avui ni les d'altres dies.
"""

from datetime import date, timedelta

import pytest
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken

from prestecs.models import Comanda, Parada, Ruta
from prestecs.test_ruta_avui import (
    client_repartidor,
    crea_biblioteca,
    crea_repartidor,
    crea_usuari,
)
from usuaris.models import PerfilRepartidor

pytestmark = pytest.mark.django_db

URL_RUTA_DEMA = "/api/prestecs/repartidor/ruta-dema/"
URL_RUTA_AVUI = "/api/prestecs/repartidor/ruta-avui/"
AVUI = date(2026, 11, 24)
DEMA = date(2026, 11, 25)


@pytest.fixture(autouse=True)
def avui_fix(monkeypatch):
    monkeypatch.setattr("prestecs.views.timezone.localdate", lambda: AVUI)


def crea_comanda(repartidor, data=DEMA, lector=None, biblioteca=None):
    return Comanda.objects.create(
        usuari=lector or crea_usuari(),
        biblioteca=biblioteca or crea_biblioteca(),
        repartidor=repartidor,
        data_lliurament=data,
    )


def crea_parada(repartidor, data, comanda, tipus=Parada.Tipus.RECOLLIDA, ordre=1):
    ruta, _ = Ruta.objects.get_or_create(repartidor=repartidor, data=data)
    return Parada.objects.create(ruta=ruta, comanda=comanda, tipus=tipus, ordre=ordre)


class TestOrdreDeLaRuta:
    def test_la_recollida_va_abans_del_lliurament_de_la_mateixa_comanda(self):
        repartidor = crea_repartidor()
        comanda = crea_comanda(repartidor)
        crea_parada(repartidor, DEMA, comanda, Parada.Tipus.LLIVRAMENT, ordre=1)
        crea_parada(repartidor, DEMA, comanda, Parada.Tipus.RECOLLIDA, ordre=2)

        resposta = client_repartidor(repartidor).get(URL_RUTA_DEMA)

        assert resposta.status_code == status.HTTP_200_OK
        assert [parada["tipus"] for parada in resposta.data] == [
            "recollida",
            "lliurament",
        ]
        assert [parada["ordre"] for parada in resposta.data] == [1, 2]

    def test_cada_parada_porta_la_seva_adreca(self):
        repartidor = crea_repartidor()
        comanda = crea_comanda(repartidor)
        crea_parada(repartidor, DEMA, comanda, Parada.Tipus.RECOLLIDA, ordre=1)
        crea_parada(repartidor, DEMA, comanda, Parada.Tipus.LLIVRAMENT, ordre=2)

        resposta = client_repartidor(repartidor).get(URL_RUTA_DEMA)

        assert resposta.data[0]["adreca"]["biblioteca"]["nom"] == "Biblioteca Central"
        assert resposta.data[1]["adreca"]["text"] == "C/ Major 1"

    def test_dues_consultes_seguides_retornen_el_mateix_ordre(self):
        repartidor = crea_repartidor()
        comanda = crea_comanda(repartidor)
        crea_parada(repartidor, DEMA, comanda, Parada.Tipus.LLIVRAMENT, ordre=1)
        crea_parada(repartidor, DEMA, comanda, Parada.Tipus.RECOLLIDA, ordre=2)
        client = client_repartidor(repartidor)

        primera = [parada["id"] for parada in client.get(URL_RUTA_DEMA).data]
        segona = [parada["id"] for parada in client.get(URL_RUTA_DEMA).data]

        assert primera == segona

    def test_les_parades_inclouen_l_estat_de_la_parada_i_de_la_comanda(self):
        repartidor = crea_repartidor()
        crea_parada(repartidor, DEMA, crea_comanda(repartidor))

        resposta = client_repartidor(repartidor).get(URL_RUTA_DEMA)

        assert resposta.data[0]["estat_parada"] == Parada.Estat.PENDENT
        assert resposta.data[0]["estat"] == Comanda.Estat.REBUDA


class TestSenseRuta:
    def test_una_ruta_de_dema_sense_parades_retorna_una_llista_buida(self):
        repartidor = crea_repartidor()
        Ruta.objects.create(repartidor=repartidor, data=DEMA)

        resposta = client_repartidor(repartidor).get(URL_RUTA_DEMA)

        assert resposta.status_code == status.HTTP_200_OK
        assert resposta.data == []

    def test_si_nomes_hi_ha_ruta_avui_la_de_dema_es_buida(self):
        repartidor = crea_repartidor()
        crea_parada(repartidor, AVUI, crea_comanda(repartidor, data=AVUI))

        resposta = client_repartidor(repartidor).get(URL_RUTA_DEMA)

        assert resposta.status_code == status.HTTP_200_OK
        assert resposta.data == []
