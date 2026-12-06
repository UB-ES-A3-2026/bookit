"""Coordenades de la biblioteca calculades a partir de l'adreça (US28-T1)."""

from decimal import Decimal
from unittest.mock import patch

import pytest

from usuaris.models import Biblioteca, Usuari

pytestmark = pytest.mark.django_db

PLACA_CATALUNYA = (Decimal("41.387000"), Decimal("2.170000"))


def crea_biblioteca(carrer="", numero_porta=""):
    usuari = Usuari.objects.create_user(
        "biblioteca@example.com",
        "ContrasenyaSegura123!",
        {
            "name": "Biblioteca Central",
            "address": "",
            "library_card_number": "biblioteca-central",
            "role": Usuari.Role.BIBLIOTECA,
        },
    )
    return Biblioteca.objects.create(
        usuari=usuari, nom="Biblioteca Central", carrer=carrer, numero_porta=numero_porta
    )


def missatges(resposta):
    return [str(missatge) for missatge in resposta.context["messages"]]


def geocodificador(resultat):
    return patch("usuaris.models.geocodifica_text", return_value=resultat)


def test_desa_les_coordenades_de_l_adreca():
    biblioteca = crea_biblioteca("Plaça de Catalunya", "1")

    with geocodificador(PLACA_CATALUNYA) as geocodifica:
        assert biblioteca.calcula_coordenades() is True

    geocodifica.assert_called_once_with("Plaça de Catalunya 1, Catalunya, Espanya")
    biblioteca.refresh_from_db()
    assert (biblioteca.latitud, biblioteca.longitud) == PLACA_CATALUNYA


def test_si_no_troba_l_adreca_esborra_les_coordenades_antigues():
    biblioteca = crea_biblioteca("Carrer que no existeix", "9")
    biblioteca.latitud, biblioteca.longitud = PLACA_CATALUNYA
    biblioteca.save()

    with geocodificador(None):
        assert biblioteca.calcula_coordenades() is False

    biblioteca.refresh_from_db()
    assert biblioteca.latitud is None
    assert biblioteca.longitud is None


def test_sense_carrer_no_busca_res():
    biblioteca = crea_biblioteca()

    assert biblioteca.text_adreca() == ""


class TestAdmin:
    @pytest.fixture
    def admin_client(self, client):
        admin = Usuari.objects.create_superuser(
            "admin@example.com",
            "Llibres-de-tardor-24",
            {"name": "Admin", "address": "C/ Major 1", "library_card_number": "admin-bookit"},
        )
        client.force_login(admin)
        return client

    def desa(self, client, biblioteca, **canvis):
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

    def test_canviar_l_adreca_calcula_les_coordenades(self, admin_client):
        biblioteca = crea_biblioteca()

        with geocodificador(PLACA_CATALUNYA):
            resposta = self.desa(admin_client, biblioteca, carrer="Plaça de Catalunya", numero_porta="1")

        assert resposta.status_code == 200
        biblioteca.refresh_from_db()
        assert (biblioteca.latitud, biblioteca.longitud) == PLACA_CATALUNYA
        assert "S'han calculat les coordenades a partir de l'adreça nova." in missatges(resposta)

    def test_si_no_es_poden_calcular_avisa(self, admin_client):
        biblioteca = crea_biblioteca()

        with geocodificador(None):
            resposta = self.desa(admin_client, biblioteca, carrer="Carrer que no existeix")

        biblioteca.refresh_from_db()
        assert biblioteca.latitud is None
        assert any("No s'han pogut calcular les coordenades" in m for m in missatges(resposta))

    def test_respecta_les_coordenades_escrites_a_ma(self, admin_client):
        biblioteca = crea_biblioteca()

        with geocodificador(PLACA_CATALUNYA) as geocodifica:
            self.desa(
                admin_client,
                biblioteca,
                carrer="Plaça de Catalunya",
                latitud="41.400000",
                longitud="2.180000",
            )

        geocodifica.assert_not_called()
        biblioteca.refresh_from_db()
        assert (biblioteca.latitud, biblioteca.longitud) == (Decimal("41.400000"), Decimal("2.180000"))

    def test_si_l_adreca_no_canvia_no_torna_a_calcular_res(self, admin_client):
        biblioteca = crea_biblioteca("Plaça de Catalunya", "1")

        with geocodificador(PLACA_CATALUNYA) as geocodifica:
            self.desa(admin_client, biblioteca, nom="Biblioteca Nova")

        geocodifica.assert_not_called()
