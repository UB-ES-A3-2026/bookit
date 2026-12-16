"""Flux complet de les coordenades de les biblioteques (US28-T3).

A diferència dels tests de la T1 i la T2, aquí no se substitueix
`geocodifica_text`: se simula la resposta de Nominatim a `urlopen`, de manera que
es prova tot el camí, des del registre o l'admin fins al mapa de la ruta.
"""

import json
from datetime import date
from decimal import Decimal
from io import StringIO
from urllib.error import URLError
from urllib.parse import parse_qs, urlparse

import pytest
from django.core.management import call_command
from rest_framework import status

from prestecs.models import Comanda, Parada, Ruta
from prestecs.test_ruta_avui import (
    URL_RUTA_AVUI,
    client_repartidor,
    crea_biblioteca,
    crea_repartidor,
    crea_usuari,
)
from usuaris.models import Biblioteca, Usuari

pytestmark = pytest.mark.django_db

AVUI = date(2026, 11, 24)
RESULTAT_NOMINATIM = [{"lat": "41.3851244", "lon": "2.1734035"}]
COORDENADES = (Decimal("41.385124"), Decimal("2.173404"))


class RespostaFalsa:
    def __init__(self, cos):
        self.cos = cos

    def read(self):
        return self.cos

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class NominatimFals:
    """Fa de Nominatim: retorna sempre el mateix resultat i recorda les consultes."""

    def __init__(self, resultat=RESULTAT_NOMINATIM, cos=None, error=None):
        self.cos = cos if cos is not None else json.dumps(resultat).encode()
        self.error = error
        self.consultes = []

    def __call__(self, peticio, timeout):
        self.consultes.append(parse_qs(urlparse(peticio.full_url).query)["q"][0])
        if self.error:
            raise self.error
        return RespostaFalsa(self.cos)


@pytest.fixture
def nominatim(monkeypatch):
    def instal_la(**opcions):
        fals = NominatimFals(**opcions)
        monkeypatch.setattr("usuaris.geocodificacio.urlopen", fals)
        return fals

    return instal_la


@pytest.fixture
def admin_client(client):
    admin = Usuari.objects.create_superuser(
        "admin@example.com",
        "Llibres-de-tardor-24",
        {"name": "Admin", "address": "C/ Major 1", "library_card_number": "admin-bookit"},
    )
    client.force_login(admin)
    return client


def desa_a_l_admin(client, biblioteca, **canvis):
    dades = {
        "nom": biblioteca.nom,
        "carrer": biblioteca.carrer,
        "numero_porta": biblioteca.numero_porta,
        "latitud": "" if biblioteca.latitud is None else str(biblioteca.latitud),
        "longitud": "" if biblioteca.longitud is None else str(biblioteca.longitud),
    }
    dades.update(canvis)
    return client.post(
        f"/admin/usuaris/biblioteca/{biblioteca.pk}/change/", dades, follow=True
    )


def missatges(resposta):
    return [str(missatge) for missatge in resposta.context["messages"]]


def perfil(usuari_biblioteca):
    return Biblioteca.objects.get(usuari=usuari_biblioteca)


def coordenades_de_la_recollida(monkeypatch, usuari_biblioteca):
    """Posa una comanda de la biblioteca a la ruta d'avui i retorna on surt la recollida."""
    monkeypatch.setattr("prestecs.views.timezone.localdate", lambda: AVUI)
    repartidor = crea_repartidor()
    comanda = Comanda.objects.create(
        usuari=crea_usuari(),
        biblioteca=usuari_biblioteca,
        repartidor=repartidor,
        data_lliurament=AVUI,
        estat=Comanda.Estat.PREPARADA,
    )
    ruta = Ruta.objects.create(repartidor=repartidor, data=AVUI)
    Parada.objects.create(ruta=ruta, comanda=comanda, tipus=Parada.Tipus.RECOLLIDA, ordre=1)
    Parada.objects.create(ruta=ruta, comanda=comanda, tipus=Parada.Tipus.LLIVRAMENT, ordre=2)

    resposta = client_repartidor(repartidor).get(URL_RUTA_AVUI)

    assert resposta.status_code == status.HTTP_200_OK
    recollida = resposta.data[0]["adreca"]
    return recollida["latitud"], recollida["longitud"]


class TestRegistre:
    def test_el_registre_d_una_biblioteca_no_consulta_el_geocodificador(
        self, client, nominatim
    ):
        fals = nominatim()

        resposta = client.post(
            "/api/auth/register/biblioteca/",
            {"nom": "Biblioteca Central", "correu": "biblioteca@example.com"},
            content_type="application/json",
        )

        assert resposta.status_code == status.HTTP_201_CREATED
        assert fals.consultes == []
        biblioteca = Biblioteca.objects.get(usuari__email="biblioteca@example.com")
        assert biblioteca.latitud is None
        assert biblioteca.longitud is None


