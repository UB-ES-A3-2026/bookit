"""Flux complet de la valoració d'un llibre per l'API i operacions alhora (US32-T3).

Els tests de cada endpoint són a `test_valoracions.py` (US32-T1) i
`test_detall_llibre.py` (US32-T2). Aquí es segueix el camí sencer: un lector
té el llibre en préstec, el torna, el valora, canvia la valoració i la treu, i
es comprova a cada pas què diuen la fitxa i la cerca.
"""

import threading
from datetime import date, timedelta

import pytest
from django.db import connection
from rest_framework.test import APIClient

from cataleg.models import ExemplarBiblioteca, Llibre, Valoracio
from prestecs.models import Comanda, LiniaComanda, Prestec
from usuaris.models import Biblioteca, Usuari

NOMES_TORNATS = "Només pots valorar els llibres que has tingut en préstec i ja has tornat."
SENSE_PERMISOS = "No té permisos per realitzar aquesta acció."
URL_DEVOLUCIONS = "/api/prestecs/devolucions/"
URL_REBUDA = "/api/prestecs/biblioteca/devolucions/{}/rebuda/"


def crea_usuari(correu, rol=Usuari.Role.USUARI):
    usuari = Usuari.objects.create_user(
        correu,
        "Llibres-de-tardor-24",
        {
            "name": correu.split("@")[0],
            "address": "C/ de la Muntanya 12, Barcelona",
            "library_card_number": correu,
            "role": rol,
        },
    )
    if rol != Usuari.Role.USUARI:
        Usuari.objects.filter(pk=usuari.pk).update(is_active=True)
        usuari.refresh_from_db()
    return usuari


def crea_biblioteca():
    usuari = crea_usuari("biblioteca@example.com", Usuari.Role.BIBLIOTECA)
    # En crear el perfil, el compte queda pendent de verificar: s'activa després.
    Biblioteca.objects.create(usuari=usuari, nom="Biblioteca Montbau")
    Usuari.objects.filter(pk=usuari.pk).update(is_active=True)
    usuari.refresh_from_db()
    return usuari


def crea_prestec(usuari, llibre, biblioteca):
    """Préstec en curs: l'usuari encara té el llibre."""
    comanda = Comanda.objects.create(usuari=usuari, biblioteca=biblioteca, estat=Comanda.Estat.LLIURADA)
    linia = LiniaComanda.objects.create(comanda=comanda, llibre=llibre)
    avui = date.today()
    return Prestec.objects.create(
        linia=linia,
        usuari=usuari,
        llibre=llibre,
        biblioteca=biblioteca,
        data_inici=avui - timedelta(days=10),
        data_limit=avui + timedelta(days=20),
    )


def client_de(usuari):
    client = APIClient()
    client.force_authenticate(usuari)
    return client


def url_valoracio(llibre):
    return f"/api/cataleg/llibres/{llibre.id}/valoracio/"


def fitxa(client, llibre):
    dades = client.get(f"/api/cataleg/llibres/{llibre.id}/").json()
    return {camp: dades[camp] for camp in ("mitjana_valoracions", "nombre_valoracions", "la_meva_valoracio", "pot_valorar")}


def cerca(llibre):
    resultat = APIClient().get("/api/cataleg/llibres/", {"q": llibre.titol}).json()["results"][0]
    return resultat["mitjana_valoracions"], resultat["nombre_valoracions"]


def torna(client_usuari, client_biblioteca, prestec):
    """L'usuari programa la devolució a la biblioteca i la biblioteca la rep, tot per l'API."""
    devolucio = client_usuari.post(
        URL_DEVOLUCIONS, {"prestecs": [prestec.pk], "tipus": "biblioteca"}, format="json"
    )
    assert devolucio.status_code == 201, devolucio.json()
    rebuda = client_biblioteca.post(URL_REBUDA.format(devolucio.json()["id"]))
    assert rebuda.status_code == 200, rebuda.json()


@pytest.fixture
def escenari(db):
    biblioteca = crea_biblioteca()
    llibre = Llibre.objects.create(titol="Solitud", autor="Víctor Català", isbn="9788475882574")
    ExemplarBiblioteca.objects.create(llibre=llibre, biblioteca=biblioteca, quantitat=0)
    laia, pau = crea_usuari("laia@example.com"), crea_usuari("pau@example.com")
    return {
        "llibre": llibre,
        "biblioteca": client_de(biblioteca),
        "laia": client_de(laia),
        "pau": client_de(pau),
        "prestec_laia": crea_prestec(laia, llibre, biblioteca),
        "prestec_pau": crea_prestec(pau, llibre, biblioteca),
        "usuaris": {"laia": laia, "pau": pau, "biblioteca": biblioteca},
    }


