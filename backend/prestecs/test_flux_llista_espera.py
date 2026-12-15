"""Flux complet de la llista d'espera per l'API i casos de concurrència (US30-T3).

Els tests de la T1 i la T2 proven cada peça per separat. Aquí se segueix el camí
sencer amb només crides a l'API (l'usuari, un altre lector i la biblioteca) i es
comprova què passa quan dues operacions que tornen l'estoc arriben alhora.
"""

import threading
from datetime import timedelta

import pytest
from django.db import connection
from django.utils import timezone
from rest_framework.test import APIClient

from cataleg.models import ExemplarBiblioteca, Llibre, LlistaEspera
from cataleg.serializers import ExemplarsCatalegSerializer
from prestecs.devolucions import programa_devolucio, rep_devolucio
from prestecs.models import Comanda, Devolucio, LiniaComanda, Notificacio, Prestec
from usuaris.models import Biblioteca, Usuari

URL_LLISTA = "/api/cataleg/llista-espera/"
URL_COMANDES = "/api/prestecs/comandes/"
URL_DEVOLUCIONS = "/api/prestecs/devolucions/"
URL_BIBLIOTECA = "/api/prestecs/biblioteca/devolucions/"
URL_NOTIFICACIONS = "/api/prestecs/notificacions/"
URL_CATALEG = "/api/cataleg/biblioteca/llibres/"

TEXT = 'El llibre "Solitud" ja està disponible a Biblioteca Montbau. Ja el pots demanar.'


def url_espera(llibre):
    return f"/api/cataleg/llibres/{llibre.pk}/llista-espera/"


def url_biblioteques(llibre):
    return f"/api/cataleg/llibres/{llibre.pk}/biblioteques/"


def crea_usuari(correu, rol=Usuari.Role.USUARI):
    return Usuari.objects.create_user(
        correu,
        "Llibres-de-tardor-24",
        {
            "name": correu.split("@")[0],
            "address": "C/ Major 1",
            "library_card_number": correu,
            "role": rol,
        },
    )


def crea_biblioteca(correu="biblioteca@example.com", nom="Biblioteca Montbau"):
    usuari = crea_usuari(correu, Usuari.Role.BIBLIOTECA)
    Biblioteca.objects.create(usuari=usuari, nom=nom)
    # Crear el perfil deixa el compte pendent de verificació.
    Usuari.objects.filter(pk=usuari.pk).update(is_active=True)
    usuari.refresh_from_db()
    return usuari


def crea_llibre(titol="Solitud", isbn="9788466421126"):
    return Llibre.objects.create(titol=titol, autor="Víctor Català", isbn=isbn)


def client_de(usuari):
    client = APIClient()
    client.force_authenticate(usuari)
    return client


def crea_prestec(usuari, biblioteca, llibre):
    comanda = Comanda.objects.create(usuari=usuari, biblioteca=biblioteca, estat=Comanda.Estat.LLIURADA)
    linia = LiniaComanda.objects.create(comanda=comanda, llibre=llibre)
    avui = timezone.localdate()
    return Prestec.objects.create(
        linia=linia,
        usuari=usuari,
        llibre=llibre,
        biblioteca=biblioteca,
        data_inici=avui - timedelta(days=10),
        data_limit=avui + timedelta(days=20),
    )


def avisos_del_llibre(client):
    return [n for n in client.get(URL_NOTIFICACIONS).json() if n["llibre"] is not None]


def llibres_en_espera(client):
    return [entrada["llibre"]["id"] for entrada in client.get(URL_LLISTA).json()]


