"""Valorar un llibre retornat (US32-T1): crear, canviar i treure la valoració."""

from datetime import date, timedelta

import pytest
from rest_framework.test import APIClient

from cataleg.models import ExemplarBiblioteca, Llibre, Valoracio
from prestecs.models import Comanda, LiniaComanda, Prestec
from usuaris.models import Biblioteca, Usuari

pytestmark = pytest.mark.django_db

NOMES_TORNATS = "Només pots valorar els llibres que has tingut en préstec i ja has tornat."
PUNTUACIO_INVALIDA = "La puntuació ha de ser un nombre enter de l'1 al 5."
SENSE_PERMISOS = "No té permisos per realitzar aquesta acció."


def crea_usuari(correu, rol=Usuari.Role.USUARI):
    return Usuari.objects.create_user(
        correu,
        "Llibres-de-tardor-24",
        {
            "name": correu.split("@")[0],
            "address": "C/ de la Muntanya 12, Barcelona",
            "library_card_number": correu,
            "role": rol,
        },
    )


def crea_biblioteca():
    usuari = crea_usuari("biblioteca@example.com", Usuari.Role.BIBLIOTECA)
    Usuari.objects.filter(pk=usuari.pk).update(is_active=True)
    return Biblioteca.objects.create(usuari=usuari, nom="Biblioteca Montbau").usuari


def crea_llibre(titol="Solitud", isbn="9788475882574"):
    return Llibre.objects.create(titol=titol, autor="Víctor Català", isbn=isbn)


def crea_prestec(usuari, llibre, biblioteca, tornat=True):
    ExemplarBiblioteca.objects.get_or_create(llibre=llibre, biblioteca=biblioteca, defaults={"quantitat": 1})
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
    client.force_authenticate(usuari)
    return client


def url(llibre_id):
    return f"/api/cataleg/llibres/{llibre_id}/valoracio/"


@pytest.fixture
def biblioteca():
    return crea_biblioteca()


@pytest.fixture
def lectora():
    return crea_usuari("laia@example.com")


@pytest.fixture
def llibre():
    return crea_llibre()


@pytest.fixture
def tornat(lectora, llibre, biblioteca):
    """La lectora ha tingut el llibre en préstec i ja l'ha tornat."""
    return crea_prestec(lectora, llibre, biblioteca)


class TestValorar:
    def test_valora_un_llibre_que_ha_tornat(self, lectora, llibre, tornat):
        resposta = client_de(lectora).put(url(llibre.id), {"puntuacio": 4}, format="json")

        assert resposta.status_code == 201
        assert resposta.json() == {"llibre": llibre.id, "puntuacio": 4}
        valoracio = Valoracio.objects.get()
        assert (valoracio.usuari, valoracio.llibre, valoracio.puntuacio) == (lectora, llibre, 4)

    def test_canvia_la_valoracio_sense_duplicar_la(self, lectora, llibre, tornat):
        client = client_de(lectora)
        client.put(url(llibre.id), {"puntuacio": 4}, format="json")

        resposta = client.put(url(llibre.id), {"puntuacio": 2}, format="json")

        assert resposta.status_code == 200
        assert resposta.json() == {"llibre": llibre.id, "puntuacio": 2}
        assert Valoracio.objects.count() == 1
        assert Valoracio.objects.get().puntuacio == 2

    @pytest.mark.parametrize("puntuacio", [1, 5, "3"])
    def test_accepta_les_puntuacions_de_l_1_al_5(self, lectora, llibre, tornat, puntuacio):
        resposta = client_de(lectora).put(url(llibre.id), {"puntuacio": puntuacio}, format="json")

        assert resposta.status_code == 201
        assert resposta.json()["puntuacio"] == int(puntuacio)

    def test_n_hi_ha_prou_amb_haver_lo_tornat_una_vegada(self, lectora, llibre, biblioteca, tornat):
        crea_prestec(lectora, llibre, biblioteca, tornat=False)

        resposta = client_de(lectora).put(url(llibre.id), {"puntuacio": 5}, format="json")

        assert resposta.status_code == 201

    def test_el_camp_usuari_del_cos_no_canvia_qui_valora(self, lectora, llibre, tornat):
        altra = crea_usuari("pau@example.com")

        resposta = client_de(lectora).put(
            url(llibre.id), {"puntuacio": 3, "usuari": altra.id, "llibre": 999}, format="json"
        )

        assert resposta.status_code == 201
        assert Valoracio.objects.get().usuari == lectora
        assert Valoracio.objects.get().llibre == llibre

    def test_dos_lectors_valoren_el_mateix_llibre(self, lectora, llibre, biblioteca, tornat):
        altra = crea_usuari("pau@example.com")
        crea_prestec(altra, llibre, biblioteca)

        client_de(lectora).put(url(llibre.id), {"puntuacio": 4}, format="json")
        client_de(altra).put(url(llibre.id), {"puntuacio": 2}, format="json")

        assert sorted(Valoracio.objects.values_list("puntuacio", flat=True)) == [2, 4]


