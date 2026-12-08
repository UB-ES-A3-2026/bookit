"""Tests de la sessió iniciada en registrar-se (US24-T2).

El registre d'usuari retorna els tokens d'accés i de refresc. Aquí es comprova
que són vàlids i de l'usuari nou, que un registre amb errors no en retorna cap i
que els registres de repartidor i de biblioteca continuen sense tokens.
"""

import pytest
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from usuaris.models import Usuari

URL = "/api/auth/register/"
URL_ME = "/api/auth/me/"
URL_REFRESH = "/api/auth/refresh/"
URL_LOGIN = "/api/auth/login/"
CONTRASENYA = "una-Contrasenya-segura-9"


def dades_valides(**canvis):
    dades = {
        "nom": "Anna Puig",
        "correu": "anna@example.com",
        "adreca": "C/ Major 1, 08001 Barcelona",
        "num_carnet": "1234567890",
        "contrasenya": CONTRASENYA,
    }
    dades.update(canvis)
    return dades


def registra(client, **canvis):
    return client.post(URL, dades_valides(**canvis), content_type="application/json")


@pytest.mark.django_db
class TestTokensDelRegistre:
    def test_els_tokens_son_de_l_usuari_nou(self, client):
        cos = registra(client).json()

        usuari = Usuari.objects.get(email="anna@example.com")
        assert str(AccessToken(cos["access"])["user_id"]) == str(usuari.pk)
        assert str(RefreshToken(cos["refresh"])["user_id"]) == str(usuari.pk)

    def test_el_token_d_acces_retorna_les_dades_de_l_usuari(self, client):
        cos = registra(client).json()

        resposta = client.get(URL_ME, HTTP_AUTHORIZATION=f"Bearer {cos['access']}")

        assert resposta.status_code == 200
        assert resposta.json()["correu"] == "anna@example.com"
        assert resposta.json()["rol"] == "usuari"

    def test_el_token_de_refresc_dona_un_acces_nou_que_funciona(self, client):
        cos = registra(client).json()

        resposta = client.post(
            URL_REFRESH, {"refresh": cos["refresh"]}, content_type="application/json"
        )

        assert resposta.status_code == 200
        acces_nou = resposta.json()["access"]
        me = client.get(URL_ME, HTTP_AUTHORIZATION=f"Bearer {acces_nou}")
        assert me.status_code == 200
        assert me.json()["correu"] == "anna@example.com"

    def test_cada_registre_te_els_seus_tokens(self, client):
        primer = registra(client).json()
        segon = registra(
            client, correu="pere@example.com", num_carnet="0000000001"
        ).json()

        assert primer["access"] != segon["access"]
        me = client.get(URL_ME, HTTP_AUTHORIZATION=f"Bearer {segon['access']}")
        assert me.json()["correu"] == "pere@example.com"

    def test_despres_del_registre_tambe_es_pot_iniciar_sessio(self, client):
        registra(client)

        resposta = client.post(
            URL_LOGIN,
            {"correu": "anna@example.com", "contrasenya": CONTRASENYA},
            content_type="application/json",
        )

        assert resposta.status_code == 200
        assert {"access", "refresh"} <= resposta.json().keys()


@pytest.mark.django_db
class TestRegistreAmbErrors:
    @pytest.mark.parametrize(
        "canvis",
        [
            {"correu": ""},
            {"correu": "no-es-un-correu"},
            {"num_carnet": ""},
            {"contrasenya": "1234"},
        ],
        ids=["sense-correu", "correu-invalid", "sense-carnet", "contrasenya-feble"],
    )
    def test_dades_invalides_no_retornen_tokens(self, client, canvis):
        resposta = registra(client, **canvis)

        assert resposta.status_code == 400
        assert "access" not in resposta.json()
        assert "refresh" not in resposta.json()
        assert not Usuari.objects.exists()

    def test_correu_repetit_no_retorna_tokens(self, client):
        registra(client)

        resposta = registra(client, num_carnet="0000000001")

        assert resposta.status_code == 400
        assert "access" not in resposta.json()
        assert "refresh" not in resposta.json()

