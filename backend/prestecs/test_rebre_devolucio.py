"""Tests de les devolucions a la biblioteca: llistar-les i marcar-les com a rebudes (US9-T2)."""

from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from cataleg.models import ExemplarBiblioteca, Llibre
from prestecs.devolucions import programa_devolucio
from prestecs.models import Comanda, Devolucio, LiniaComanda, Notificacio, Prestec
from usuaris.models import Biblioteca, Usuari

pytestmark = pytest.mark.django_db

URL = "/api/prestecs/biblioteca/devolucions/"
URL_PRESTECS = "/api/prestecs/prestecs/"


def url_rebuda(id_devolucio):
    return f"{URL}{id_devolucio}/rebuda/"


def crea_usuari(correu, rol=Usuari.Role.USUARI, nom=None):
    return Usuari.objects.create_user(
        correu,
        "Llibres-de-tardor-24",
        {
            "name": nom or correu.split("@")[0],
            "address": "C/ Major 1",
            "library_card_number": correu,
            "role": rol,
        },
    )


def crea_biblioteca(correu, nom):
    usuari = crea_usuari(correu, Usuari.Role.BIBLIOTECA)
    Biblioteca.objects.create(usuari=usuari, nom=nom)
    # Crear el perfil deixa el compte pendent de verificació.
    Usuari.objects.filter(pk=usuari.pk).update(is_active=True)
    usuari.refresh_from_db()
    return usuari


def client_de(usuari):
    client = APIClient()
    client.force_authenticate(usuari)
    return client


@pytest.fixture
def lector():
    return crea_usuari("lector@example.com", nom="Mercè Rodoreda")


@pytest.fixture
def biblioteca():
    return crea_biblioteca("biblioteca@example.com", "Biblioteca Montbau")


@pytest.fixture
def client_biblioteca(biblioteca):
    return client_de(biblioteca)


def crea_prestec(usuari, biblioteca, llibre=None, dies=10):
    llibre = llibre or Llibre.objects.create(
        titol="Solitud", autor="Víctor Català", isbn=f"978{Llibre.objects.count():010d}"
    )
    comanda = Comanda.objects.create(usuari=usuari, biblioteca=biblioteca, estat=Comanda.Estat.LLIURADA)
    linia = LiniaComanda.objects.create(comanda=comanda, llibre=llibre)
    data_limit = timezone.localdate() + timedelta(days=dies)
    return Prestec.objects.create(
        linia=linia,
        usuari=usuari,
        llibre=llibre,
        biblioteca=biblioteca,
        data_inici=data_limit - timedelta(days=30),
        data_limit=data_limit,
    )


def programa(usuari, prestecs, tipus=Devolucio.Tipus.BIBLIOTECA, estat=None):
    adreca = "C/ Major 1" if tipus == Devolucio.Tipus.DOMICILI else ""
    devolucio = programa_devolucio(usuari, prestecs, tipus, adreca)
    if estat:
        Devolucio.objects.filter(pk=devolucio.pk).update(estat=estat)
        devolucio.refresh_from_db()
    return devolucio


def quantitat(biblioteca, llibre):
    return ExemplarBiblioteca.objects.get(biblioteca=biblioteca, llibre=llibre).quantitat


class TestLlista:
    def test_surten_les_programades_i_les_recollides_de_la_mes_antiga_a_la_mes_nova(
        self, client_biblioteca, lector, biblioteca
    ):
        a_la_biblioteca = programa(lector, [crea_prestec(lector, biblioteca)])
        recollida = programa(
            lector, [crea_prestec(lector, biblioteca)], Devolucio.Tipus.DOMICILI, Devolucio.Estat.RECOLLIDA
        )
        a_casa = programa(lector, [crea_prestec(lector, biblioteca)], Devolucio.Tipus.DOMICILI)

        resposta = client_biblioteca.get(URL)

        assert resposta.status_code == 200
        assert [d["id"] for d in resposta.json()] == [a_la_biblioteca.pk, recollida.pk, a_casa.pk]

    def test_cada_devolucio_diu_l_usuari_els_llibres_i_el_tipus(self, client_biblioteca, lector, biblioteca):
        prestec = crea_prestec(lector, biblioteca)
        devolucio = programa(lector, [prestec])

        [dades] = client_biblioteca.get(URL).json()

        assert dades == {
            "id": devolucio.pk,
            "estat": "programada",
            "tipus": "biblioteca",
            "usuari": {"id": lector.pk, "nom": "Mercè Rodoreda"},
            "biblioteca": {"id": biblioteca.pk, "nom": "Biblioteca Montbau"},
            "prestecs": [
                {
                    "id": prestec.pk,
                    "llibre": {
                        "id": prestec.llibre_id,
                        "titol": "Solitud",
                        "autor": "Víctor Català",
                        "portada": "",
                    },
                    "data_limit": prestec.data_limit.isoformat(),
                }
            ],
            "adreca_recollida": "",
            "creada": dades["creada"],
        }

    @pytest.mark.parametrize("estat", [Devolucio.Estat.CANCELLADA, Devolucio.Estat.REBUDA])
    def test_no_surten_les_cancel_lades_ni_les_rebudes(self, client_biblioteca, lector, biblioteca, estat):
        programa(lector, [crea_prestec(lector, biblioteca)], estat=estat)

        assert client_biblioteca.get(URL).json() == []

    def test_no_surten_les_d_una_altra_biblioteca(self, client_biblioteca, lector):
        altra = crea_biblioteca("altra@example.com", "Biblioteca Sant Pau")
        programa(lector, [crea_prestec(lector, altra)])

        assert client_biblioteca.get(URL).json() == []