@pytest.mark.django_db
class TestFluxComplet:
    def test_apuntar_se_tornar_el_llibre_i_rebre_l_avis(self):
        biblioteca, llibre = crea_biblioteca(), crea_llibre()
        ExemplarBiblioteca.objects.create(llibre=llibre, biblioteca=biblioteca, quantitat=0)
        lectora, altre = client_de(crea_usuari("lectora@example.com")), crea_usuari("altre@example.com")
        prestec = crea_prestec(altre, biblioteca, llibre)

        # La lectora veu que no hi ha estoc i s'apunta a la llista d'espera.
        assert client_de(altre).get(url_biblioteques(llibre)).json()["biblioteques"] == []
        assert lectora.post(url_espera(llibre)).status_code == 201
        assert llibres_en_espera(lectora) == [llibre.pk]

        # L'altre lector torna el llibre i la biblioteca el rep.
        devolucio = client_de(altre).post(
            URL_DEVOLUCIONS, {"prestecs": [prestec.pk], "tipus": "biblioteca"}, format="json"
        ).json()
        assert avisos_del_llibre(lectora) == []
        rebuda = client_de(biblioteca).post(f"{URL_BIBLIOTECA}{devolucio['id']}/rebuda/")
        assert rebuda.status_code == 200

        # La lectora rep l'avís, ja no és a la llista i el llibre torna a sortir.
        [avis] = avisos_del_llibre(lectora)
        assert avis["text"] == TEXT
        assert (avis["llibre"], avis["comanda"], avis["devolucio"], avis["llegida"]) == (llibre.pk, None, None, False)
        assert llibres_en_espera(lectora) == []
        [disponible] = lectora.get(url_biblioteques(llibre)).json()["biblioteques"]
        assert (disponible["id"], disponible["exemplars"]) == (biblioteca.pk, 1)

        # Pot marcar l'avís com a llegit i demanar el llibre.
        assert lectora.post(f"{URL_NOTIFICACIONS}{avis['id']}/llegida/").json()["llegida"] is True
        comanda = lectora.post(
            URL_COMANDES,
            {"biblioteca": biblioteca.pk, "llibres": [llibre.pk], "tipus_lliurament": "recollida"},
            format="json",
        )
        assert comanda.status_code == 201
        assert ExemplarBiblioteca.objects.get(llibre=llibre).quantitat == 0

    def test_una_comanda_cancel_lada_avisa_la_llista(self):
        biblioteca, llibre = crea_biblioteca(), crea_llibre()
        ExemplarBiblioteca.objects.create(llibre=llibre, biblioteca=biblioteca, quantitat=1)
        lectora, altre = client_de(crea_usuari("lectora@example.com")), client_de(crea_usuari("altre@example.com"))

        comanda = altre.post(
            URL_COMANDES,
            {"biblioteca": biblioteca.pk, "llibres": [llibre.pk], "tipus_lliurament": "recollida"},
            format="json",
        ).json()
        lectora.post(url_espera(llibre))
        assert altre.post(f"{URL_COMANDES}{comanda['id']}/cancellar/").status_code == 200

        assert [avis["text"] for avis in avisos_del_llibre(lectora)] == [TEXT]
        assert llibres_en_espera(lectora) == []
        assert avisos_del_llibre(altre) == []

    def test_la_biblioteca_afegeix_exemplars_i_avisa_la_llista(self):
        biblioteca, llibre = crea_biblioteca(), crea_llibre()
        ExemplarBiblioteca.objects.create(llibre=llibre, biblioteca=biblioteca, quantitat=0)
        lectora = client_de(crea_usuari("lectora@example.com"))
        lectora.post(url_espera(llibre))

        resposta = client_de(biblioteca).patch(f"{URL_CATALEG}{llibre.pk}/exemplars/", {"exemplars": 2}, format="json")

        assert resposta.status_code == 200
        assert [avis["text"] for avis in avisos_del_llibre(lectora)] == [TEXT]

    def test_qui_surt_de_la_llista_no_rep_l_avis(self):
        biblioteca, llibre = crea_biblioteca(), crea_llibre()
        ExemplarBiblioteca.objects.create(llibre=llibre, biblioteca=biblioteca, quantitat=0)
        lectora = client_de(crea_usuari("lectora@example.com"))
        lectora.post(url_espera(llibre))
        assert lectora.delete(url_espera(llibre)).status_code == 204

        client_de(biblioteca).patch(f"{URL_CATALEG}{llibre.pk}/exemplars/", {"exemplars": 2}, format="json")

        assert avisos_del_llibre(lectora) == []

    def test_es_pot_tornar_a_apuntar_i_rep_un_avis_nou(self):
        biblioteca, llibre = crea_biblioteca(), crea_llibre()
        ExemplarBiblioteca.objects.create(llibre=llibre, biblioteca=biblioteca, quantitat=0)
        lectora = client_de(crea_usuari("lectora@example.com"))
        cataleg = client_de(biblioteca)
        url = f"{URL_CATALEG}{llibre.pk}/exemplars/"

        lectora.post(url_espera(llibre))
        cataleg.patch(url, {"exemplars": 1}, format="json")
        cataleg.patch(url, {"exemplars": 0}, format="json")
        assert lectora.post(url_espera(llibre)).status_code == 201
        cataleg.patch(url, {"exemplars": 1}, format="json")

        assert len(avisos_del_llibre(lectora)) == 2
        assert llibres_en_espera(lectora) == []

    def test_l_avis_arriba_de_la_primera_biblioteca_on_torna_a_estar_disponible(self):
        montbau, gracia = crea_biblioteca(), crea_biblioteca("gracia@example.com", "Biblioteca Gràcia")
        llibre = crea_llibre()
        for biblioteca in (montbau, gracia):
            ExemplarBiblioteca.objects.create(llibre=llibre, biblioteca=biblioteca, quantitat=0)
        lectora = client_de(crea_usuari("lectora@example.com"))
        lectora.post(url_espera(llibre))

        client_de(gracia).patch(f"{URL_CATALEG}{llibre.pk}/exemplars/", {"exemplars": 1}, format="json")
        client_de(montbau).patch(f"{URL_CATALEG}{llibre.pk}/exemplars/", {"exemplars": 1}, format="json")

        assert [avis["text"] for avis in avisos_del_llibre(lectora)] == [
            'El llibre "Solitud" ja està disponible a Biblioteca Gràcia. Ja el pots demanar.'
        ]

    def test_una_devolucio_de_diversos_llibres_avisa_nomes_els_que_no_n_hi_havia(self):
        biblioteca = crea_biblioteca()
        esgotat, amb_estoc = crea_llibre(), crea_llibre("Mirall trencat", "9788429740011")
        ExemplarBiblioteca.objects.create(llibre=esgotat, biblioteca=biblioteca, quantitat=0)
        ExemplarBiblioteca.objects.create(llibre=amb_estoc, biblioteca=biblioteca, quantitat=2)
        lectora = crea_usuari("lectora@example.com")
        for llibre in (esgotat, amb_estoc):
            LlistaEspera.objects.create(usuari=lectora, llibre=llibre)
        altre = crea_usuari("altre@example.com")
        prestecs = [crea_prestec(altre, biblioteca, llibre) for llibre in (esgotat, amb_estoc)]

        rep_devolucio(programa_devolucio(altre, prestecs, Devolucio.Tipus.BIBLIOTECA))

        assert [avis["llibre"] for avis in avisos_del_llibre(client_de(lectora))] == [esgotat.pk]
        assert llibres_en_espera(client_de(lectora)) == [amb_estoc.pk]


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