@pytest.mark.django_db
class TestFluxComplet:
    def test_de_tornar_el_llibre_a_treure_la_valoracio(self, escenari):
        llibre, laia, pau = escenari["llibre"], escenari["laia"], escenari["pau"]

        # Mentre el té en préstec, no el pot valorar.
        assert fitxa(laia, llibre) == {
            "mitjana_valoracions": None,
            "nombre_valoracions": 0,
            "la_meva_valoracio": None,
            "pot_valorar": False,
        }
        resposta = laia.put(url_valoracio(llibre), {"puntuacio": 4}, format="json")
        assert resposta.status_code == 403
        assert resposta.json() == {"detail": NOMES_TORNATS}

        # El torna i la biblioteca el rep: ja el pot valorar.
        torna(laia, escenari["biblioteca"], escenari["prestec_laia"])
        assert fitxa(laia, llibre)["pot_valorar"] is True

        assert laia.put(url_valoracio(llibre), {"puntuacio": 4}, format="json").status_code == 201
        assert fitxa(laia, llibre) == {
            "mitjana_valoracions": 4.0,
            "nombre_valoracions": 1,
            "la_meva_valoracio": 4,
            "pot_valorar": True,
        }
        assert cerca(llibre) == (4.0, 1)

        # El Pau encara el té: veu la mitjana, però no el pot valorar.
        assert fitxa(pau, llibre) == {
            "mitjana_valoracions": 4.0,
            "nombre_valoracions": 1,
            "la_meva_valoracio": None,
            "pot_valorar": False,
        }

        # El Pau també el torna i el valora.
        torna(pau, escenari["biblioteca"], escenari["prestec_pau"])
        assert pau.put(url_valoracio(llibre), {"puntuacio": 2}, format="json").status_code == 201
        assert cerca(llibre) == (3.0, 2)

        # La Laia canvia la seva valoració.
        resposta = laia.put(url_valoracio(llibre), {"puntuacio": 5}, format="json")
        assert resposta.status_code == 200
        assert fitxa(laia, llibre)["la_meva_valoracio"] == 5
        assert cerca(llibre) == (3.5, 2)

        # La Laia la treu: només queda la del Pau, i la Laia la pot tornar a posar.
        assert laia.delete(url_valoracio(llibre)).status_code == 204
        assert fitxa(laia, llibre) == {
            "mitjana_valoracions": 2.0,
            "nombre_valoracions": 1,
            "la_meva_valoracio": None,
            "pot_valorar": True,
        }
        assert fitxa(pau, llibre)["la_meva_valoracio"] == 2
        assert cerca(llibre) == (2.0, 1)

        # El Pau també la treu: el llibre es queda sense valoracions.
        assert pau.delete(url_valoracio(llibre)).status_code == 204
        assert cerca(llibre) == (None, 0)
        assert not Valoracio.objects.exists()

    def test_el_pot_valorar_encara_que_l_hagi_tornat_a_demanar(self, escenari):
        llibre, laia = escenari["llibre"], escenari["laia"]
        torna(laia, escenari["biblioteca"], escenari["prestec_laia"])
        biblioteca = escenari["usuaris"]["biblioteca"]
        crea_prestec(escenari["usuaris"]["laia"], llibre, biblioteca)

        assert fitxa(laia, llibre)["pot_valorar"] is True
        assert laia.put(url_valoracio(llibre), {"puntuacio": 3}, format="json").status_code == 201

    def test_una_devolucio_programada_pero_no_rebuda_no_compta(self, escenari):
        llibre, laia = escenari["llibre"], escenari["laia"]
        laia.post(
            URL_DEVOLUCIONS,
            {"prestecs": [escenari["prestec_laia"].pk], "tipus": "biblioteca"},
            format="json",
        )

        assert fitxa(laia, llibre)["pot_valorar"] is False
        assert laia.put(url_valoracio(llibre), {"puntuacio": 3}, format="json").status_code == 403

    def test_tornar_un_llibre_no_deixa_valorar_ne_un_altre(self, escenari):
        llibre, laia = escenari["llibre"], escenari["laia"]
        torna(laia, escenari["biblioteca"], escenari["prestec_laia"])
        altre = Llibre.objects.create(titol="Mirall trencat", autor="Mercè Rodoreda", isbn="9788466410793")

        assert fitxa(laia, altre)["pot_valorar"] is False
        assert laia.put(url_valoracio(altre), {"puntuacio": 3}, format="json").status_code == 403
        assert fitxa(laia, llibre)["pot_valorar"] is True

    def test_la_biblioteca_que_rep_el_llibre_no_el_pot_valorar(self, escenari):
        llibre, biblioteca = escenari["llibre"], escenari["biblioteca"]
        torna(escenari["laia"], biblioteca, escenari["prestec_laia"])

        resposta = biblioteca.put(url_valoracio(llibre), {"puntuacio": 5}, format="json")

        assert resposta.status_code == 403
        assert resposta.json() == {"detail": SENSE_PERMISOS}
        assert fitxa(biblioteca, llibre)["pot_valorar"] is False

    def test_un_visitant_veu_la_mitjana_pero_no_pot_valorar(self, escenari):
        llibre, laia = escenari["llibre"], escenari["laia"]
        torna(laia, escenari["biblioteca"], escenari["prestec_laia"])
        laia.put(url_valoracio(llibre), {"puntuacio": 4}, format="json")
        visitant = APIClient()

        assert fitxa(visitant, llibre) == {
            "mitjana_valoracions": 4.0,
            "nombre_valoracions": 1,
            "la_meva_valoracio": None,
            "pot_valorar": False,
        }
        assert visitant.put(url_valoracio(llibre), {"puntuacio": 4}, format="json").status_code == 401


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
    @pytest.fixture
    def tornat(self):
        biblioteca = crea_biblioteca()
        llibre = Llibre.objects.create(titol="Solitud", autor="Víctor Català", isbn="9788475882574")
        laia = crea_usuari("laia@example.com")
        Prestec.objects.filter(pk=crea_prestec(laia, llibre, biblioteca).pk).update(data_devolucio=date.today())
        return laia, llibre

    def put(self, usuari, llibre, puntuacio):
        return lambda: client_de(usuari).put(url_valoracio(llibre), {"puntuacio": puntuacio}, format="json")

    def test_dues_valoracions_alhora_no_es_dupliquen(self, tornat):
        laia, llibre = tornat

        resultats = en_paral_lel(self.put(laia, llibre, 2), self.put(laia, llibre, 5))

        assert all(not isinstance(r, Exception) for r in resultats), resultats
        assert sorted(r.status_code for r in resultats) == [200, 201]
        assert Valoracio.objects.filter(usuari=laia, llibre=llibre).count() == 1
        assert Valoracio.objects.get().puntuacio in (2, 5)

    def test_valorar_i_treure_la_valoracio_alhora(self, tornat):
        laia, llibre = tornat
        client_de(laia).put(url_valoracio(llibre), {"puntuacio": 3}, format="json")

        resultats = en_paral_lel(
            self.put(laia, llibre, 4),
            lambda: client_de(laia).delete(url_valoracio(llibre)),
        )

        assert all(not isinstance(r, Exception) for r in resultats), resultats
        valorar, treure = resultats
        # Segons quina arriba primer, la valoració es canvia i després s'esborra, o
        # s'esborra i després se'n crea una de nova. Mai no n'hi ha dues.
        assert valorar.status_code in (200, 201)
        assert treure.status_code == 204
        assert Valoracio.objects.filter(usuari=laia, llibre=llibre).count() <= 1

    def test_dos_lectors_valoren_alhora(self, tornat):
        laia, llibre = tornat
        pau = crea_usuari("pau@example.com")
        biblioteca = Usuari.objects.get(email="biblioteca@example.com")
        Prestec.objects.filter(pk=crea_prestec(pau, llibre, biblioteca).pk).update(data_devolucio=date.today())

        resultats = en_paral_lel(self.put(laia, llibre, 4), self.put(pau, llibre, 2))

        assert [r.status_code for r in resultats] == [201, 201]
        assert APIClient().get(f"/api/cataleg/llibres/{llibre.id}/").json()["nombre_valoracions"] == 2
