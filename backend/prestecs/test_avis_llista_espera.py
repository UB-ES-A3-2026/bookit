"""Avís a la llista d'espera quan un llibre torna a estar disponible (US30-T1)."""

from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from cataleg.models import ExemplarBiblioteca, Llibre, LlistaEspera
from prestecs.devolucions import programa_devolucio, rep_devolucio
from prestecs.llista_espera import avisa_llista_espera
from prestecs.models import Comanda, Devolucio, LiniaComanda, Notificacio, Prestec
from prestecs.serveis import cancella_comanda
from usuaris.models import Biblioteca, Usuari

pytestmark = pytest.mark.django_db

URL_CATALEG = "/api/cataleg/biblioteca/llibres/"
URL_NOTIFICACIONS = "/api/prestecs/notificacions/"
TEXT = 'El llibre "Solitud" ja està disponible a Biblioteca Montbau. Ja el pots demanar.'


def url_exemplars(id_llibre):
    return f"{URL_CATALEG}{id_llibre}/exemplars/"


def crea_usuari(correu, rol=Usuari.Role.USUARI, actiu=True):
    usuari = Usuari.objects.create_user(
        correu,
        "Llibres-de-tardor-24",
        {
            "name": correu.split("@")[0],
            "address": "C/ Major 1",
            "library_card_number": correu,
            "role": rol,
        },
    )
    if not actiu:
        Usuari.objects.filter(pk=usuari.pk).update(is_active=False)
    return usuari


def crea_biblioteca(correu="biblioteca@example.com", nom="Biblioteca Montbau"):
    usuari = crea_usuari(correu, Usuari.Role.BIBLIOTECA)
    Biblioteca.objects.create(usuari=usuari, nom=nom)
    # Crear el perfil deixa el compte pendent de verificació.
    Usuari.objects.filter(pk=usuari.pk).update(is_active=True)
    usuari.refresh_from_db()
    return usuari


def client_de(usuari):
    client = APIClient()
    client.force_authenticate(usuari)
    return client


@pytest.fixture
def biblioteca():
    return crea_biblioteca()


@pytest.fixture
def llibre():
    return Llibre.objects.create(titol="Solitud", autor="Víctor Català", isbn="9788466421126")


@pytest.fixture
def lector():
    return crea_usuari("lector@example.com")


@pytest.fixture
def en_espera(llibre):
    """Usuari apuntat a la llista d'espera del llibre."""
    usuari = crea_usuari("espera@example.com")
    LlistaEspera.objects.create(usuari=usuari, llibre=llibre)
    return usuari


def crea_prestec(usuari, biblioteca, llibre):
    comanda = Comanda.objects.create(usuari=usuari, biblioteca=biblioteca, estat=Comanda.Estat.LLIURADA)
    linia = LiniaComanda.objects.create(comanda=comanda, llibre=llibre)
    avui = timezone.localdate()
    return Prestec.objects.create(
        linia=linia,
        usuari=usuari,
        llibre=llibre,
        biblioteca=biblioteca,
        data_inici=avui,
        data_limit=avui + timedelta(days=30),
    )


def crea_comanda(usuari, biblioteca, llibre):
    comanda = Comanda.objects.create(usuari=usuari, biblioteca=biblioteca, estat=Comanda.Estat.REBUDA)
    LiniaComanda.objects.create(comanda=comanda, llibre=llibre)
    return comanda


def avisos(usuari):
    return list(Notificacio.objects.filter(usuari=usuari, llibre__isnull=False).values_list("text", flat=True))


class TestDevolucioRebuda:
    def test_avisa_si_la_biblioteca_no_en_tenia_cap(self, biblioteca, llibre, lector, en_espera):
        ExemplarBiblioteca.objects.create(llibre=llibre, biblioteca=biblioteca, quantitat=0)
        prestec = crea_prestec(lector, biblioteca, llibre)

        rep_devolucio(programa_devolucio(lector, [prestec], Devolucio.Tipus.BIBLIOTECA))

        assert avisos(en_espera) == [TEXT]
        assert not LlistaEspera.objects.filter(usuari=en_espera).exists()

    def test_avisa_si_la_biblioteca_havia_tret_el_llibre_del_cataleg(self, biblioteca, llibre, lector, en_espera):
        prestec = crea_prestec(lector, biblioteca, llibre)

        rep_devolucio(programa_devolucio(lector, [prestec], Devolucio.Tipus.BIBLIOTECA))

        assert avisos(en_espera) == [TEXT]

    def test_no_avisa_si_ja_n_hi_havia_de_disponibles(self, biblioteca, llibre, lector, en_espera):
        ExemplarBiblioteca.objects.create(llibre=llibre, biblioteca=biblioteca, quantitat=2)
        prestec = crea_prestec(lector, biblioteca, llibre)

        rep_devolucio(programa_devolucio(lector, [prestec], Devolucio.Tipus.BIBLIOTECA))

        assert avisos(en_espera) == []
        assert LlistaEspera.objects.filter(usuari=en_espera).exists()


