"""Fitxa d'un llibre amb les valoracions (US32-T2)."""

from datetime import date, timedelta

import pytest
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken

from cataleg.models import ExemplarBiblioteca, Llibre, Valoracio
from prestecs.models import Comanda, LiniaComanda, Prestec
from usuaris.models import Biblioteca, Usuari

pytestmark = pytest.mark.django_db


def crea_usuari(correu, rol=Usuari.Role.USUARI):
    usuari = Usuari.objects.create_user(
        correu,
        "Llibres-de-tardor-24",
        {
            "name": correu.split("@")[0],
            "address": "C/ de la Muntanya 12, Barcelona",
            "library_card_number": correu,
            "role": rol,
        },
    )
    if rol != Usuari.Role.USUARI:
        Usuari.objects.filter(pk=usuari.pk).update(is_active=True)
        usuari.refresh_from_db()
    return usuari


def crea_prestec(usuari, llibre, biblioteca, tornat=True):
    comanda = Comanda.objects.create(usuari=usuari, biblioteca=biblioteca, estat=Comanda.Estat.LLIURADA)
    linia = LiniaComanda.objects.create(comanda=comanda, llibre=llibre)
    avui = date.today()
    return Prestec.objects.create(
        linia=linia,
        usuari=usuari,
        llibre=llibre,
        biblioteca=biblioteca,
        data_inici=avui - timedelta(days=30),
        data_limit=avui,
        data_devolucio=avui if tornat else None,
    )


def client_de(usuari):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {AccessToken.for_user(usuari)}")
    return client


def url(llibre_id):
    return f"/api/cataleg/llibres/{llibre_id}/"


@pytest.fixture
def biblioteca():
    usuari = crea_usuari("biblioteca@example.com", Usuari.Role.BIBLIOTECA)
    Biblioteca.objects.create(usuari=usuari, nom="Biblioteca Montbau")
    return usuari


@pytest.fixture
def llibre(biblioteca):
    llibre = Llibre.objects.create(titol="Solitud", autor="Víctor Català", isbn="9788475882574", portada="")
    ExemplarBiblioteca.objects.create(llibre=llibre, biblioteca=biblioteca, quantitat=2)
    return llibre


@pytest.fixture
def lectora():
    return crea_usuari("laia@example.com")


class TestDadesDelLlibre:
    def test_un_visitant_veu_el_llibre_sense_dades_personals(self, llibre, biblioteca):
        altres = [crea_usuari(f"lector{n}@example.com") for n in range(2)]
        Valoracio.objects.create(llibre=llibre, usuari=altres[0], puntuacio=4)
        Valoracio.objects.create(llibre=llibre, usuari=altres[1], puntuacio=5)

        resposta = APIClient().get(url(llibre.id))

        assert resposta.status_code == 200
        assert resposta.json() == {
            "id": llibre.id,
            "titol": "Solitud",
            "autor": "Víctor Català",
            "isbn": "9788475882574",
            "portada": "",
            "disponible": True,
            "mitjana_valoracions": 4.5,
            "nombre_valoracions": 2,
            "la_meva_valoracio": None,
            "pot_valorar": False,
        }

    def test_sense_valoracions_la_mitjana_es_null(self, llibre):
        dades = APIClient().get(url(llibre.id)).json()

        assert dades["mitjana_valoracions"] is None
        assert dades["nombre_valoracions"] == 0

    def test_sense_exemplars_no_esta_disponible(self, llibre):
        ExemplarBiblioteca.objects.update(quantitat=0)

        assert APIClient().get(url(llibre.id)).json()["disponible"] is False

    def test_les_dades_coincideixen_amb_la_cerca(self, llibre, lectora):
        Valoracio.objects.create(llibre=llibre, usuari=lectora, puntuacio=3)

        fitxa = APIClient().get(url(llibre.id)).json()
        cerca = APIClient().get("/api/cataleg/llibres/", {"q": "Solitud"}).json()["results"][0]

        assert {camp: fitxa[camp] for camp in cerca} == cerca

    def test_llibre_inexistent_retorna_404(self):
        assert APIClient().get(url(999)).status_code == 404

    def test_un_token_invalid_es_tracta_com_una_visita(self, llibre):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION="Bearer no-es-un-token")

        resposta = client.get(url(llibre.id))

        assert resposta.status_code == 200
        assert resposta.json()["pot_valorar"] is False


class TestLaMevaValoracio:
    def test_un_lector_que_ha_tornat_el_llibre_el_pot_valorar(self, llibre, lectora, biblioteca):
        crea_prestec(lectora, llibre, biblioteca)

        dades = client_de(lectora).get(url(llibre.id)).json()

        assert dades["pot_valorar"] is True
        assert dades["la_meva_valoracio"] is None

    def test_veu_la_seva_puntuacio_i_no_la_dels_altres(self, llibre, lectora, biblioteca):
        crea_prestec(lectora, llibre, biblioteca)
        Valoracio.objects.create(llibre=llibre, usuari=lectora, puntuacio=2)
        Valoracio.objects.create(llibre=llibre, usuari=crea_usuari("pau@example.com"), puntuacio=5)

        dades = client_de(lectora).get(url(llibre.id)).json()

        assert dades["la_meva_valoracio"] == 2
        assert dades["mitjana_valoracions"] == 3.5
        assert dades["nombre_valoracions"] == 2

    def test_la_seva_valoracio_d_un_altre_llibre_no_compta(self, llibre, lectora):
        altre = Llibre.objects.create(titol="Mirall trencat", autor="Mercè Rodoreda", isbn="9788466410793")
        Valoracio.objects.create(llibre=altre, usuari=lectora, puntuacio=5)

        dades = client_de(lectora).get(url(llibre.id)).json()

        assert dades["la_meva_valoracio"] is None

    def test_no_el_pot_valorar_si_encara_el_te(self, llibre, lectora, biblioteca):
        crea_prestec(lectora, llibre, biblioteca, tornat=False)

        assert client_de(lectora).get(url(llibre.id)).json()["pot_valorar"] is False

    def test_no_el_pot_valorar_si_no_l_ha_tingut_mai(self, llibre, lectora, biblioteca):
        crea_prestec(crea_usuari("pau@example.com"), llibre, biblioteca)

        assert client_de(lectora).get(url(llibre.id)).json()["pot_valorar"] is False

    @pytest.mark.parametrize("rol", [Usuari.Role.BIBLIOTECA, Usuari.Role.REPARTIDOR])
    def test_biblioteques_i_repartidors_no_poden_valorar(self, llibre, biblioteca, rol):
        compte = crea_usuari(f"{rol}-compte@example.com", rol)
        crea_prestec(compte, llibre, biblioteca)

        dades = client_de(compte).get(url(llibre.id)).json()

        assert dades["pot_valorar"] is False

    def test_un_compte_desactivat_no_pot_valorar(self, llibre, lectora, biblioteca):
        crea_prestec(lectora, llibre, biblioteca)
        client = APIClient()
        Usuari.objects.filter(pk=lectora.pk).update(is_active=False)
        lectora.refresh_from_db()
        client.force_authenticate(lectora)

        assert client.get(url(llibre.id)).json()["pot_valorar"] is False
