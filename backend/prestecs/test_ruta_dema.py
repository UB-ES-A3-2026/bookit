"""Ruta de demà del repartidor (US25-T1): es pot consultar però no es pot marcar."""

from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework import status

from prestecs.models import Comanda, Parada, Ruta
from prestecs.test_ruta_avui import (
    client_repartidor,
    crea_biblioteca,
    crea_repartidor,
    crea_usuari,
)

pytestmark = pytest.mark.django_db

URL_RUTA_DEMA = "/api/prestecs/repartidor/ruta-dema/"


def crea_parada(repartidor, data, lector, biblioteca, tipus=Parada.Tipus.RECOLLIDA, ordre=1):
    comanda = Comanda.objects.create(
        usuari=lector,
        biblioteca=biblioteca,
        repartidor=repartidor,
        data_lliurament=data,
        estat=Comanda.Estat.PREPARADA,
    )
    ruta, _ = Ruta.objects.get_or_create(repartidor=repartidor, data=data)
    return Parada.objects.create(ruta=ruta, comanda=comanda, tipus=tipus, ordre=ordre)


def test_retorna_les_parades_de_dema_i_no_les_d_avui():
    avui = timezone.localdate()
    dema = avui + timedelta(days=1)
    repartidor = crea_repartidor()
    lector = crea_usuari()
    biblioteca = crea_biblioteca()
    crea_parada(repartidor, avui, lector, biblioteca)
    parada_dema = crea_parada(repartidor, dema, lector, biblioteca)

    resposta = client_repartidor(repartidor).get(URL_RUTA_DEMA)

    assert resposta.status_code == status.HTTP_200_OK
    assert [parada["id"] for parada in resposta.json()] == [parada_dema.pk]


def test_sense_ruta_de_dema_retorna_una_llista_buida():
    repartidor = crea_repartidor()

    resposta = client_repartidor(repartidor).get(URL_RUTA_DEMA)

    assert resposta.status_code == status.HTTP_200_OK
    assert resposta.json() == []


def test_una_parada_de_dema_no_es_pot_completar():
    dema = timezone.localdate() + timedelta(days=1)
    repartidor = crea_repartidor()
    parada = crea_parada(repartidor, dema, crea_usuari(), crea_biblioteca())

    resposta = client_repartidor(repartidor).post(
        f"/api/prestecs/repartidor/parades/{parada.pk}/completar/"
    )

    assert resposta.status_code == status.HTTP_409_CONFLICT
    parada.refresh_from_db()
    assert parada.estat == Parada.Estat.PENDENT
    assert parada.comanda.estat == Comanda.Estat.PREPARADA


def test_una_parada_de_dema_no_es_pot_marcar_com_a_fallida():
    dema = timezone.localdate() + timedelta(days=1)
    repartidor = crea_repartidor()
    parada = crea_parada(repartidor, dema, crea_usuari(), crea_biblioteca())

    resposta = client_repartidor(repartidor).post(
        f"/api/prestecs/repartidor/parades/{parada.pk}/fallida/",
        {"motiu": "No hi havia ningú"},
        format="json",
    )

    assert resposta.status_code == status.HTTP_409_CONFLICT
    parada.refresh_from_db()
    assert parada.estat == Parada.Estat.PENDENT
