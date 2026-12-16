"""Tests de l'ordre geocodifica_biblioteques (US28-T2)."""

from decimal import Decimal
from io import StringIO
from unittest.mock import patch

import pytest
from django.core.management import call_command

from usuaris.models import Biblioteca, Usuari

pytestmark = pytest.mark.django_db

COORDENADES = (Decimal("41.387400"), Decimal("2.168600"))


def crea_biblioteca(nom, carrer="", numero_porta="", latitud=None, longitud=None):
    usuari = Usuari.objects.create_user(
        f"{nom.lower().replace(' ', '-')}@example.com",
        "ContrasenyaSegura123!",
        {"name": nom, "address": "", "library_card_number": f"BIB-{nom}"},
    )
    return Biblioteca.objects.create(
        usuari=usuari,
        nom=nom,
        carrer=carrer,
        numero_porta=numero_porta,
        latitud=latitud,
        longitud=longitud,
    )


def executa(*arguments):
    sortida = StringIO()
    call_command("geocodifica_biblioteques", "--pausa", "0", *arguments, stdout=sortida)
    return sortida.getvalue()


@patch("usuaris.models.geocodifica_text", return_value=COORDENADES)
def test_calcula_les_coordenades_de_les_biblioteques_que_no_en_tenen(geocodifica):
    biblioteca = crea_biblioteca("Sant Antoni", carrer="Carrer del Comte Borrell", numero_porta="44")

    sortida = executa()

    biblioteca.refresh_from_db()
    assert (biblioteca.latitud, biblioteca.longitud) == COORDENADES
    geocodifica.assert_called_once_with("Carrer del Comte Borrell 44, Catalunya, Espanya")
    assert "Biblioteques processades: 1. Amb coordenades: 1." in sortida


@patch("usuaris.models.geocodifica_text", return_value=COORDENADES)
def test_no_toca_les_que_ja_tenen_coordenades_ni_les_que_no_tenen_adreca(geocodifica):
    amb_coordenades = crea_biblioteca(
        "Jaume Fuster",
        carrer="Plaça de Lesseps",
        numero_porta="20",
        latitud=Decimal("41.405000"),
        longitud=Decimal("2.150000"),
    )
    crea_biblioteca("Sense adreça")

    sortida = executa()

    geocodifica.assert_not_called()
    amb_coordenades.refresh_from_db()
    assert amb_coordenades.latitud == Decimal("41.405000")
    assert "Biblioteques processades: 0." in sortida


@patch("usuaris.models.geocodifica_text", return_value=COORDENADES)
def test_recalcula_si_nomes_falta_una_de_les_dues_coordenades(geocodifica):
    biblioteca = crea_biblioteca(
        "Mitja", carrer="Carrer Gran", numero_porta="3", latitud=Decimal("41.000000")
    )

    executa()

    biblioteca.refresh_from_db()
    assert (biblioteca.latitud, biblioteca.longitud) == COORDENADES


@patch("usuaris.models.geocodifica_text", return_value=COORDENADES)
def test_amb_totes_recalcula_tambe_les_que_ja_en_tenen(geocodifica):
    biblioteca = crea_biblioteca(
        "Jaume Fuster",
        carrer="Plaça de Lesseps",
        numero_porta="20",
        latitud=Decimal("41.000000"),
        longitud=Decimal("2.000000"),
    )

    executa("--totes")

    biblioteca.refresh_from_db()
    assert (biblioteca.latitud, biblioteca.longitud) == COORDENADES


@patch("usuaris.models.geocodifica_text", return_value=None)
def test_avisa_de_les_adreces_que_no_es_troben(geocodifica):
    biblioteca = crea_biblioteca("Inexistent", carrer="Carrer que no existeix", numero_porta="999")

    sortida = executa()

    biblioteca.refresh_from_db()
    assert biblioteca.latitud is None
    assert biblioteca.longitud is None
    assert "Biblioteques processades: 1. Amb coordenades: 0." in sortida
    assert "No s'ha trobat l'adreça de Inexistent" in sortida


@patch("usuaris.models.geocodifica_text")
def test_si_una_falla_continua_amb_les_altres(geocodifica):
    geocodifica.side_effect = [None, COORDENADES]
    primera = crea_biblioteca("Primera", carrer="Carrer A", numero_porta="1")
    segona = crea_biblioteca("Segona", carrer="Carrer B", numero_porta="2")

    executa()

    primera.refresh_from_db()
    segona.refresh_from_db()
    assert primera.latitud is None
    assert (segona.latitud, segona.longitud) == COORDENADES


@patch("usuaris.management.commands.geocodifica_biblioteques.time.sleep")
@patch("usuaris.models.geocodifica_text", return_value=COORDENADES)
def test_espera_entre_peticions_pero_no_abans_de_la_primera(geocodifica, espera):
    crea_biblioteca("Primera", carrer="Carrer A", numero_porta="1")
    crea_biblioteca("Segona", carrer="Carrer B", numero_porta="2")

    call_command("geocodifica_biblioteques", "--pausa", "0.5", stdout=StringIO())

    espera.assert_called_once_with(0.5)