class TestRebre:
    def test_tanca_els_prestecs(self, client_biblioteca, lector, biblioteca):
        prestecs = [crea_prestec(lector, biblioteca), crea_prestec(lector, biblioteca)]
        devolucio = programa(lector, prestecs)

        resposta = client_biblioteca.post(url_rebuda(devolucio.pk))

        assert resposta.status_code == 200
        assert resposta.json()["estat"] == "rebuda"
        assert Devolucio.objects.get().estat == Devolucio.Estat.REBUDA
        for prestec in prestecs:
            prestec.refresh_from_db()
            assert prestec.data_devolucio == timezone.localdate()

    def test_els_prestecs_deixen_de_sortir_a_l_usuari(self, client_biblioteca, lector, biblioteca):
        tornat = crea_prestec(lector, biblioteca)
        encara_el_te = crea_prestec(lector, biblioteca)
        devolucio = programa(lector, [tornat])

        client_biblioteca.post(url_rebuda(devolucio.pk))

        assert [p["id"] for p in client_de(lector).get(URL_PRESTECS).json()] == [encara_el_te.pk]

    def test_els_exemplars_tornen_a_l_estoc(self, client_biblioteca, lector, biblioteca):
        llibre = Llibre.objects.create(titol="Mirall trencat", autor="Mercè Rodoreda", isbn="9788400000001")
        altre = Llibre.objects.create(titol="Aloma", autor="Mercè Rodoreda", isbn="9788400000002")
        ExemplarBiblioteca.objects.create(biblioteca=biblioteca, llibre=llibre, quantitat=1)
        ExemplarBiblioteca.objects.create(biblioteca=biblioteca, llibre=altre, quantitat=0)
        segon_lector = crea_usuari("segon@example.com")
        devolucio = programa(
            lector, [crea_prestec(lector, biblioteca, llibre), crea_prestec(lector, biblioteca, altre)]
        )
        altra_devolucio = programa(segon_lector, [crea_prestec(segon_lector, biblioteca, llibre)])

        client_biblioteca.post(url_rebuda(devolucio.pk))
        client_biblioteca.post(url_rebuda(altra_devolucio.pk))

        assert quantitat(biblioteca, llibre) == 3
        assert quantitat(biblioteca, altre) == 1

    def test_un_llibre_que_ja_no_es_al_cataleg_hi_torna(self, client_biblioteca, lector, biblioteca):
        prestec = crea_prestec(lector, biblioteca)
        devolucio = programa(lector, [prestec])

        client_biblioteca.post(url_rebuda(devolucio.pk))

        assert quantitat(biblioteca, prestec.llibre) == 1

    def test_no_toca_l_estoc_d_altres_biblioteques(self, client_biblioteca, lector, biblioteca):
        altra = crea_biblioteca("altra@example.com", "Biblioteca Sant Pau")
        prestec = crea_prestec(lector, biblioteca)
        ExemplarBiblioteca.objects.create(biblioteca=altra, llibre=prestec.llibre, quantitat=4)

        client_biblioteca.post(url_rebuda(programa(lector, [prestec]).pk))

        assert quantitat(altra, prestec.llibre) == 4

    def test_es_pot_rebre_una_recollida_a_casa_ja_recollida(self, client_biblioteca, lector, biblioteca):
        devolucio = programa(
            lector, [crea_prestec(lector, biblioteca)], Devolucio.Tipus.DOMICILI, Devolucio.Estat.RECOLLIDA
        )

        resposta = client_biblioteca.post(url_rebuda(devolucio.pk))

        assert resposta.status_code == 200
        assert resposta.json()["estat"] == "rebuda"

    def test_l_usuari_rep_una_notificacio(self, client_biblioteca, lector, biblioteca):
        devolucio = programa(lector, [crea_prestec(lector, biblioteca)])

        client_biblioteca.post(url_rebuda(devolucio.pk))

        notificacio = Notificacio.objects.filter(usuari=lector).first()
        assert notificacio.text == "La biblioteca ha rebut els llibres que has tornat."
        assert notificacio.devolucio == devolucio

    def test_un_cop_rebuda_l_usuari_ja_no_la_pot_cancel_lar(self, client_biblioteca, lector, biblioteca):
        devolucio = programa(lector, [crea_prestec(lector, biblioteca)])
        client_biblioteca.post(url_rebuda(devolucio.pk))

        resposta = client_de(lector).post(f"/api/prestecs/devolucions/{devolucio.pk}/cancellar/")

        assert resposta.status_code == 409


