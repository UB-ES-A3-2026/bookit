import pytest
from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode
from rest_framework.test import APIClient

from usuaris.models import Usuari


URL = "/api/auth/contrasenya/oblidada/"
RESPOSTA = {
    "detail": (
        "Si el compte existeix i està actiu, rebràs un correu "
        "amb les instruccions per canviar la contrasenya."
    )
}


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def usuari_actiu(db):
    return Usuari.objects.create_user(
        email="anna@example.com",
        password="Contrasenya-segura-123",
        name="Anna Puig",
        address="Carrer Major 1",
        library_card_number="1234567890",
    )


@pytest.fixture(autouse=True)
def correu_de_prova(settings):
    settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
    settings.FRONTEND_URL = "https://bookit.example"
    mail.outbox = []
    yield
    mail.outbox.clear()


def demana_canvi(client, dades):
    return client.post(URL, dades, format="json")


@pytest.mark.django_db
def test_compte_actiu_rep_un_correu_amb_uid_i_token_valids(client, usuari_actiu):
    resposta = demana_canvi(client, {"correu": usuari_actiu.email})

    assert resposta.status_code == 200
    assert resposta.data == RESPOSTA
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == [usuari_actiu.email]

    enllac = next(
        linia
        for linia in mail.outbox[0].body.splitlines()
        if linia.startswith("https://bookit.example/")
    )
    assert "/canviar-contrasenya/" in enllac
    uid, token = enllac.rstrip("/").split("/")[-2:]

    assert force_str(urlsafe_base64_decode(uid)) == str(usuari_actiu.pk)
    assert default_token_generator.check_token(usuari_actiu, token)


@pytest.mark.django_db
def test_correu_inexistent_retorna_la_mateixa_resposta_i_no_envia_correu(
    client, usuari_actiu
):
    resposta_existent = demana_canvi(client, {"correu": usuari_actiu.email})
    mail.outbox.clear()

    resposta_inexistent = demana_canvi(
        client,
        {"correu": "inexistent@example.com"},
    )

    assert resposta_existent.status_code == resposta_inexistent.status_code == 200
    assert resposta_existent.data == resposta_inexistent.data == RESPOSTA
    assert mail.outbox == []


@pytest.mark.django_db
def test_compte_inactiu_no_rep_correu(client):
    Usuari.objects.create_user(
        email="inactiu@example.com",
        password=None,
        name="Compte inactiu",
        address="",
        library_card_number="0987654321",
        is_active=False,
    )

    resposta = demana_canvi(client, {"correu": "inactiu@example.com"})

    assert resposta.status_code == 200
    assert resposta.data == RESPOSTA
    assert mail.outbox == []


@pytest.mark.django_db
def test_espais_i_majuscules_al_correu_troben_el_compte(client, usuari_actiu):
    resposta = demana_canvi(client, {"correu": "  ANNA@EXAMPLE.COM  "})

    assert resposta.status_code == 200
    assert resposta.data == RESPOSTA
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == [usuari_actiu.email]


@pytest.mark.parametrize(
    "dades",
    [
        {},
        {"correu": ""},
        {"correu": "   "},
        {"correu": "no-es-un-correu"},
    ],
)
@pytest.mark.django_db
def test_correu_absent_buit_o_invalid_retorna_400(client, dades):
    resposta = demana_canvi(client, dades)

    assert resposta.status_code == 400
    assert "correu" in resposta.data
    assert mail.outbox == []


@pytest.mark.django_db
def test_endpoint_public_ignora_un_token_invalid(client):
    client.credentials(HTTP_AUTHORIZATION="Bearer token-invalid")

    resposta = demana_canvi(client, {"correu": "inexistent@example.com"})

    assert resposta.status_code == 200
    assert resposta.data == RESPOSTA

@pytest.mark.django_db
def test_compte_inactiu_te_la_mateixa_resposta_que_un_compte_actiu(
    client, usuari_actiu
):
    resposta_actiu = demana_canvi(client, {"correu": usuari_actiu.email})
    mail.outbox.clear()

    Usuari.objects.create_user(
        email="inactiu@example.com",
        password=None,
        name="Compte inactiu",
        address="",
        library_card_number="inactiu-123",
        is_active=False,
    )

    resposta_inactiu = demana_canvi(
        client,
        {"correu": "inactiu@example.com"},
    )

    assert resposta_inactiu.status_code == resposta_actiu.status_code == 200
    assert resposta_inactiu.data == resposta_actiu.data == RESPOSTA
    assert mail.outbox == []


@pytest.mark.django_db
def test_flux_complet_des_de_la_demanada_fins_al_canvi_de_contrasenya(
    client, usuari_actiu
):
    resposta_demanada = demana_canvi(client, {"correu": usuari_actiu.email})

    assert resposta_demanada.status_code == 200
    assert resposta_demanada.data == RESPOSTA
    assert len(mail.outbox) == 1

    enllac = next(
        linia
        for linia in mail.outbox[0].body.splitlines()
        if linia.startswith("https://bookit.example/")
    )
    uid, token = enllac.rstrip("/").split("/")[-2:]

    assert uid not in str(resposta_demanada.data)
    assert token not in str(resposta_demanada.data)

    contrasenya_nova = "Canvi-Llibres-Segur-2026!"
    resposta_canvi = client.post(
        f"/api/auth/contrasenya/restablir/{uid}/{token}/",
        {"contrasenya": contrasenya_nova},
        format="json",
    )

    assert resposta_canvi.status_code == 200
    usuari_actiu.refresh_from_db()
    assert usuari_actiu.check_password(contrasenya_nova)
    assert not usuari_actiu.check_password("Contrasenya-segura-123")

    resposta_login = client.post(
        "/api/auth/login/",
        {
            "correu": usuari_actiu.email,
            "contrasenya": contrasenya_nova,
        },
        format="json",
    )
    assert resposta_login.status_code == 200
    assert "access" in resposta_login.data