class TestCanviDAdreca:
    def test_desa_les_coordenades_que_retorna_nominatim(self, admin_client, nominatim):
        fals = nominatim()
        biblioteca = perfil(crea_biblioteca())

        desa_a_l_admin(admin_client, biblioteca, carrer="Plaça de Catalunya", numero_porta="1")

        assert fals.consultes == ["Plaça de Catalunya 1, Catalunya, Espanya"]
        biblioteca.refresh_from_db()
        assert (biblioteca.latitud, biblioteca.longitud) == COORDENADES

    def test_canviar_nomes_el_numero_tambe_recalcula(self, admin_client, nominatim):
        fals = nominatim()
        biblioteca = perfil(crea_biblioteca())
        Biblioteca.objects.filter(pk=biblioteca.pk).update(
            carrer="Plaça de Catalunya", numero_porta="1"
        )
        biblioteca.refresh_from_db()

        desa_a_l_admin(admin_client, biblioteca, numero_porta="3")

        assert fals.consultes == ["Plaça de Catalunya 3, Catalunya, Espanya"]

    def test_esborrar_el_carrer_treu_les_coordenades_sense_consultar_res(
        self, admin_client, nominatim
    ):
        fals = nominatim()
        biblioteca = perfil(crea_biblioteca())
        Biblioteca.objects.filter(pk=biblioteca.pk).update(
            carrer="Plaça de Catalunya",
            numero_porta="1",
            latitud=COORDENADES[0],
            longitud=COORDENADES[1],
        )
        biblioteca.refresh_from_db()

        desa_a_l_admin(
            admin_client,
            biblioteca,
            carrer="",
            numero_porta="",
            latitud=str(COORDENADES[0]),
            longitud=str(COORDENADES[1]),
        )

        assert fals.consultes == []
        biblioteca.refresh_from_db()
        assert biblioteca.latitud is None
        assert biblioteca.longitud is None

    def test_la_ruta_mostra_la_recollida_a_l_adreca_nova(
        self, admin_client, nominatim, monkeypatch
    ):
        nominatim()
        usuari_biblioteca = crea_biblioteca()

        desa_a_l_admin(
            admin_client,
            perfil(usuari_biblioteca),
            carrer="Plaça de Catalunya",
            numero_porta="1",
        )

        assert coordenades_de_la_recollida(monkeypatch, usuari_biblioteca) == (
            41.385124,
            2.173404,
        )


class TestOrdrePerALesExistents:
    def executa(self):
        sortida = StringIO()
        call_command("geocodifica_biblioteques", "--pausa", "0", stdout=sortida)
        return sortida.getvalue()

    def test_una_biblioteca_antiga_surt_al_mapa_despres_de_l_ordre(
        self, nominatim, monkeypatch
    ):
        fals = nominatim()
        usuari_biblioteca = crea_biblioteca()
        Biblioteca.objects.filter(usuari=usuari_biblioteca).update(
            carrer="Carrer de Sant Pau", numero_porta="10"
        )

        sortida = self.executa()

        assert fals.consultes == ["Carrer de Sant Pau 10, Catalunya, Espanya"]
        assert "Amb coordenades: 1." in sortida
        assert coordenades_de_la_recollida(monkeypatch, usuari_biblioteca) == (
            41.385124,
            2.173404,
        )

    def test_sense_xarxa_l_ordre_acaba_i_ho_diu(self, nominatim):
        nominatim(error=URLError("sense xarxa"))
        usuari_biblioteca = crea_biblioteca()
        Biblioteca.objects.filter(usuari=usuari_biblioteca).update(
            carrer="Carrer de Sant Pau", numero_porta="10"
        )

        sortida = self.executa()

        assert "Biblioteques processades: 1. Amb coordenades: 0." in sortida
        assert "No s'ha trobat l'adreça de Biblioteca Central" in sortida
        assert perfil(usuari_biblioteca).latitud is None


class TestAdrecaQueNoEsTroba:
    def test_l_admin_avisa_i_esborra_les_coordenades_antigues(
        self, admin_client, nominatim, monkeypatch
    ):
        nominatim(resultat=[])
        usuari_biblioteca = crea_biblioteca()
        Biblioteca.objects.filter(usuari=usuari_biblioteca).update(
            carrer="Plaça de Catalunya",
            numero_porta="1",
            latitud=COORDENADES[0],
            longitud=COORDENADES[1],
        )
        biblioteca = perfil(usuari_biblioteca)

        resposta = desa_a_l_admin(admin_client, biblioteca, carrer="Carrer que no existeix")

        assert any("No s'han pogut calcular les coordenades" in m for m in missatges(resposta))
        biblioteca.refresh_from_db()
        assert biblioteca.latitud is None
        assert biblioteca.longitud is None
        assert coordenades_de_la_recollida(monkeypatch, usuari_biblioteca) == (None, None)

    @pytest.mark.parametrize(
        "opcions",
        [
            {"cos": b"no es json"},
            {"resultat": [{"lat": "no-es-un-numero", "lon": "2.17"}]},
            {"error": TimeoutError()},
        ],
        ids=["resposta-no-json", "coordenades-invalides", "temps-esgotat"],
    )
    def test_una_resposta_dolenta_es_tracta_com_a_no_trobada(
        self, admin_client, nominatim, opcions
    ):
        nominatim(**opcions)
        biblioteca = perfil(crea_biblioteca())

        resposta = desa_a_l_admin(
            admin_client, biblioteca, carrer="Plaça de Catalunya", numero_porta="1"
        )

        assert resposta.status_code == 200
        biblioteca.refresh_from_db()
        assert biblioteca.latitud is None
        assert any("No s'han pogut calcular les coordenades" in m for m in missatges(resposta))
