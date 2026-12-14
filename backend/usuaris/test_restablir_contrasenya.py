from datetime import timedelta
from unittest.mock import patch

import pytest
from django.contrib.auth.tokens import default_token_generator
from django.test import override_settings
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from rest_framework.test import APIClient

from usuaris.models import Usuari


URL = "/api/auth/contrasenya/restablir/{uid}/{token}/"
CONTRASENYA_ANTIGA = "Llibres-de-tardor-24"
CONTRASENYA_NOVA = "Nova-contrasenya-segura-82!"
ENLLAC_INVALID = {
    "detail": "L'enllaç per canviar la contrasenya no és vàlid o ha caducat."
}


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def usuari_actiu(db):
    return Usuari.objects.create_user(
        email="anna@example.com",
        password=CONTRASENYA_ANTIGA,
        name="Anna Puig",
        address="Carrer Major 1",
        library_card_number="1234567890",
    )


def uid_usuari(usuari):
    return urlsafe_base64_encode(force_bytes(usuari.pk))


def url_restabliment(usuari, token=None):
    token = token or default_token_generator.make_token(usuari)
    return URL.format(uid=uid_usuari(usuari), token=token)


def restableix(client, url, contrasenya=CONTRASENYA_NOVA):
    return client.post(url, {"contrasenya": contrasenya}, format="json")


@pytest.mark.django_db
def test_restablir_contrasenya_i_iniciar_sessio_amb_la_nova(client, usuari_actiu):
    resposta = restableix(client, url_restabliment(usuari_actiu))

    assert resposta.status_code == 200
    assert resposta.data == {
        "detail": "La contrasenya s'ha canviat correctament."
    }

    usuari_actiu.refresh_from_db()
    assert usuari_actiu.check_password(CONTRASENYA_NOVA)

    resposta_login = client.post(
        "/api/auth/login/",
        {
            "correu": usuari_actiu.email,
            "contrasenya": CONTRASENYA_NOVA,
        },
        format="json",
    )
    assert resposta_login.status_code == 200
    assert "access" in resposta_login.data


@pytest.mark.django_db
def test_el_token_no_es_pot_reutilitzar(client, usuari_actiu):
    url = url_restabliment(usuari_actiu)
    assert restableix(client, url).status_code == 200

    resposta = restableix(client, url, "Una-altra-contrasenya-segura-83!")

    assert resposta.status_code == 400
    assert resposta.data == ENLLAC_INVALID


@pytest.mark.django_db
def test_rebutja_un_token_invalid(client, usuari_actiu):
    url = URL.format(uid=uid_usuari(usuari_actiu), token="token-invalid")

    resposta = restableix(client, url)

    assert resposta.status_code == 400
    assert resposta.data == ENLLAC_INVALID


@pytest.mark.django_db
def test_rebutja_un_uid_invalid_o_manipulat(client, usuari_actiu):
    url_uid_invalid = URL.format(uid="no-es-un-uid-valid", token="token-invalid")
    resposta_uid_invalid = restableix(client, url_uid_invalid)
    assert resposta_uid_invalid.status_code == 400
    assert resposta_uid_invalid.data == ENLLAC_INVALID

    altre_usuari = Usuari.objects.create_user(
        email="altra@example.com",
        password=CONTRASENYA_ANTIGA,
        name="Una altra persona",
        address="Carrer Major 2",
        library_card_number="0987654321",
    )
    url_uid_manipulat = URL.format(
        uid=uid_usuari(altre_usuari),
        token=default_token_generator.make_token(usuari_actiu),
    )

    resposta_uid_manipulat = restableix(client, url_uid_manipulat)
    assert resposta_uid_manipulat.status_code == 400
    assert resposta_uid_manipulat.data == ENLLAC_INVALID


@pytest.mark.django_db
@override_settings(PASSWORD_RESET_TIMEOUT=0)
def test_rebutja_un_token_caducat(client, usuari_actiu):
    url = url_restabliment(usuari_actiu)

    with patch.object(
        default_token_generator,
        "_now",
        return_value=default_token_generator._now() + timedelta(seconds=1),
    ):
        resposta = restableix(client, url)

    assert resposta.status_code == 400
    assert resposta.data == ENLLAC_INVALID


@pytest.mark.parametrize("contrasenya", ["curta1", "password123"])
@pytest.mark.django_db
def test_contrasenya_feble_no_canvia_la_contrasenya_actual(
    client, usuari_actiu, contrasenya
):
    resposta = restableix(
        client,
        url_restabliment(usuari_actiu),
        contrasenya,
    )

    assert resposta.status_code == 400
    assert "contrasenya" in resposta.data

    usuari_actiu.refresh_from_db()
    assert usuari_actiu.check_password(CONTRASENYA_ANTIGA)


@pytest.mark.django_db
def test_uid_que_no_correspon_a_cap_usuari_es_rebutjat(client, usuari_actiu):
    uid_inexistent = urlsafe_base64_encode(force_bytes(999999))
    url = URL.format(
        uid=uid_inexistent,
        token=default_token_generator.make_token(usuari_actiu),
    )

    resposta = restableix(client, url)

    assert resposta.status_code == 400
    assert resposta.data == ENLLAC_INVALID
    usuari_actiu.refresh_from_db()
    assert usuari_actiu.check_password(CONTRASENYA_ANTIGA)


@pytest.mark.django_db
def test_contrasenya_similar_al_correu_no_canvia_la_contrasenya_i_no_consumeix_el_token(
    client, usuari_actiu
):
    url = url_restabliment(usuari_actiu)

    resposta_invalida = restableix(
        client,
        url,
        "anna@example.com-2026!",
    )

    assert resposta_invalida.status_code == 400
    assert "contrasenya" in resposta_invalida.data
    usuari_actiu.refresh_from_db()
    assert usuari_actiu.check_password(CONTRASENYA_ANTIGA)

    resposta_valida = restableix(client, url, CONTRASENYA_NOVA)

    assert resposta_valida.status_code == 200
    usuari_actiu.refresh_from_db()
    assert usuari_actiu.check_password(CONTRASENYA_NOVA)
