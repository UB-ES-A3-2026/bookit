"""Tests de la recollida a casa de les devolucions (US9-T3).

En programar una recollida a casa, la devolució s'assigna a un repartidor segons
les seves franges i entra a la seva ruta amb dues parades: la recollida a casa de
l'usuari i el lliurament a la biblioteca.
"""

from datetime import date, time, timedelta
from decimal import Decimal
from io import StringIO

import pytest
from django.core.management import call_command
from django.test import override_settings
from rest_framework.test import APIClient

from cataleg.models import Llibre
from prestecs.assignacio import assigna_devolucions_pendents
from prestecs.models import Comanda, Devolucio, LiniaComanda, Notificacio, Parada, Prestec, Ruta
from usuaris.models import Biblioteca, FranjaDisponibilitat, PerfilRepartidor, Usuari

pytestmark = pytest.mark.django_db

Dia = FranjaDisponibilitat.Dia
# El 22 de novembre de 2026 és diumenge: les recollides comencen a buscar dilluns.
AVUI = date(2026, 11, 22)
DILLUNS = date(2026, 11, 23)
DIMARTS = date(2026, 11, 24)

URL_DEVOLUCIONS = "/api/prestecs/devolucions/"
URL_RUTA = "/api/prestecs/repartidor/ruta-avui/"


def url_parada(id_parada, accio):
    return f"/api/prestecs/repartidor/parades/{id_parada}/{accio}/"


class Rellotge:
    """Dia d'avui dels tests. Les devolucions es programen diumenge i el repartidor
    fa la ruta dilluns: `ruta` i `parada` hi avancen el rellotge."""

    def __init__(self):
        self.avui = AVUI

    def __call__(self):
        return self.avui


@pytest.fixture(autouse=True)
def rellotge(monkeypatch):
    rellotge = Rellotge()
    monkeypatch.setattr("django.utils.timezone.localdate", rellotge)
    return rellotge


@pytest.fixture
def ruta(rellotge):
    def consulta(repartidor):
        rellotge.avui = DILLUNS
        return client_de(repartidor).get(URL_RUTA)

    return consulta


@pytest.fixture
def parada(rellotge):
    def actua(repartidor, id_parada, accio, motiu=None):
        rellotge.avui = DILLUNS
        dades = {"motiu": motiu} if motiu is not None else {}
        return client_de(repartidor).post(url_parada(id_parada, accio), dades, format="json")

    return actua


def crea_usuari(correu, rol=Usuari.Role.USUARI, nom=None, adreca="C/ Major 1"):
    return Usuari.objects.create_user(
        correu,
        "Llibres-de-tardor-24",
        {
            "name": nom or correu.split("@")[0],
            "address": adreca,
            "library_card_number": correu,
            "role": rol,
        },
    )


def crea_repartidor(nom, dni, franges=((Dia.DILLUNS, time(9), time(13)),)):
    usuari = crea_usuari(f"{nom.lower()}@example.com", Usuari.Role.REPARTIDOR, nom=nom)
    perfil = PerfilRepartidor.objects.create(
        usuari=usuari,
        cognoms="Puig",
        dni=dni,
        telefon="612345678",
        vehicle=PerfilRepartidor.Vehicle.BICI,
        num_seguretat_social="281234567840",
        estat=PerfilRepartidor.Estat.VALIDAT,
    )
    for dia, inici, fi in franges:
        perfil.franges.create(dia=dia, hora_inici=inici, hora_fi=fi)
    return usuari


def client_de(usuari):
    client = APIClient()
    client.force_authenticate(usuari)
    return client


@pytest.fixture
def lector():
    return crea_usuari("lector@example.com", nom="Mercè", adreca="C/ de la Muntanya 12, Barcelona")


@pytest.fixture
def biblioteca():
    usuari = crea_usuari("biblioteca@example.com", Usuari.Role.BIBLIOTECA)
    Biblioteca.objects.create(
        usuari=usuari, nom="Biblioteca Montbau", latitud=Decimal("41.430000"), longitud=Decimal("2.145000")
    )
    Usuari.objects.filter(pk=usuari.pk).update(is_active=True)
    usuari.refresh_from_db()
    return usuari