def canvia_exemplars(id_exemplar, quantitat):
    exemplar = ExemplarBiblioteca.objects.get(pk=id_exemplar)
    serializer = ExemplarsCatalegSerializer(exemplar, data={"exemplars": quantitat})
    serializer.is_valid(raise_exception=True)
    return serializer.save()


@pytest.mark.django_db(transaction=True)
class TestOperacionsAlhora:
    def test_dues_devolucions_del_mateix_llibre_avisen_un_sol_cop(self):
        biblioteca, llibre = crea_biblioteca(), crea_llibre()
        ExemplarBiblioteca.objects.create(llibre=llibre, biblioteca=biblioteca, quantitat=0)
        lectora = crea_usuari("lectora@example.com")
        LlistaEspera.objects.create(usuari=lectora, llibre=llibre)
        devolucions = [
            programa_devolucio(usuari, [crea_prestec(usuari, biblioteca, llibre)], Devolucio.Tipus.BIBLIOTECA)
            for usuari in (crea_usuari("a@example.com"), crea_usuari("b@example.com"))
        ]

        resultats = en_paral_lel(*(lambda d=d: rep_devolucio(d) for d in devolucions))

        assert not [r for r in resultats if isinstance(r, Exception)]
        assert ExemplarBiblioteca.objects.get(llibre=llibre).quantitat == 2
        assert Notificacio.objects.filter(usuari=lectora, llibre=llibre).count() == 1
        assert not LlistaEspera.objects.exists()

    def test_dos_canvis_d_exemplars_alhora_avisen_un_sol_cop(self):
        biblioteca, llibre = crea_biblioteca(), crea_llibre()
        exemplar = ExemplarBiblioteca.objects.create(llibre=llibre, biblioteca=biblioteca, quantitat=0)
        lectora = crea_usuari("lectora@example.com")
        LlistaEspera.objects.create(usuari=lectora, llibre=llibre)

        resultats = en_paral_lel(lambda: canvia_exemplars(exemplar.pk, 2), lambda: canvia_exemplars(exemplar.pk, 3))

        assert not [r for r in resultats if isinstance(r, Exception)]
        assert Notificacio.objects.filter(usuari=lectora, llibre=llibre).count() == 1

    def test_una_devolucio_i_un_canvi_d_exemplars_alhora_avisen_un_sol_cop(self):
        biblioteca, llibre = crea_biblioteca(), crea_llibre()
        exemplar = ExemplarBiblioteca.objects.create(llibre=llibre, biblioteca=biblioteca, quantitat=0)
        lectora, altre = crea_usuari("lectora@example.com"), crea_usuari("altre@example.com")
        LlistaEspera.objects.create(usuari=lectora, llibre=llibre)
        devolucio = programa_devolucio(altre, [crea_prestec(altre, biblioteca, llibre)], Devolucio.Tipus.BIBLIOTECA)

        resultats = en_paral_lel(lambda: rep_devolucio(devolucio), lambda: canvia_exemplars(exemplar.pk, 2))

        assert not [r for r in resultats if isinstance(r, Exception)]
        assert Notificacio.objects.filter(usuari=lectora, llibre=llibre).count() == 1

    def test_sortir_de_la_llista_mentre_arriba_l_avis(self):
        biblioteca, llibre = crea_biblioteca(), crea_llibre()
        exemplar = ExemplarBiblioteca.objects.create(llibre=llibre, biblioteca=biblioteca, quantitat=0)
        lectora = crea_usuari("lectora@example.com")
        LlistaEspera.objects.create(usuari=lectora, llibre=llibre)

        resultats = en_paral_lel(
            lambda: canvia_exemplars(exemplar.pk, 1),
            lambda: client_de(lectora).delete(url_espera(llibre)).status_code,
        )

        assert not [r for r in resultats if isinstance(r, Exception)]
        assert resultats[1] == 204
        assert not LlistaEspera.objects.exists()
        assert Notificacio.objects.filter(usuari=lectora, llibre=llibre).count() <= 1
