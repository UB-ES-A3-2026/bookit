"""Flux complet de la devolució per l'API i casos de concurrència (US9-T4).

Els tests de la T1, la T2 i la T3 proven cada pas per separat. Aquí se segueix el
camí sencer d'una devolució amb només crides a l'API (l'usuari, la biblioteca i el
repartidor) i es comprova què passa quan dues operacions arriben alhora.
"""

import threading
from datetime import date, time, timedelta

import pytest
from django.db import connection
from rest_framework.test import APIClient

from cataleg.models import ExemplarBiblioteca, Llibre
from prestecs.devolucions import (
    DevolucioNoCancellable,
    DevolucioNoRebible,
    PrestecsJaProgramats,
    cancella_devolucio,
    programa_devolucio,
    rep_devolucio,
)
from prestecs.models import Comanda, Devolucio, LiniaComanda, Notificacio, Parada, Prestec
from usuaris.models import Biblioteca, FranjaDisponibilitat, PerfilRepartidor, Usuari

# El 22 de novembre de 2026 és diumenge: les recollides a casa van a dilluns.
DIUMENGE = date(2026, 11, 22)
DILLUNS = date(2026, 11, 23)

URL_PRESTECS = "/api/prestecs/prestecs/"
URL_DEVOLUCIONS = "/api/prestecs/devolucions/"
URL_BIBLIOTECA = "/api/prestecs/biblioteca/devolucions/"
URL_NOTIFICACIONS = "/api/prestecs/notificacions/"
URL_RUTA = "/api/prestecs/repartidor/ruta-avui/"
URL_CERCA = "/api/cataleg/llibres/"

TEXT_PROGRAMADA_BIBLIOTECA = "Has programat la devolució. Porta els llibres a Biblioteca Montbau."
TEXT_PROGRAMADA_DOMICILI = "Has programat la devolució. Un repartidor passarà a recollir els llibres per casa teva."
TEXT_RECOLLIDA = "El repartidor ha recollit els llibres i els porta a la biblioteca."
TEXT_REBUDA = "La biblioteca ha rebut els llibres que has tornat."
TEXT_CANCELLADA = "Has cancel·lat la devolució."


@pytest.fixture
def rellotge(monkeypatch):
    """Dia d'avui que es pot avançar durant el test."""

    class Rellotge:
        avui = DIUMENGE

        def __call__(self):
            return self.avui

    rellotge = Rellotge()
    monkeypatch.setattr("django.utils.timezone.localdate", rellotge)
    return rellotge


def crea_usuari(correu, rol=Usuari.Role.USUARI, nom=None):
    return Usuari.objects.create_user(
        correu,
        "Llibres-de-tardor-24",
        {
            "name": nom or correu.split("@")[0],
            "address": "C/ de la Muntanya 12, Barcelona",
            "library_card_number": correu,
            "role": rol,
        },
    )


def crea_biblioteca(correu="biblioteca@example.com", nom="Biblioteca Montbau"):
    usuari = crea_usuari(correu, Usuari.Role.BIBLIOTECA)
    Biblioteca.objects.create(usuari=usuari, nom=nom)
    Usuari.objects.filter(pk=usuari.pk).update(is_active=True)
    usuari.refresh_from_db()
    return usuari


def crea_repartidor():
    usuari = crea_usuari("jordi@example.com", Usuari.Role.REPARTIDOR, nom="Jordi")
    perfil = PerfilRepartidor.objects.create(
        usuari=usuari,
        cognoms="Puig",
        dni="12345678Z",
        telefon="612345678",
        vehicle=PerfilRepartidor.Vehicle.BICI,
        num_seguretat_social="281234567840",
        estat=PerfilRepartidor.Estat.VALIDAT,
    )
    perfil.franges.create(dia=FranjaDisponibilitat.Dia.DILLUNS, hora_inici=time(9), hora_fi=time(13))
    return usuari


def client_de(usuari):
    client = APIClient()
    client.force_authenticate(usuari)
    return client