@pytest.fixture
def jordi():
    return crea_repartidor("Jordi", "12345678Z")


def crea_prestec(usuari, biblioteca, titol="Solitud"):
    llibre = Llibre.objects.create(titol=titol, autor="Autora", isbn=f"978{Llibre.objects.count():010d}")
    comanda = Comanda.objects.create(usuari=usuari, biblioteca=biblioteca, estat=Comanda.Estat.LLIURADA)
    linia = LiniaComanda.objects.create(comanda=comanda, llibre=llibre)
    return Prestec.objects.create(
        linia=linia,
        usuari=usuari,
        llibre=llibre,
        biblioteca=biblioteca,
        data_inici=AVUI - timedelta(days=10),
        data_limit=AVUI + timedelta(days=20),
    )


def programa(usuari, prestecs, tipus="domicili"):
    resposta = client_de(usuari).post(
        URL_DEVOLUCIONS, {"prestecs": [p.pk for p in prestecs], "tipus": tipus}, format="json"
    )
    assert resposta.status_code == 201, resposta.json()
    return Devolucio.objects.get(pk=resposta.json()["id"])


def parades(devolucio):
    return {parada.tipus: parada for parada in Parada.objects.filter(devolucio=devolucio)}


class TestAssignacio:
    @override_settings(DURADA_LLIURAMENT_MINUTS=30)
    def test_s_assigna_al_primer_forat_i_entra_a_la_ruta(self, lector, biblioteca, jordi):
        devolucio = programa(lector, [crea_prestec(lector, biblioteca)])

        devolucio.refresh_from_db()
        assert devolucio.repartidor == jordi
        assert devolucio.data_recollida == DILLUNS
        assert (devolucio.hora_inici_recollida, devolucio.hora_fi_recollida) == (time(9), time(9, 30))
        ruta = Ruta.objects.get(repartidor=jordi, data=DILLUNS)
        assert set(parades(devolucio)) == {"recollida", "lliurament"}
        assert all(parada.ruta == ruta for parada in parades(devolucio).values())

    def test_a_la_biblioteca_no_s_assigna_a_ningu(self, lector, biblioteca, jordi):
        devolucio = programa(lector, [crea_prestec(lector, biblioteca)], tipus="biblioteca")

        devolucio.refresh_from_db()
        assert devolucio.repartidor is None
        assert not Parada.objects.exists()

    @override_settings(DURADA_LLIURAMENT_MINUTS=30)
    def test_ocupa_el_forat_i_la_comanda_seguent_va_despres(self, lector, biblioteca, jordi):
        from prestecs.assignacio import assigna_comanda

        programa(lector, [crea_prestec(lector, biblioteca)])
        comanda = Comanda.objects.create(usuari=lector, biblioteca=biblioteca, estat=Comanda.Estat.PREPARADA)

        assert assigna_comanda(comanda)
        assert (comanda.data_lliurament, comanda.hora_inici_lliurament) == (DILLUNS, time(9, 30))

    @override_settings(DURADA_LLIURAMENT_MINUTS=30)
    def test_respecta_els_lliuraments_que_el_repartidor_ja_te(self, lector, biblioteca, jordi):
        Comanda.objects.create(
            usuari=lector,
            biblioteca=biblioteca,
            estat=Comanda.Estat.PREPARADA,
            repartidor=jordi,
            data_lliurament=DILLUNS,
            hora_inici_lliurament=time(9),
            hora_fi_lliurament=time(9, 30),
        )

        devolucio = programa(lector, [crea_prestec(lector, biblioteca)])

        devolucio.refresh_from_db()
        assert devolucio.hora_inici_recollida == time(9, 30)

    def test_sense_repartidors_es_queda_programada_sense_assignar(self, lector, biblioteca):
        devolucio = programa(lector, [crea_prestec(lector, biblioteca)])

        devolucio.refresh_from_db()
        assert devolucio.estat == Devolucio.Estat.PROGRAMADA
        assert devolucio.repartidor is None
        assert not Parada.objects.exists()

    def test_l_ordre_d_assignar_la_prova_de_nou(self, lector, biblioteca):
        devolucio = programa(lector, [crea_prestec(lector, biblioteca)])
        jordi = crea_repartidor("Jordi", "12345678Z")
        sortida = StringIO()

        call_command("assigna_comandes", stdout=sortida)

        devolucio.refresh_from_db()
        assert devolucio.repartidor == jordi
        assert sortida.getvalue().strip().splitlines() == [
            "Comandes assignades: 0. Sense repartidor disponible: 0.",
            "Recollides de devolucions assignades: 1. Sense repartidor disponible: 0.",
        ]

    def test_no_es_tornen_a_assignar_les_cancel_lades_ni_les_ja_assignades(self, lector, biblioteca, jordi):
        assignada = programa(lector, [crea_prestec(lector, biblioteca)])
        cancellada = Devolucio.objects.create(
            usuari=lector, biblioteca=biblioteca, tipus="domicili", estat=Devolucio.Estat.CANCELLADA
        )

        assert assigna_devolucions_pendents() == (0, 0)
        cancellada.refresh_from_db()
        assert cancellada.repartidor is None
        assert Parada.objects.filter(devolucio=assignada).count() == 2

    def test_es_geocodifica_l_adreca_de_recollida(self, lector, biblioteca, jordi, monkeypatch):
        adreces = []

        def geocodifica(text):
            adreces.append(text)
            return Decimal("41.400000"), Decimal("2.160000")

        monkeypatch.setattr("prestecs.devolucions.geocodifica_text", geocodifica)

        devolucio = programa(lector, [crea_prestec(lector, biblioteca)])

        devolucio.refresh_from_db()
        assert adreces == ["C/ de la Muntanya 12, Barcelona, Catalunya, Espanya"]
        assert (devolucio.latitud_recollida, devolucio.longitud_recollida) == (
            Decimal("41.400000"),
            Decimal("2.160000"),
        )