class TestNomesLlibresTornats:
    def test_no_pot_valorar_un_llibre_que_no_ha_tingut_mai(self, lectora, llibre):
        resposta = client_de(lectora).put(url(llibre.id), {"puntuacio": 4}, format="json")

        assert resposta.status_code == 403
        assert resposta.json() == {"detail": NOMES_TORNATS}
        assert not Valoracio.objects.exists()

    def test_no_pot_valorar_un_llibre_que_encara_te(self, lectora, llibre, biblioteca):
        crea_prestec(lectora, llibre, biblioteca, tornat=False)

        resposta = client_de(lectora).put(url(llibre.id), {"puntuacio": 4}, format="json")

        assert resposta.status_code == 403
        assert resposta.json() == {"detail": NOMES_TORNATS}

    def test_no_compta_el_prestec_retornat_d_un_altre_lector(self, lectora, llibre, biblioteca):
        crea_prestec(crea_usuari("pau@example.com"), llibre, biblioteca)

        resposta = client_de(lectora).put(url(llibre.id), {"puntuacio": 4}, format="json")

        assert resposta.status_code == 403

    def test_no_compta_un_altre_llibre_retornat(self, lectora, llibre, biblioteca):
        crea_prestec(lectora, crea_llibre("Mirall trencat", "9788466410793"), biblioteca)

        resposta = client_de(lectora).put(url(llibre.id), {"puntuacio": 4}, format="json")

        assert resposta.status_code == 403


class TestPuntuacioInvalida:
    @pytest.mark.parametrize("cos", [
        {},
        {"puntuacio": None},
        {"puntuacio": ""},
        {"puntuacio": 0},
        {"puntuacio": 6},
        {"puntuacio": -1},
        {"puntuacio": 3.5},
        {"puntuacio": "quatre"},
        {"puntuacio": True},
    ])
    def test_rebutja_la_puntuacio(self, lectora, llibre, tornat, cos):
        resposta = client_de(lectora).put(url(llibre.id), cos, format="json")

        assert resposta.status_code == 400
        assert resposta.json() == {"puntuacio": [PUNTUACIO_INVALIDA]}
        assert not Valoracio.objects.exists()

    def test_una_puntuacio_invalida_no_canvia_la_que_hi_havia(self, lectora, llibre, tornat):
        client = client_de(lectora)
        client.put(url(llibre.id), {"puntuacio": 4}, format="json")

        resposta = client.put(url(llibre.id), {"puntuacio": 9}, format="json")

        assert resposta.status_code == 400
        assert Valoracio.objects.get().puntuacio == 4


