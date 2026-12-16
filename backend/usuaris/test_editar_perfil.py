"""Tests de l'edició del perfil, `PATCH /api/auth/me/` (US31-T1).

Casos de `docs/casos-prova-us31.md` (CP-US31-01 a CP-US31-05, CP-US31-12 i
CP-US31-13): un usuari lector canvia el nom, l'adreça i el carnet amb les regles
del registre; el correu, el rol i l'estat no es poden canviar, i les biblioteques
i els repartidors no poden editar res.
"""

import threading
from datetime import timedelta

import pytest
from django.db import connection
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken

from usuaris.models import Adreca, Usuari

URL = "/api/auth/me/"
SENSE_PERMISOS = "No té permisos per realitzar aquesta acció."


def crear_usuari(**camps):
    dades = {
        "email": "anna@example.com",
        "password": "una-contrasenya-segura",
        "name": "Anna Puig",
        "address": "C/ Major 1, 08001 Barcelona",
        "library_card_number": "1234567890",
    }
    return Usuari.objects.create_user(**(dades | camps))


def client_de(usuari):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {AccessToken.for_user(usuari)}")
    return client


@pytest.fixture
def usuari(db):
    return crear_usuari()


@pytest.fixture
def altre(db):
    return crear_usuari(
        email="pere@example.com", name="Pere Vila", library_card_number="0987654321"
    )


class TestEditarElPerfil:
    def test_canvia_el_nom_i_l_adreca(self, usuari):
        resposta = client_de(usuari).patch(
            URL, {"nom": "Anna Puig Soler", "adreca": "C/ Nou 3, 17001 Girona"}, format="json"
        )

        assert resposta.status_code == status.HTTP_200_OK
        assert resposta.data == {
            "id": usuari.id,
            "nom": "Anna Puig Soler",
            "correu": "anna@example.com",
            "rol": "usuari",
            "adreca": "C/ Nou 3, 17001 Girona",
            "num_carnet": "1234567890",
        }
        usuari.refresh_from_db()
        assert usuari.name == "Anna Puig Soler"
        assert usuari.address == "C/ Nou 3, 17001 Girona"

    def test_el_get_mostra_les_dades_noves(self, usuari):
        client = client_de(usuari)
        client.patch(URL, {"nom": "Anna Soler"}, format="json")

        resposta = client.get(URL)

        assert resposta.data["nom"] == "Anna Soler"

    def test_els_camps_que_no_s_envien_no_canvien(self, usuari):
        resposta = client_de(usuari).patch(URL, {"adreca": "C/ Nou 3"}, format="json")

        assert resposta.status_code == status.HTTP_200_OK
        usuari.refresh_from_db()
        assert usuari.name == "Anna Puig"
        assert usuari.library_card_number == "1234567890"
        assert usuari.address == "C/ Nou 3"

    def test_una_peticio_buida_no_canvia_res(self, usuari):
        resposta = client_de(usuari).patch(URL, {}, format="json")

        assert resposta.status_code == status.HTTP_200_OK
        assert resposta.data["nom"] == "Anna Puig"

    def test_s_ignoren_els_espais_del_voltant_del_nom_i_l_adreca(self, usuari):
        client_de(usuari).patch(URL, {"nom": "  Anna  ", "adreca": " C/ Nou 3 "}, format="json")

        usuari.refresh_from_db()
        assert usuari.name == "Anna"
        assert usuari.address == "C/ Nou 3"

    def test_canviar_l_adreca_del_perfil_no_toca_les_adreces_de_lliurament(self, usuari):
        adreca = Adreca.objects.create(
            usuari=usuari, municipi="Barcelona", carrer="C/ Major 1", pis="2n", codi_postal="08001"
        )

        client_de(usuari).patch(URL, {"adreca": "C/ Nou 3"}, format="json")

        adreca.refresh_from_db()
        assert adreca.carrer == "C/ Major 1"