class TestRuta:
    def test_la_recollida_a_casa_va_abans_del_lliurament_a_la_biblioteca(self, lector, biblioteca, jordi, ruta):
        prestec = crea_prestec(lector, biblioteca, "La plaça del Diamant")
        devolucio = programa(lector, [prestec])

        resposta = ruta(jordi)

        assert resposta.status_code == 200
        recollida, lliurament = resposta.json()
        assert recollida == {
            "id": parades(devolucio)["recollida"].pk,
            "ordre": 1,
            "tipus": "recollida",
            "comanda": None,
            "devolucio": devolucio.pk,
            "estat": "programada",
            "estat_parada": "pendent",
            "motiu": "",
            "llibres": [
                {"id": prestec.llibre_id, "titol": "La plaça del Diamant", "autor": "Autora", "portada": ""}
            ],
            "adreca": {
                "biblioteca": None,
                "text": "C/ de la Muntanya 12, Barcelona",
                "latitud": None,
                "longitud": None,
            },
        }
        assert lliurament["tipus"] == "lliurament"
        assert lliurament["devolucio"] == devolucio.pk
        assert lliurament["adreca"] == {
            "biblioteca": {"id": biblioteca.pk, "nom": "Biblioteca Montbau"},
            "text": None,
            "latitud": 41.43,
            "longitud": 2.145,
        }

    @override_settings(DURADA_LLIURAMENT_MINUTS=30)
    def test_comandes_i_devolucions_s_ordenen_per_hora(self, lector, biblioteca, jordi, ruta):
        from prestecs.assignacio import assigna_comanda

        devolucio = programa(lector, [crea_prestec(lector, biblioteca)])
        comanda = Comanda.objects.create(usuari=lector, biblioteca=biblioteca, estat=Comanda.Estat.PREPARADA)
        assigna_comanda(comanda)

        ruta = ruta(jordi).json()

        assert [(p["tipus"], p["devolucio"], p["comanda"]) for p in ruta] == [
            ("recollida", devolucio.pk, None),
            ("lliurament", devolucio.pk, None),
            ("recollida", None, comanda.pk),
            ("lliurament", None, comanda.pk),
        ]

    def test_cancel_lar_la_devolucio_la_treu_de_la_ruta(self, lector, biblioteca, jordi, ruta):
        devolucio = programa(lector, [crea_prestec(lector, biblioteca)])

        client_de(lector).post(f"{URL_DEVOLUCIONS}{devolucio.pk}/cancellar/")

        assert ruta(jordi).json() == []
        assert {p.estat for p in parades(devolucio).values()} == {Parada.Estat.CANCELLADA}

    @override_settings(DURADA_LLIURAMENT_MINUTS=30)
    def test_cancel_lar_allibera_el_forat(self, lector, biblioteca, jordi):
        devolucio = programa(lector, [crea_prestec(lector, biblioteca)])
        client_de(lector).post(f"{URL_DEVOLUCIONS}{devolucio.pk}/cancellar/")

        altra = programa(lector, [crea_prestec(lector, biblioteca)])

        altra.refresh_from_db()
        assert altra.hora_inici_recollida == time(9)

    def test_no_surt_a_la_ruta_d_un_altre_repartidor(self, lector, biblioteca, jordi, ruta):
        programa(lector, [crea_prestec(lector, biblioteca)])
        anna = crea_repartidor("Anna", "87654321X", franges=())

        assert ruta(anna).json() == []