class TestComandaCancellada:
    def test_avisa_si_era_l_ultim_exemplar(self, biblioteca, llibre, lector, en_espera):
        ExemplarBiblioteca.objects.create(llibre=llibre, biblioteca=biblioteca, quantitat=0)

        cancella_comanda(crea_comanda(lector, biblioteca, llibre))

        assert avisos(en_espera) == [TEXT]
        assert ExemplarBiblioteca.objects.get(llibre=llibre).quantitat == 1

    def test_no_avisa_si_en_quedaven(self, biblioteca, llibre, lector, en_espera):
        ExemplarBiblioteca.objects.create(llibre=llibre, biblioteca=biblioteca, quantitat=1)

        cancella_comanda(crea_comanda(lector, biblioteca, llibre))

        assert avisos(en_espera) == []

    def test_no_avisa_si_la_biblioteca_ja_no_l_ofereix(self, biblioteca, llibre, lector, en_espera):
        cancella_comanda(crea_comanda(lector, biblioteca, llibre))

        assert avisos(en_espera) == []
        assert not ExemplarBiblioteca.objects.filter(llibre=llibre).exists()


class TestCataleg:
    def test_avisa_en_afegir_el_llibre_amb_exemplars(self, biblioteca, llibre, en_espera):
        resposta = client_de(biblioteca).post(
            URL_CATALEG,
            {"titol": "Solitud", "autor": "Víctor Català", "isbn": "978-84-664-2112-6", "exemplars": 2},
            format="json",
        )

        assert resposta.status_code == 201
        assert avisos(en_espera) == [TEXT]

    def test_avisa_en_passar_de_cap_exemplar_a_algun(self, biblioteca, llibre, en_espera):
        ExemplarBiblioteca.objects.create(llibre=llibre, biblioteca=biblioteca, quantitat=0)

        resposta = client_de(biblioteca).patch(url_exemplars(llibre.pk), {"exemplars": 3}, format="json")

        assert resposta.status_code == 200
        assert avisos(en_espera) == [TEXT]

    @pytest.mark.parametrize(("abans", "despres"), [(2, 3), (3, 0), (0, 0)])
    def test_no_avisa_en_altres_canvis(self, biblioteca, llibre, en_espera, abans, despres):
        ExemplarBiblioteca.objects.create(llibre=llibre, biblioteca=biblioteca, quantitat=abans)

        resposta = client_de(biblioteca).patch(url_exemplars(llibre.pk), {"exemplars": despres}, format="json")

        assert resposta.status_code == 200
        assert avisos(en_espera) == []

    def test_un_canvi_invalid_no_avisa(self, biblioteca, llibre, en_espera):
        ExemplarBiblioteca.objects.create(llibre=llibre, biblioteca=biblioteca, quantitat=0)

        resposta = client_de(biblioteca).patch(url_exemplars(llibre.pk), {"exemplars": -1}, format="json")

        assert resposta.status_code == 400
        assert avisos(en_espera) == []
        assert LlistaEspera.objects.filter(usuari=en_espera).exists()


class TestQuiRepLAvis:
    def test_tothom_de_la_llista_en_l_ordre_en_que_s_hi_va_apuntar(self, biblioteca, llibre):
        primer, segon = crea_usuari("primer@example.com"), crea_usuari("segon@example.com")
        LlistaEspera.objects.create(usuari=primer, llibre=llibre)
        LlistaEspera.objects.create(usuari=segon, llibre=llibre)

        notificacions = avisa_llista_espera(biblioteca, [llibre.pk])

        assert [n.usuari_id for n in notificacions] == [primer.pk, segon.pk]
        assert not LlistaEspera.objects.exists()

    def test_nomes_els_usuaris_actius_amb_el_rol_d_usuari(self, biblioteca, llibre):
        inactiu = crea_usuari("inactiu@example.com", actiu=False)
        repartidor = crea_usuari("repartidor@example.com", Usuari.Role.REPARTIDOR)
        altra = crea_biblioteca("altra@example.com", "Biblioteca Gràcia")
        for usuari in (inactiu, repartidor, altra):
            LlistaEspera.objects.create(usuari=usuari, llibre=llibre)

        assert avisa_llista_espera(biblioteca, [llibre.pk]) == []
        assert LlistaEspera.objects.count() == 3

    def test_no_toca_la_llista_d_altres_llibres(self, biblioteca, llibre, en_espera):
        altre = Llibre.objects.create(titol="Mirall trencat", autor="Mercè Rodoreda", isbn="9788429740011")
        LlistaEspera.objects.create(usuari=en_espera, llibre=altre)

        avisa_llista_espera(biblioteca, [llibre.pk])

        assert list(LlistaEspera.objects.values_list("llibre_id", flat=True)) == [altre.pk]

    def test_sense_llibres_no_fa_res(self, biblioteca, en_espera):
        assert avisa_llista_espera(biblioteca, []) == []
        assert LlistaEspera.objects.count() == 1

    def test_una_biblioteca_sense_perfil_surt_amb_el_nom_del_compte(self, llibre, en_espera):
        sense_perfil = crea_usuari("sense-perfil@example.com", Usuari.Role.BIBLIOTECA)

        avisa_llista_espera(sense_perfil, [llibre.pk])

        assert avisos(en_espera) == [
            'El llibre "Solitud" ja està disponible a sense-perfil. Ja el pots demanar.'
        ]


def test_l_usuari_veu_l_avis_amb_el_llibre(biblioteca, llibre, en_espera):
    avisa_llista_espera(biblioteca, [llibre.pk])

    [notificacio] = client_de(en_espera).get(URL_NOTIFICACIONS).json()

    assert notificacio["llibre"] == llibre.pk
    assert (notificacio["comanda"], notificacio["devolucio"]) == (None, None)
    assert notificacio["text"] == TEXT
    assert notificacio["llegida"] is False