class TestCanviarElCarnet:
    def test_canvia_el_carnet(self, usuari):
        resposta = client_de(usuari).patch(URL, {"num_carnet": "1111111111"}, format="json")

        assert resposta.status_code == status.HTTP_200_OK
        assert resposta.data["num_carnet"] == "1111111111"
        usuari.refresh_from_db()
        assert usuari.library_card_number == "1111111111"

    def test_enviar_el_mateix_carnet_que_ja_te_no_es_un_error(self, usuari):
        resposta = client_de(usuari).patch(URL, {"num_carnet": "1234567890"}, format="json")

        assert resposta.status_code == status.HTTP_200_OK

    def test_el_carnet_antic_queda_lliure_per_a_un_registre_nou(self, usuari):
        client_de(usuari).patch(URL, {"num_carnet": "1111111111"}, format="json")

        resposta = APIClient().post(
            "/api/auth/register/",
            {
                "nom": "Pere Vila",
                "correu": "pere@example.com",
                "adreca": "C/ Major 2",
                "num_carnet": "1234567890",
                "contrasenya": "una-contrasenya-segura",
            },
            format="json",
        )

        assert resposta.status_code == status.HTTP_201_CREATED

    def test_el_carnet_d_un_altre_usuari_es_rebutja(self, usuari, altre):
        resposta = client_de(usuari).patch(URL, {"num_carnet": "0987654321"}, format="json")

        assert resposta.status_code == status.HTTP_400_BAD_REQUEST
        assert resposta.data == {"num_carnet": ["Aquest usuari ja està registrat"]}
        usuari.refresh_from_db()
        assert usuari.library_card_number == "1234567890"

    @pytest.mark.parametrize("carnet", ["123456789", "12345678901", "12345abcde", " 1234567890"])
    def test_un_carnet_amb_format_incorrecte_es_rebutja(self, usuari, carnet):
        resposta = client_de(usuari).patch(URL, {"num_carnet": carnet}, format="json")

        assert resposta.status_code == status.HTTP_400_BAD_REQUEST
        assert resposta.data == {"num_carnet": ["El format d'aquest carnet no és vàlid"]}


class TestCampsInvalids:
    @pytest.mark.parametrize(
        ("camp", "valor"),
        [("nom", ""), ("nom", "   "), ("adreca", ""), ("adreca", "   "), ("num_carnet", "")],
    )
    def test_un_camp_buit_es_rebutja(self, usuari, camp, valor):
        resposta = client_de(usuari).patch(URL, {camp: valor}, format="json")

        assert resposta.status_code == status.HTTP_400_BAD_REQUEST
        assert resposta.data == {camp: ["Aquest camp és obligatori."]}

    def test_un_nom_massa_llarg_es_rebutja(self, usuari):
        resposta = client_de(usuari).patch(URL, {"nom": "a" * 151}, format="json")

        assert resposta.status_code == status.HTTP_400_BAD_REQUEST
        assert "nom" in resposta.data

    def test_si_un_camp_es_invalid_no_es_desa_cap_altre(self, usuari, altre):
        resposta = client_de(usuari).patch(
            URL, {"nom": "Anna Soler", "num_carnet": "0987654321"}, format="json"
        )

        assert resposta.status_code == status.HTTP_400_BAD_REQUEST
        usuari.refresh_from_db()
        assert usuari.name == "Anna Puig"


class TestCampsQueNoEsPodenCanviar:
    def test_el_correu_el_rol_i_l_estat_s_ignoren(self, usuari):
        resposta = client_de(usuari).patch(
            URL,
            {
                "correu": "nou@example.com",
                "rol": "biblioteca",
                "id": 999,
                "is_active": False,
                "is_staff": True,
                "email": "nou@example.com",
                "role": "biblioteca",
                "contrasenya": "una-altra-contrasenya",
                "nom": "Anna Soler",
            },
            format="json",
        )

        assert resposta.status_code == status.HTTP_200_OK
        usuari.refresh_from_db()
        assert usuari.email == "anna@example.com"
        assert usuari.role == Usuari.Role.USUARI
        assert usuari.is_active is True
        assert usuari.is_staff is False
        assert usuari.check_password("una-contrasenya-segura")
        assert usuari.name == "Anna Soler"

    def test_continua_iniciant_sessio_amb_el_mateix_correu(self, usuari):
        client_de(usuari).patch(URL, {"correu": "nou@example.com"}, format="json")

        resposta = APIClient().post(
            "/api/auth/login/",
            {"correu": "anna@example.com", "contrasenya": "una-contrasenya-segura"},
            format="json",
        )

        assert resposta.status_code == status.HTTP_200_OK