class TestCompletarParades:
    def test_completar_la_recollida_passa_la_devolucio_a_recollida(self, lector, biblioteca, jordi, parada):
        devolucio = programa(lector, [crea_prestec(lector, biblioteca)])

        resposta = parada(jordi, parades(devolucio)["recollida"].pk, "completar")

        assert resposta.status_code == 200
        assert resposta.json()["estat"] == "completada"
        assert resposta.json()["devolucio"] == devolucio.pk
        assert resposta.json()["comanda"] is None
        devolucio.refresh_from_db()
        assert devolucio.estat == Devolucio.Estat.RECOLLIDA
        assert Notificacio.objects.filter(usuari=lector).first().text == (
            "El repartidor ha recollit els llibres i els porta a la biblioteca."
        )

    def test_un_cop_recollida_l_usuari_ja_no_la_pot_cancel_lar(self, lector, biblioteca, jordi, parada):
        devolucio = programa(lector, [crea_prestec(lector, biblioteca)])
        parada(jordi, parades(devolucio)["recollida"].pk, "completar")

        resposta = client_de(lector).post(f"{URL_DEVOLUCIONS}{devolucio.pk}/cancellar/")

        assert resposta.status_code == 409

    def test_el_lliurament_a_la_biblioteca_no_tanca_els_prestecs(self, lector, biblioteca, jordi, parada):
        prestec = crea_prestec(lector, biblioteca)
        devolucio = programa(lector, [prestec])
        parada(jordi, parades(devolucio)["recollida"].pk, "completar")

        resposta = parada(jordi, parades(devolucio)["lliurament"].pk, "completar")

        assert resposta.status_code == 200
        devolucio.refresh_from_db()
        prestec.refresh_from_db()
        assert devolucio.estat == Devolucio.Estat.RECOLLIDA
        assert prestec.data_devolucio is None

    def test_no_es_pot_lliurar_abans_de_recollir(self, lector, biblioteca, jordi, parada):
        devolucio = programa(lector, [crea_prestec(lector, biblioteca)])

        resposta = parada(jordi, parades(devolucio)["lliurament"].pk, "completar")

        assert resposta.status_code == 409
        assert resposta.json() == {
            "detail": "Primer has de completar la recollida d'aquesta devolució a casa de l'usuari."
        }
        assert parades(devolucio)["lliurament"].estat == Parada.Estat.PENDENT

    def test_una_devolucio_cancel_lada_no_es_pot_recollir(self, lector, biblioteca, jordi, parada):
        devolucio = programa(lector, [crea_prestec(lector, biblioteca)])
        recollida = parades(devolucio)["recollida"]
        Devolucio.objects.filter(pk=devolucio.pk).update(estat=Devolucio.Estat.CANCELLADA)

        resposta = parada(jordi, recollida.pk, "completar")

        assert resposta.status_code == 409
        assert resposta.json() == {"detail": "La devolució no permet completar aquesta parada."}

    def test_un_altre_repartidor_no_la_pot_completar(self, lector, biblioteca, jordi, parada):
        devolucio = programa(lector, [crea_prestec(lector, biblioteca)])
        anna = crea_repartidor("Anna", "87654321X", franges=())

        resposta = parada(anna, parades(devolucio)["recollida"].pk, "completar")

        assert resposta.status_code == 404
        devolucio.refresh_from_db()
        assert devolucio.estat == Devolucio.Estat.PROGRAMADA