class TestTreureLaValoracio:
    def test_treu_la_valoracio(self, lectora, llibre, tornat):
        client = client_de(lectora)
        client.put(url(llibre.id), {"puntuacio": 4}, format="json")

        resposta = client.delete(url(llibre.id))

        assert resposta.status_code == 204
        assert not Valoracio.objects.exists()

    def test_sense_valoracio_tambe_retorna_204(self, lectora, llibre):
        resposta = client_de(lectora).delete(url(llibre.id))

        assert resposta.status_code == 204

    def test_nomes_treu_la_seva(self, lectora, llibre, biblioteca, tornat):
        altra = crea_usuari("pau@example.com")
        Valoracio.objects.create(usuari=altra, llibre=llibre, puntuacio=2)
        client = client_de(lectora)
        client.put(url(llibre.id), {"puntuacio": 4}, format="json")

        client.delete(url(llibre.id))

        assert list(Valoracio.objects.values_list("usuari", "puntuacio")) == [(altra.id, 2)]

    def test_despres_de_treure_la_la_pot_tornar_a_posar(self, lectora, llibre, tornat):
        client = client_de(lectora)
        client.put(url(llibre.id), {"puntuacio": 4}, format="json")
        client.delete(url(llibre.id))

        resposta = client.put(url(llibre.id), {"puntuacio": 1}, format="json")

        assert resposta.status_code == 201


class TestLlibreInexistent:
    @pytest.mark.parametrize("metode", ["put", "delete"])
    def test_retorna_404(self, lectora, metode):
        resposta = getattr(client_de(lectora), metode)(url(999), {"puntuacio": 4}, format="json")

        assert resposta.status_code == 404


class TestPermisos:
    @pytest.mark.parametrize("metode", ["put", "delete"])
    def test_sense_autenticacio_retorna_401(self, llibre, metode):
        resposta = getattr(APIClient(), metode)(url(llibre.id), {"puntuacio": 4}, format="json")

        assert resposta.status_code == 401

    @pytest.mark.parametrize("metode", ["put", "delete"])
    def test_token_invalid_retorna_401(self, llibre, metode):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION="Bearer no-es-un-token")

        resposta = getattr(client, metode)(url(llibre.id), {"puntuacio": 4}, format="json")

        assert resposta.status_code == 401

    @pytest.mark.parametrize("rol", [Usuari.Role.BIBLIOTECA, Usuari.Role.REPARTIDOR])
    @pytest.mark.parametrize("metode", ["put", "delete"])
    def test_biblioteques_i_repartidors_no_poden_valorar(self, llibre, biblioteca, rol, metode):
        compte = crea_usuari(f"{rol}-compte@example.com", rol)
        Usuari.objects.filter(pk=compte.pk).update(is_active=True)
        compte.refresh_from_db()
        crea_prestec(compte, llibre, biblioteca)

        resposta = getattr(client_de(compte), metode)(url(llibre.id), {"puntuacio": 4}, format="json")

        assert resposta.status_code == 403
        assert resposta.json() == {"detail": SENSE_PERMISOS}
        assert not Valoracio.objects.exists()

    def test_un_compte_desactivat_no_pot_valorar(self, lectora, llibre, tornat):
        Usuari.objects.filter(pk=lectora.pk).update(is_active=False)
        lectora.refresh_from_db()

        resposta = client_de(lectora).put(url(llibre.id), {"puntuacio": 4}, format="json")

        assert resposta.status_code == 403
        assert not Valoracio.objects.exists()


class TestCerca:
    def cerca(self):
        resultat = APIClient().get("/api/cataleg/llibres/", {"q": "Solitud"}).json()["results"][0]
        return resultat["mitjana_valoracions"], resultat["nombre_valoracions"]

    def test_la_cerca_te_en_compte_les_valoracions_noves_canviades_i_esborrades(
        self, lectora, llibre, biblioteca, tornat
    ):
        altra = crea_usuari("pau@example.com")
        crea_prestec(altra, llibre, biblioteca)
        assert self.cerca() == (None, 0)

        client_de(lectora).put(url(llibre.id), {"puntuacio": 4}, format="json")
        client_de(altra).put(url(llibre.id), {"puntuacio": 2}, format="json")
        assert self.cerca() == (3.0, 2)

        client_de(altra).put(url(llibre.id), {"puntuacio": 5}, format="json")
        assert self.cerca() == (4.5, 2)

        client_de(lectora).delete(url(llibre.id))
        assert self.cerca() == (5.0, 1)