class TestPermisos:
    @pytest.mark.parametrize("rol", [Usuari.Role.BIBLIOTECA, Usuari.Role.REPARTIDOR])
    def test_les_biblioteques_i_els_repartidors_no_poden_editar(self, db, rol):
        compte = crear_usuari(role=rol)

        resposta = client_de(compte).patch(URL, {"nom": "Un altre nom"}, format="json")

        assert resposta.status_code == status.HTTP_403_FORBIDDEN
        assert resposta.data == {"detail": SENSE_PERMISOS}
        compte.refresh_from_db()
        assert compte.name == "Anna Puig"

    @pytest.mark.parametrize("rol", [Usuari.Role.BIBLIOTECA, Usuari.Role.REPARTIDOR])
    def test_les_biblioteques_i_els_repartidors_continuen_consultant_les_seves_dades(self, db, rol):
        compte = crear_usuari(role=rol)

        resposta = client_de(compte).get(URL)

        assert resposta.status_code == status.HTTP_200_OK

    def test_cada_usuari_nomes_edita_el_seu_perfil(self, usuari, altre):
        client_de(altre).patch(URL, {"nom": "Pere Soler"}, format="json")

        usuari.refresh_from_db()
        altre.refresh_from_db()
        assert usuari.name == "Anna Puig"
        assert altre.name == "Pere Soler"

    def test_put_no_s_admet(self, usuari):
        resposta = client_de(usuari).put(
            URL, {"nom": "Anna", "adreca": "C/ Nou", "num_carnet": "1234567890"}, format="json"
        )

        assert resposta.status_code == status.HTTP_405_METHOD_NOT_ALLOWED


class TestAutenticacio:
    def test_sense_token_retorna_401(self, usuari):
        resposta = APIClient().patch(URL, {"nom": "Anna Soler"}, format="json")

        assert resposta.status_code == status.HTTP_401_UNAUTHORIZED
        assert resposta.data == {"detail": "Credencials d'autenticació no disponibles."}
        usuari.refresh_from_db()
        assert usuari.name == "Anna Puig"

    def test_un_token_invalid_retorna_401(self, usuari):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION="Bearer no-es-un-token")

        resposta = client.patch(URL, {"nom": "Anna Soler"}, format="json")

        assert resposta.status_code == status.HTTP_401_UNAUTHORIZED
        assert resposta.data["code"] == "token_not_valid"

    def test_un_token_caducat_retorna_401(self, usuari):
        token = AccessToken.for_user(usuari)
        token.set_exp(lifetime=-timedelta(seconds=1))
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

        resposta = client.patch(URL, {"nom": "Anna Soler"}, format="json")

        assert resposta.status_code == status.HTTP_401_UNAUTHORIZED

    def test_un_compte_desactivat_no_pot_editar(self, usuari):
        client = client_de(usuari)
        usuari.is_active = False
        usuari.save(update_fields=["is_active"])

        resposta = client.patch(URL, {"nom": "Anna Soler"}, format="json")

        assert resposta.status_code == status.HTTP_401_UNAUTHORIZED
        assert resposta.data["code"] == "user_inactive"


@pytest.mark.django_db(transaction=True)
def test_dos_usuaris_que_demanen_el_mateix_carnet_alhora_no_donen_error_500():
    primer = crear_usuari()
    segon = crear_usuari(
        email="pere@example.com", name="Pere Vila", library_card_number="0987654321"
    )
    barrera = threading.Barrier(2)
    respostes = []

    def demana(compte):
        try:
            barrera.wait()
            respostes.append(
                client_de(compte).patch(URL, {"num_carnet": "5555555555"}, format="json")
            )
        finally:
            connection.close()

    fils = [threading.Thread(target=demana, args=(compte,)) for compte in (primer, segon)]
    for fil in fils:
        fil.start()
    for fil in fils:
        fil.join()

    codis = sorted(resposta.status_code for resposta in respostes)
    assert codis == [status.HTTP_200_OK, status.HTTP_400_BAD_REQUEST]
    error = next(r for r in respostes if r.status_code == status.HTTP_400_BAD_REQUEST)
    assert error.data == {"num_carnet": ["Aquest usuari ja està registrat"]}
    assert Usuari.objects.filter(library_card_number="5555555555").count() == 1