def crea_prestec(usuari, biblioteca, titol="Solitud", isbn="9788475882574", exemplars=0, dies=20):
    """Préstec de l'únic exemplar d'un llibre: mentre dura, la biblioteca no en té cap."""
    llibre = Llibre.objects.create(titol=titol, autor="Víctor Català", isbn=isbn)
    ExemplarBiblioteca.objects.create(llibre=llibre, biblioteca=biblioteca, quantitat=exemplars)
    comanda = Comanda.objects.create(usuari=usuari, biblioteca=biblioteca, estat=Comanda.Estat.LLIURADA)
    linia = LiniaComanda.objects.create(comanda=comanda, llibre=llibre)
    data_limit = date.today() + timedelta(days=dies)
    return Prestec.objects.create(
        linia=linia,
        usuari=usuari,
        llibre=llibre,
        biblioteca=biblioteca,
        data_inici=data_limit - timedelta(days=30),
        data_limit=data_limit,
    )


def disponible(client, titol):
    [resultat] = client.get(URL_CERCA, {"q": titol}).json()["results"]
    return resultat["disponible"]


def notificacions(client):
    return [notificacio["text"] for notificacio in client.get(URL_NOTIFICACIONS).json()]


def estat_devolucio(client, id_devolucio):
    [devolucio] = [d for d in client.get(URL_DEVOLUCIONS).json() if d["id"] == id_devolucio]
    return devolucio["estat"]


@pytest.mark.django_db
class TestFluxALaBiblioteca:
    def test_de_programar_a_rebre(self):
        lector, biblioteca = crea_usuari("lector@example.com"), crea_biblioteca()
        usuari, llibreria = client_de(lector), client_de(biblioteca)
        prestec = crea_prestec(lector, biblioteca)
        assert disponible(usuari, "Solitud") is False

        devolucio = usuari.post(
            URL_DEVOLUCIONS, {"prestecs": [prestec.pk], "tipus": "biblioteca"}, format="json"
        ).json()
        assert usuari.get(URL_PRESTECS).json()[0]["devolucio"]["estat"] == "programada"
        assert [d["id"] for d in llibreria.get(URL_BIBLIOTECA).json()] == [devolucio["id"]]

        resposta = llibreria.post(f"{URL_BIBLIOTECA}{devolucio['id']}/rebuda/")

        assert resposta.status_code == 200
        assert usuari.get(URL_PRESTECS).json() == []
        assert estat_devolucio(usuari, devolucio["id"]) == "rebuda"
        assert llibreria.get(URL_BIBLIOTECA).json() == []
        assert disponible(usuari, "Solitud") is True
        assert notificacions(usuari) == [TEXT_REBUDA, TEXT_PROGRAMADA_BIBLIOTECA]

    def test_un_llibre_rebut_ja_no_es_pot_tornar_a_programar(self):
        lector, biblioteca = crea_usuari("lector@example.com"), crea_biblioteca()
        prestec = crea_prestec(lector, biblioteca)
        devolucio = programa_devolucio(lector, [prestec], Devolucio.Tipus.BIBLIOTECA)
        rep_devolucio(devolucio)

        resposta = client_de(lector).post(
            URL_DEVOLUCIONS, {"prestecs": [prestec.pk], "tipus": "biblioteca"}, format="json"
        )

        assert resposta.status_code == 400
        assert resposta.json() == {"prestecs": ["Algun dels préstecs no existeix."]}

    def test_un_prestec_amb_el_termini_superat_es_pot_tornar(self):
        lector, biblioteca = crea_usuari("lector@example.com"), crea_biblioteca()
        prestec = crea_prestec(lector, biblioteca, dies=-5)
        usuari = client_de(lector)
        assert usuari.get(URL_PRESTECS).json()[0]["termini_superat"] is True

        resposta = usuari.post(URL_DEVOLUCIONS, {"prestecs": [prestec.pk], "tipus": "biblioteca"}, format="json")

        assert resposta.status_code == 201

    def test_l_exemplar_tornat_es_pot_tornar_a_demanar(self):
        lector, biblioteca = crea_usuari("lector@example.com"), crea_biblioteca()
        altre = crea_usuari("altre@example.com")
        prestec = crea_prestec(lector, biblioteca)
        rep_devolucio(programa_devolucio(lector, [prestec], Devolucio.Tipus.BIBLIOTECA))

        resposta = client_de(altre).post(
            "/api/prestecs/comandes/",
            {"biblioteca": biblioteca.pk, "llibres": [prestec.llibre_id], "tipus_lliurament": "recollida"},
            format="json",
        )

        assert resposta.status_code == 201
        assert ExemplarBiblioteca.objects.get(llibre=prestec.llibre).quantitat == 0

    def test_tornar_una_part_dels_llibres(self):
        lector, biblioteca = crea_usuari("lector@example.com"), crea_biblioteca()
        tornat = crea_prestec(lector, biblioteca)
        es_queda = crea_prestec(lector, biblioteca, "Mirall trencat", "9788429740011")
        devolucio = programa_devolucio(lector, [tornat], Devolucio.Tipus.BIBLIOTECA)

        rep_devolucio(devolucio)

        prestecs = client_de(lector).get(URL_PRESTECS).json()
        assert [(p["id"], p["devolucio"]) for p in prestecs] == [(es_queda.pk, None)]


