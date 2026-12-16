"""Tests del canvi de contrasenya amb la sessió iniciada, `POST /api/auth/contrasenya/` (US31-T2).

Casos de `docs/casos-prova-us31.md` (CP-US31-06, CP-US31-07, CP-US31-12 i
CP-US31-13): els tres rols poden canviar la contrasenya indicant l'actual, la nova
segueix les regles del registre i, després, només serveix la nova per iniciar
sessió.
"""

from datetime import timedelta

import pytest
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken

from usuaris.models import PerfilRepartidor, Usuari

URL = "/api/auth/contrasenya/"
URL_LOGIN = "/api/auth/login/"
URL_ME = "/api/auth/me/"
ACTUAL = "una-contrasenya-segura"
NOVA = "una-altra-clau-ben-llarga"
CREDENCIALS_INCORRECTES = "El correu o la contrasenya no són correctes."
ACTUAL_INCORRECTA = "La contrasenya actual no és correcta."
OBLIGATORI = "Aquest camp és obligatori."


def crea_usuari(email="anna@example.com", role=Usuari.Role.USUARI, num_carnet="1234567890"):
    return Usuari.objects.create_user(
        email=email,
        password=ACTUAL,
        name="Anna Puig",
        address="C/ Major 1, 08001 Barcelona",
        library_card_number=num_carnet,
        role=role,
    )


def crea_repartidor_validat():
    usuari = crea_usuari(
        "repartidor@example.com", role=Usuari.Role.REPARTIDOR, num_carnet="repartidor-1"
    )
    PerfilRepartidor.objects.create(
        usuari=usuari,
        cognoms="Puig Soler",
        dni="12345678Z",
        telefon="612345678",
        vehicle=PerfilRepartidor.Vehicle.MOTO,
        matricula="1234BCD",
        num_seguretat_social="281234567890",
        estat=PerfilRepartidor.Estat.VALIDAT,
    )
    return usuari


def crea_biblioteca():
    return crea_usuari("biblioteca@example.com", role=Usuari.Role.BIBLIOTECA, num_carnet="biblioteca-1")


def client_de(usuari):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {AccessToken.for_user(usuari)}")
    return client


def canvia(usuari, actual=ACTUAL, nova=NOVA):
    return client_de(usuari).post(
        URL, {"contrasenya_actual": actual, "contrasenya_nova": nova}, format="json"
    )


def inicia_sessio(correu, contrasenya):
    return APIClient().post(URL_LOGIN, {"correu": correu, "contrasenya": contrasenya}, format="json")


@pytest.fixture
def usuari(db):
    return crea_usuari()


class TestCanviCorrecte:
    def test_canvia_la_contrasenya(self, usuari):
        resposta = canvia(usuari)

        assert resposta.status_code == status.HTTP_200_OK
        assert resposta.data == {"detail": "Has canviat la contrasenya."}
        usuari.refresh_from_db()
        assert usuari.check_password(NOVA)
        assert not usuari.check_password(ACTUAL)

    def test_inicia_sessio_amb_la_nova_i_no_amb_l_antiga(self, usuari):
        canvia(usuari)

        amb_la_nova = inicia_sessio("anna@example.com", NOVA)
        amb_l_antiga = inicia_sessio("anna@example.com", ACTUAL)

        assert amb_la_nova.status_code == status.HTTP_200_OK
        assert amb_l_antiga.status_code == status.HTTP_401_UNAUTHORIZED
        assert amb_l_antiga.data["detail"] == CREDENCIALS_INCORRECTES

    @pytest.mark.parametrize(
        "crea_compte", [crea_usuari, crea_repartidor_validat, crea_biblioteca],
        ids=["usuari", "repartidor", "biblioteca"],
    )
    def test_els_tres_rols_poden_canviar_la_contrasenya(self, db, crea_compte):
        compte = crea_compte()

        resposta = canvia(compte)

        assert resposta.status_code == status.HTTP_200_OK
        assert inicia_sessio(compte.email, NOVA).status_code == status.HTTP_200_OK

    def test_la_sessio_oberta_continua_funcionant(self, usuari):
        client = client_de(usuari)
        client.post(URL, {"contrasenya_actual": ACTUAL, "contrasenya_nova": NOVA}, format="json")

        resposta = client.get(URL_ME)

        assert resposta.status_code == status.HTTP_200_OK

    def test_la_resposta_no_conte_cap_contrasenya(self, usuari):
        resposta = canvia(usuari)

        text = resposta.content.decode()
        assert ACTUAL not in text
        assert NOVA not in text

    def test_no_canvia_cap_altra_dada(self, usuari):
        canvia(usuari)

        usuari.refresh_from_db()
        assert usuari.email == "anna@example.com"
        assert usuari.name == "Anna Puig"
        assert usuari.is_active is True

    def test_nomes_canvia_la_contrasenya_de_qui_fa_la_peticio(self, usuari):
        altre = crea_usuari("pere@example.com", num_carnet="0987654321")

        canvia(usuari)

        altre.refresh_from_db()
        assert altre.check_password(ACTUAL)