class TestParadesFallides:
    def test_si_falla_la_recollida_es_torna_a_planificar(self, lector, biblioteca, parada):
        jordi = crea_repartidor(
            "Jordi", "12345678Z", franges=((Dia.DILLUNS, time(9), time(13)), (Dia.DIMARTS, time(9), time(13)))
        )
        devolucio = programa(lector, [crea_prestec(lector, biblioteca)])
        recollida = parades(devolucio)["recollida"]

        resposta = parada(jordi, recollida.pk, "fallida", "No hi havia ningú a casa")

        assert resposta.status_code == 200
        assert resposta.json()["devolucio"] == devolucio.pk
        devolucio.refresh_from_db()
        assert devolucio.estat == Devolucio.Estat.PROGRAMADA
        recollida.refresh_from_db()
        assert recollida.estat == Parada.Estat.FALLIDA
        assert recollida.motiu == "No hi havia ningú a casa"
        # El lliurament de dilluns ja no s'ha de fer; la devolució té parades noves.
        assert Parada.objects.get(devolucio=devolucio, ruta__data=DILLUNS, tipus="lliurament").estat == (
            Parada.Estat.CANCELLADA
        )
        assert devolucio.repartidor == jordi
        assert devolucio.data_recollida == DIMARTS
        assert set(
            Parada.objects.filter(devolucio=devolucio, ruta__data=DIMARTS).values_list("tipus", "estat")
        ) == {("recollida", "pendent"), ("lliurament", "pendent")}

    def test_si_falla_la_recollida_i_no_hi_ha_forat_es_queda_sense_repartidor(self, lector, biblioteca, jordi, parada):
        devolucio = programa(lector, [crea_prestec(lector, biblioteca)])
        # Jordi només té franges els dilluns: el següent forat és d'aquí a una setmana.
        jordi.perfil_repartidor.franges.all().delete()

        parada(jordi, parades(devolucio)["recollida"].pk, "fallida", "Portal tancat")

        devolucio.refresh_from_db()
        assert devolucio.estat == Devolucio.Estat.PROGRAMADA
        assert devolucio.repartidor is None
        assert devolucio.data_recollida is None

    def test_si_falla_el_lliurament_la_devolucio_continua_recollida(self, lector, biblioteca, jordi, parada):
        devolucio = programa(lector, [crea_prestec(lector, biblioteca)])
        parada(jordi, parades(devolucio)["recollida"].pk, "completar")

        resposta = parada(jordi, parades(devolucio)["lliurament"].pk, "fallida", "La biblioteca era tancada")

        assert resposta.status_code == 200
        devolucio.refresh_from_db()
        assert devolucio.estat == Devolucio.Estat.RECOLLIDA
        assert devolucio.repartidor == jordi


class TestFinsALaBiblioteca:
    def test_la_biblioteca_rep_els_llibres_que_porta_el_repartidor(self, lector, biblioteca, jordi, parada):
        prestec = crea_prestec(lector, biblioteca)
        devolucio = programa(lector, [prestec])
        url_rebuda = f"/api/prestecs/biblioteca/devolucions/{devolucio.pk}/rebuda/"

        abans = client_de(biblioteca).post(url_rebuda)
        parada(jordi, parades(devolucio)["recollida"].pk, "completar")
        parada(jordi, parades(devolucio)["lliurament"].pk, "completar")
        despres = client_de(biblioteca).post(url_rebuda)

        assert abans.status_code == 409
        assert despres.status_code == 200
        assert despres.json()["estat"] == "rebuda"
        prestec.refresh_from_db()
        assert prestec.data_devolucio == DILLUNS