@pytest.mark.django_db
class TestFluxRecollidaACasa:
    def test_de_programar_a_rebre(self, rellotge):
        lector, biblioteca, jordi = crea_usuari("lector@example.com"), crea_biblioteca(), crea_repartidor()
        usuari, llibreria, repartidor = client_de(lector), client_de(biblioteca), client_de(jordi)
        prestec = crea_prestec(lector, biblioteca)

        devolucio = usuari.post(
            URL_DEVOLUCIONS, {"prestecs": [prestec.pk], "tipus": "domicili"}, format="json"
        ).json()
        rellotge.avui = DILLUNS
        recollida, lliurament = repartidor.get(URL_RUTA).json()
        assert (recollida["devolucio"], recollida["adreca"]["text"]) == (
            devolucio["id"],
            "C/ de la Muntanya 12, Barcelona",
        )
        assert lliurament["adreca"]["biblioteca"]["nom"] == "Biblioteca Montbau"

        repartidor.post(f"/api/prestecs/repartidor/parades/{recollida['id']}/completar/")
        assert estat_devolucio(usuari, devolucio["id"]) == "recollida"
        assert usuari.get(URL_PRESTECS).json()[0]["devolucio"]["estat"] == "recollida"
        assert llibreria.get(URL_BIBLIOTECA).json()[0]["estat"] == "recollida"

        repartidor.post(f"/api/prestecs/repartidor/parades/{lliurament['id']}/completar/")
        resposta = llibreria.post(f"{URL_BIBLIOTECA}{devolucio['id']}/rebuda/")

        assert resposta.status_code == 200
        assert usuari.get(URL_PRESTECS).json() == []
        assert disponible(usuari, "Solitud") is True
        assert [p["estat_parada"] for p in repartidor.get(URL_RUTA).json()] == ["completada", "completada"]
        assert notificacions(usuari) == [TEXT_REBUDA, TEXT_RECOLLIDA, TEXT_PROGRAMADA_DOMICILI]

    def test_cancel_lar_i_portar_los_a_la_biblioteca(self, rellotge):
        lector, biblioteca, jordi = crea_usuari("lector@example.com"), crea_biblioteca(), crea_repartidor()
        usuari = client_de(lector)
        prestec = crea_prestec(lector, biblioteca)
        a_casa = usuari.post(URL_DEVOLUCIONS, {"prestecs": [prestec.pk], "tipus": "domicili"}, format="json").json()

        usuari.post(f"{URL_DEVOLUCIONS}{a_casa['id']}/cancellar/")
        a_la_biblioteca = usuari.post(
            URL_DEVOLUCIONS, {"prestecs": [prestec.pk], "tipus": "biblioteca"}, format="json"
        )

        assert a_la_biblioteca.status_code == 201
        rellotge.avui = DILLUNS
        assert client_de(jordi).get(URL_RUTA).json() == []
        assert notificacions(usuari) == [TEXT_PROGRAMADA_BIBLIOTECA, TEXT_CANCELLADA, TEXT_PROGRAMADA_DOMICILI]


def en_paral_lel(*funcions):
    """Executa les funcions alhora, cadascuna amb la seva connexió, i en retorna el resultat o l'excepció."""
    barrera = threading.Barrier(len(funcions))
    resultats = [None] * len(funcions)

    def executa(index, funcio):
        try:
            barrera.wait()
            resultats[index] = funcio()
        except Exception as error:  # noqa: BLE001 - es comprova al test
            resultats[index] = error
        finally:
            connection.close()

    fils = [threading.Thread(target=executa, args=(i, f)) for i, f in enumerate(funcions)]
    for fil in fils:
        fil.start()
    for fil in fils:
        fil.join()
    return resultats


