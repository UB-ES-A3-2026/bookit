"""Tests de la ubicació de la biblioteca des del compte, `/api/auth/me/biblioteca/`.

Una biblioteca consulta i canvia el carrer i el número de la seva adreça; les
coordenades es tornen a calcular quan l'adreça canvia. Els altres rols no hi
tenen accés.
"""

from decimal import Decimal
from unittest.mock import patch

import pytest
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken

from usuaris.models import Biblioteca, Usuari

pytestmark = pytest.mark.django_db

URL = "/api/auth/me/biblioteca/"
SENSE_PERMISOS = "No té permisos per realitzar aquesta acció."
PLACA_CATALUNYA = (Decimal("41.387000"), Decimal("2.170000"))
SANTS = (Decimal("41.379000"), Decimal("2.140000"))


def crea_usuari(email, role, carnet):
    return Usuari.objects.create_user(
        email,
        "ContrasenyaSegura123!",
        {
            "name": "Compte de prova",
            "address": "",
            "library_card_number": carnet,
            "role": role,
        },
    )


@pytest.fixture
def biblioteca():
    usuari = crea_usuari("biblioteca@example.com", Usuari.Role.BIBLIOTECA, "biblio-1")
    biblioteca = Biblioteca.objects.create(
        usuari=usuari,
        nom="Biblioteca Central",
        carrer="Plaça de Catalunya",
        numero_porta="1",
        latitud=PLACA_CATALUNYA[0],
        longitud=PLACA_CATALUNYA[1],
    )
    # En crear-la queda pendent de verificar; aquí ja està activa.
    usuari.is_active = True
    usuari.save(update_fields=["is_active"])
    return biblioteca


def client_de(usuari):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {AccessToken.for_user(usuari)}")
    return client


def geocodificador(resultat):
    return patch("usuaris.models.geocodifica_text", return_value=resultat)


def test_consulta_la_ubicacio(biblioteca):
    resposta = client_de(biblioteca.usuari).get(URL)

    assert resposta.status_code == status.HTTP_200_OK
    assert resposta.data == {
        "nom": "Biblioteca Central",
        "carrer": "Plaça de Catalunya",
        "numero_porta": "1",
        "latitud": "41.387000",
        "longitud": "2.170000",
    }


def test_canvia_l_adreca_i_recalcula_les_coordenades(biblioteca):
    with geocodificador(SANTS) as geocodifica:
        resposta = client_de(biblioteca.usuari).patch(
            URL, {"carrer": "Carrer de Sants", "numero_porta": "79"}, format="json"
        )

    assert resposta.status_code == status.HTTP_200_OK
    assert resposta.data["carrer"] == "Carrer de Sants"
    assert resposta.data["numero_porta"] == "79"
    assert resposta.data["latitud"] == "41.379000"
    assert resposta.data["longitud"] == "2.140000"
    geocodifica.assert_called_once_with("Carrer de Sants 79, Catalunya, Espanya")
    biblioteca.refresh_from_db()
    assert (biblioteca.carrer, biblioteca.numero_porta) == ("Carrer de Sants", "79")
    assert (biblioteca.latitud, biblioteca.longitud) == SANTS


def test_si_no_troba_l_adreca_la_desa_sense_coordenades(biblioteca):
    with geocodificador(None):
        resposta = client_de(biblioteca.usuari).patch(
            URL, {"carrer": "Carrer que no existeix"}, format="json"
        )

    assert resposta.status_code == status.HTTP_200_OK
    assert resposta.data["latitud"] is None
    assert resposta.data["longitud"] is None
    biblioteca.refresh_from_db()
    assert biblioteca.carrer == "Carrer que no existeix"
    assert biblioteca.latitud is None


def test_sense_canvis_no_torna_a_geocodificar(biblioteca):
    with geocodificador(SANTS) as geocodifica:
        resposta = client_de(biblioteca.usuari).patch(
            URL, {"carrer": "Plaça de Catalunya", "numero_porta": "1"}, format="json"
        )

    assert resposta.status_code == status.HTTP_200_OK
    geocodifica.assert_not_called()
    biblioteca.refresh_from_db()
    assert (biblioteca.latitud, biblioteca.longitud) == PLACA_CATALUNYA


def test_el_nom_i_les_coordenades_s_ignoren(biblioteca):
    with geocodificador(SANTS) as geocodifica:
        resposta = client_de(biblioteca.usuari).patch(
            URL, {"nom": "Una altra", "latitud": "1.000000"}, format="json"
        )

    assert resposta.status_code == status.HTTP_200_OK
    geocodifica.assert_not_called()
    biblioteca.refresh_from_db()
    assert biblioteca.nom == "Biblioteca Central"
    assert biblioteca.latitud == PLACA_CATALUNYA[0]


def test_el_carrer_no_pot_ser_buit(biblioteca):
    with geocodificador(SANTS) as geocodifica:
        resposta = client_de(biblioteca.usuari).patch(URL, {"carrer": "   "}, format="json")

    assert resposta.status_code == status.HTTP_400_BAD_REQUEST
    assert resposta.data == {"carrer": ["Aquest camp és obligatori."]}
    geocodifica.assert_not_called()
    biblioteca.refresh_from_db()
    assert biblioteca.carrer == "Plaça de Catalunya"


def test_el_numero_massa_llarg_es_rebutja(biblioteca):
    resposta = client_de(biblioteca.usuari).patch(
        URL, {"numero_porta": "1" * 21}, format="json"
    )

    assert resposta.status_code == status.HTTP_400_BAD_REQUEST
    assert "numero_porta" in resposta.data


def test_put_no_s_admet(biblioteca):
    resposta = client_de(biblioteca.usuari).put(
        URL, {"carrer": "Carrer de Sants", "numero_porta": "79"}, format="json"
    )

    assert resposta.status_code == status.HTTP_405_METHOD_NOT_ALLOWED


@pytest.mark.parametrize("role", [Usuari.Role.USUARI, Usuari.Role.REPARTIDOR])
@pytest.mark.parametrize("metode", ["get", "patch"])
def test_altres_rols_reben_403(role, metode):
    usuari = crea_usuari("altre@example.com", role, "1234567890")

    resposta = getattr(client_de(usuari), metode)(URL, {"carrer": "X"}, format="json")

    assert resposta.status_code == status.HTTP_403_FORBIDDEN
    assert resposta.data == {"detail": SENSE_PERMISOS}


def test_sense_token_rep_401():
    resposta = APIClient().get(URL)

    assert resposta.status_code == status.HTTP_401_UNAUTHORIZED