class TestErrors:
    @pytest.mark.parametrize(
        ("tipus", "estat", "missatge"),
        [
            (Devolucio.Tipus.BIBLIOTECA, Devolucio.Estat.CANCELLADA, "Aquesta devolució està cancel·lada."),
            (Devolucio.Tipus.BIBLIOTECA, Devolucio.Estat.REBUDA, "Aquesta devolució ja s'ha rebut."),
            (Devolucio.Tipus.DOMICILI, None, "El repartidor encara no ha recollit els llibres."),
        ],
        ids=["cancel·lada", "ja-rebuda", "a-casa-sense-recollir"],
    )
    def test_no_es_pot_rebre(self, client_biblioteca, lector, biblioteca, tipus, estat, missatge):
        prestec = crea_prestec(lector, biblioteca)
        devolucio = programa(lector, [prestec], tipus, estat)
        ExemplarBiblioteca.objects.create(biblioteca=biblioteca, llibre=prestec.llibre, quantitat=2)
        notificacions = Notificacio.objects.count()

        resposta = client_biblioteca.post(url_rebuda(devolucio.pk))

        assert resposta.status_code == 409
        assert resposta.json() == {"detail": missatge}
        prestec.refresh_from_db()
        assert prestec.data_devolucio is None
        assert quantitat(biblioteca, prestec.llibre) == 2
        assert Notificacio.objects.count() == notificacions

    def test_rebre_dues_vegades_nomes_suma_un_cop_a_l_estoc(self, client_biblioteca, lector, biblioteca):
        prestec = crea_prestec(lector, biblioteca)
        devolucio = programa(lector, [prestec])

        client_biblioteca.post(url_rebuda(devolucio.pk))
        resposta = client_biblioteca.post(url_rebuda(devolucio.pk))

        assert resposta.status_code == 409
        assert quantitat(biblioteca, prestec.llibre) == 1

    def test_la_d_una_altra_biblioteca_rep_404(self, client_biblioteca, lector):
        altra = crea_biblioteca("altra@example.com", "Biblioteca Sant Pau")
        devolucio = programa(lector, [crea_prestec(lector, altra)])

        resposta = client_biblioteca.post(url_rebuda(devolucio.pk))

        assert resposta.status_code == 404
        assert Devolucio.objects.get().estat == Devolucio.Estat.PROGRAMADA

    def test_una_que_no_existeix_rep_404(self, client_biblioteca):
        assert client_biblioteca.post(url_rebuda(999999)).status_code == 404


class TestPermisos:
    @pytest.mark.parametrize("url", [URL, url_rebuda(1)])
    def test_sense_autenticacio_rep_401(self, url):
        client = APIClient()
        resposta = client.get(url) if url == URL else client.post(url)

        assert resposta.status_code == 401

    @pytest.mark.parametrize("rol", [Usuari.Role.USUARI, Usuari.Role.REPARTIDOR])
    def test_nomes_una_biblioteca_hi_pot_accedir(self, lector, biblioteca, rol):
        devolucio = programa(lector, [crea_prestec(lector, biblioteca)])
        client = client_de(crea_usuari(f"altre-{rol}@example.com", rol))

        assert client.get(URL).status_code == 403
        assert client.post(url_rebuda(devolucio.pk)).status_code == 403
        assert Devolucio.objects.get().estat == Devolucio.Estat.PROGRAMADA

    def test_una_biblioteca_desactivada_rep_403(self, client_biblioteca, biblioteca):
        Usuari.objects.filter(pk=biblioteca.pk).update(is_active=False)
        biblioteca.refresh_from_db()

        assert client_biblioteca.get(URL).status_code == 403