@pytest.mark.django_db(transaction=True)
class TestOperacionsAlhora:
    def test_dues_devolucions_del_mateix_llibre_alhora(self):
        lector, biblioteca = crea_usuari("lector@example.com"), crea_biblioteca()
        prestec = crea_prestec(lector, biblioteca)

        resultats = en_paral_lel(
            lambda: programa_devolucio(lector, [prestec], Devolucio.Tipus.BIBLIOTECA),
            lambda: programa_devolucio(lector, [prestec], Devolucio.Tipus.BIBLIOTECA),
        )

        assert sorted(type(r).__name__ for r in resultats) == ["Devolucio", PrestecsJaProgramats.__name__]
        assert Devolucio.objects.count() == 1

    def test_la_biblioteca_la_rep_dues_vegades_alhora(self):
        lector, biblioteca = crea_usuari("lector@example.com"), crea_biblioteca()
        prestec = crea_prestec(lector, biblioteca)
        devolucio = programa_devolucio(lector, [prestec], Devolucio.Tipus.BIBLIOTECA)

        resultats = en_paral_lel(
            lambda: rep_devolucio(Devolucio.objects.get(pk=devolucio.pk)),
            lambda: rep_devolucio(Devolucio.objects.get(pk=devolucio.pk)),
        )

        assert sorted(type(r).__name__ for r in resultats) == ["Devolucio", DevolucioNoRebible.__name__]
        assert ExemplarBiblioteca.objects.get(llibre=prestec.llibre).quantitat == 1
        assert Notificacio.objects.filter(text=TEXT_REBUDA).count() == 1

    def test_l_usuari_cancel_la_mentre_la_biblioteca_la_rep(self):
        lector, biblioteca = crea_usuari("lector@example.com"), crea_biblioteca()
        prestec = crea_prestec(lector, biblioteca)
        devolucio = programa_devolucio(lector, [prestec], Devolucio.Tipus.BIBLIOTECA)

        resultats = en_paral_lel(
            lambda: cancella_devolucio(Devolucio.objects.get(pk=devolucio.pk)),
            lambda: rep_devolucio(Devolucio.objects.get(pk=devolucio.pk)),
        )

        errors = [r for r in resultats if isinstance(r, (DevolucioNoCancellable, DevolucioNoRebible))]
        assert len(errors) == 1
        devolucio.refresh_from_db()
        prestec.refresh_from_db()
        estoc = ExemplarBiblioteca.objects.get(llibre=prestec.llibre).quantitat
        if devolucio.estat == Devolucio.Estat.REBUDA:
            assert (prestec.data_devolucio is not None, estoc) == (True, 1)
        else:
            assert devolucio.estat == Devolucio.Estat.CANCELLADA
            assert (prestec.data_devolucio, estoc) == (None, 0)

    def test_l_usuari_cancel_la_mentre_el_repartidor_la_recull(self, rellotge):
        lector, biblioteca, jordi = crea_usuari("lector@example.com"), crea_biblioteca(), crea_repartidor()
        prestec = crea_prestec(lector, biblioteca)
        devolucio = programa_devolucio(lector, [prestec], Devolucio.Tipus.DOMICILI, "C/ Major 1")
        # La parada de recollida només es pot completar el dia de la ruta.
        rellotge.avui = DILLUNS
        recollida = Parada.objects.get(devolucio=devolucio, tipus=Parada.Tipus.RECOLLIDA)
        from prestecs.serveis import ParadaAmbComandaInvalida, ParadaEnEstatTerminal, completa_parada

        resultats = en_paral_lel(
            lambda: cancella_devolucio(Devolucio.objects.get(pk=devolucio.pk)),
            lambda: completa_parada(recollida),
        )

        # Abans hi havia un bloqueig mutu entre totes dues: ara una guanya i l'altra
        # rep l'error de sempre (la parada ja cancel·lada o la devolució ja recollida).
        errors = [
            r
            for r in resultats
            if isinstance(r, (DevolucioNoCancellable, ParadaAmbComandaInvalida, ParadaEnEstatTerminal))
        ]
        assert len(errors) == 1
        devolucio.refresh_from_db()
        recollida.refresh_from_db()
        if devolucio.estat == Devolucio.Estat.RECOLLIDA:
            assert recollida.estat == Parada.Estat.COMPLETADA
        else:
            assert devolucio.estat == Devolucio.Estat.CANCELLADA
            assert recollida.estat == Parada.Estat.CANCELLADA