class TestContrasenyaActual:
    def test_una_contrasenya_actual_incorrecta_es_rebutja(self, usuari):
        resposta = canvia(usuari, actual="no-es-la-meva")

        assert resposta.status_code == status.HTTP_400_BAD_REQUEST
        assert resposta.data == {"contrasenya_actual": [ACTUAL_INCORRECTA]}
        usuari.refresh_from_db()
        assert usuari.check_password(ACTUAL)

    def test_la_contrasenya_actual_no_es_retalla(self, usuari):
        resposta = canvia(usuari, actual=f" {ACTUAL} ")

        assert resposta.status_code == status.HTTP_400_BAD_REQUEST
        assert resposta.data == {"contrasenya_actual": [ACTUAL_INCORRECTA]}

    @pytest.mark.parametrize(
        ("cos", "camp"),
        [
            ({"contrasenya_nova": NOVA}, "contrasenya_actual"),
            ({"contrasenya_actual": ACTUAL}, "contrasenya_nova"),
            ({"contrasenya_actual": "", "contrasenya_nova": NOVA}, "contrasenya_actual"),
            ({"contrasenya_actual": ACTUAL, "contrasenya_nova": ""}, "contrasenya_nova"),
        ],
    )
    def test_els_camps_son_obligatoris(self, usuari, cos, camp):
        resposta = client_de(usuari).post(URL, cos, format="json")

        assert resposta.status_code == status.HTTP_400_BAD_REQUEST
        assert resposta.data == {camp: [OBLIGATORI]}
        usuari.refresh_from_db()
        assert usuari.check_password(ACTUAL)

    def test_amb_l_actual_incorrecta_no_es_valida_la_nova(self, usuari):
        resposta = canvia(usuari, actual="no-es-la-meva", nova="123")

        assert set(resposta.data) == {"contrasenya_actual"}


class TestReglesDeLaNova:
    @pytest.mark.parametrize(
        ("nova", "missatge"),
        [
            ("curta1", "Aquesta contrasenya és massa curta. Ha de tenir com a mínim 8 caràcters."),
            ("password", None),
            ("1234567890123", None),
            ("anna@example.com", None),
        ],
        ids=["curta", "comuna", "numerica", "com-el-correu"],
    )
    def test_una_nova_que_no_compleix_les_regles_es_rebutja(self, usuari, nova, missatge):
        resposta = canvia(usuari, nova=nova)

        assert resposta.status_code == status.HTTP_400_BAD_REQUEST
        assert set(resposta.data) == {"contrasenya_nova"}
        assert resposta.data["contrasenya_nova"]
        if missatge:
            assert missatge in resposta.data["contrasenya_nova"]
        usuari.refresh_from_db()
        assert usuari.check_password(ACTUAL)

    def test_els_missatges_son_els_mateixos_que_al_registre(self, usuari):
        canvi = canvia(usuari, nova="password")
        registre = APIClient().post(
            "/api/auth/register/",
            {
                "nom": "Pere Vila",
                "correu": "pere@example.com",
                "adreca": "C/ Major 2",
                "num_carnet": "0987654321",
                "contrasenya": "password",
            },
            format="json",
        )

        assert canvi.data["contrasenya_nova"] == registre.data["contrasenya"]


class TestAutenticacio:
    def test_sense_token_retorna_401(self, usuari):
        resposta = APIClient().post(
            URL, {"contrasenya_actual": ACTUAL, "contrasenya_nova": NOVA}, format="json"
        )

        assert resposta.status_code == status.HTTP_401_UNAUTHORIZED
        assert resposta.data == {"detail": "Credencials d'autenticació no disponibles."}
        usuari.refresh_from_db()
        assert usuari.check_password(ACTUAL)

    def test_un_token_invalid_retorna_401(self, usuari):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION="Bearer no-es-un-token")

        resposta = client.post(
            URL, {"contrasenya_actual": ACTUAL, "contrasenya_nova": NOVA}, format="json"
        )

        assert resposta.status_code == status.HTTP_401_UNAUTHORIZED
        assert resposta.data["code"] == "token_not_valid"

    def test_un_token_caducat_retorna_401(self, usuari):
        token = AccessToken.for_user(usuari)
        token.set_exp(lifetime=-timedelta(seconds=1))
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

        resposta = client.post(
            URL, {"contrasenya_actual": ACTUAL, "contrasenya_nova": NOVA}, format="json"
        )

        assert resposta.status_code == status.HTTP_401_UNAUTHORIZED

    def test_un_compte_desactivat_no_pot_canviar_la_contrasenya(self, usuari):
        client = client_de(usuari)
        usuari.is_active = False
        usuari.save(update_fields=["is_active"])

        resposta = client.post(
            URL, {"contrasenya_actual": ACTUAL, "contrasenya_nova": NOVA}, format="json"
        )

        assert resposta.status_code == status.HTTP_401_UNAUTHORIZED
        assert resposta.data["code"] == "user_inactive"

    @pytest.mark.parametrize("metode", ["get", "put", "patch", "delete"])
    def test_nomes_s_admet_post(self, usuari, metode):
        resposta = getattr(client_de(usuari), metode)(URL)

        assert resposta.status_code == status.HTTP_405_METHOD_NOT_ALLOWED
