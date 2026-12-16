"""Tests de programar i cancel·lar la devolució dels préstecs (US9-T1)."""

from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from cataleg.models import Llibre
from prestecs.models import Comanda, Devolucio, LiniaComanda, Notificacio, Prestec
from usuaris.models import Biblioteca, Usuari

pytestmark = pytest.mark.django_db

URL = "/api/prestecs/devolucions/"
URL_PRESTECS = "/api/prestecs/prestecs/"


def url_cancellar(id_devolucio):
    return f"{URL}{id_devolucio}/cancellar/"


def crea_usuari(correu, rol=Usuari.Role.USUARI, adreca="C/ Major 1"):
    return Usuari.objects.create_user(
        correu,
        "Llibres-de-tardor-24",
        {"name": correu.split("@")[0], "address": adreca, "library_card_number": correu, "role": rol},
    )


def crea_biblioteca(correu, nom):
    usuari = crea_usuari(correu, Usuari.Role.BIBLIOTECA)
    Biblioteca.objects.create(usuari=usuari, nom=nom)
    return usuari


def client_de(usuari):
    client = APIClient()
    client.force_authenticate(usuari)
    return client


@pytest.fixture
def lector():
    return crea_usuari("lector@example.com", adreca="C/ de la Muntanya 12, Barcelona")


@pytest.fixture
def client(lector):
    return client_de(lector)


@pytest.fixture
def biblioteca():
    return crea_biblioteca("biblioteca@example.com", "Biblioteca Montbau")


def crea_prestec(usuari, biblioteca, titol="Solitud", dies=10, data_devolucio=None):
    llibre = Llibre.objects.create(
        titol=titol, autor="Autora", isbn=f"978{Llibre.objects.count():010d}"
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
        data_devolucio=data_devolucio,
    )


@pytest.fixture
def prestecs(lector, biblioteca):
    return [
        crea_prestec(lector, biblioteca, "Solitud", dies=5),
        crea_prestec(lector, biblioteca, "La plaça del Diamant", dies=12),
    ]


def programa(client, prestecs, **dades):
    return client.post(
        URL, {"prestecs": [prestec.pk for prestec in prestecs], **dades}, format="json"
    )


class TestProgramar:
    def test_a_la_biblioteca(self, client, lector, biblioteca, prestecs):
        resposta = programa(client, prestecs, tipus="biblioteca", adreca_recollida="C/ Gran 3")

        assert resposta.status_code == 201
        devolucio = Devolucio.objects.get()
        assert resposta.json() == {
            "id": devolucio.pk,
            "estat": "programada",
            "tipus": "biblioteca",
            "biblioteca": {"id": biblioteca.pk, "nom": "Biblioteca Montbau"},
            "prestecs": [
                {
                    "id": prestec.pk,
                    "llibre": {
                        "id": prestec.llibre_id,
                        "titol": prestec.llibre.titol,
                        "autor": "Autora",
                        "portada": "",
                    },
                    "data_limit": prestec.data_limit.isoformat(),
                }
                for prestec in prestecs
            ],
            "adreca_recollida": "",
            "creada": resposta.json()["creada"],
        }
        assert devolucio.usuari == lector
        assert set(devolucio.prestecs.all()) == set(prestecs)

    def test_recollida_a_casa_amb_l_adreca_indicada(self, client, prestecs):
        resposta = programa(client, prestecs, tipus="domicili", adreca_recollida="  C/ Gran 3, Girona  ")

        assert resposta.status_code == 201
        assert resposta.json()["tipus"] == "domicili"
        assert resposta.json()["adreca_recollida"] == "C/ Gran 3, Girona"

    @pytest.mark.parametrize("adreca", [None, "", "   "])
    def test_recollida_a_casa_sense_adreca_fa_servir_la_del_perfil(self, client, prestecs, adreca):
        dades = {"tipus": "domicili"}
        if adreca is not None:
            dades["adreca_recollida"] = adreca

        resposta = programa(client, prestecs, **dades)

        assert resposta.json()["adreca_recollida"] == "C/ de la Muntanya 12, Barcelona"

    def test_els_prestecs_continuen_oberts(self, client, prestecs):
        programa(client, prestecs, tipus="biblioteca")

        assert Prestec.objects.filter(data_devolucio__isnull=True).count() == 2

    def test_es_pot_tornar_nomes_un_dels_llibres(self, client, prestecs):
        resposta = programa(client, prestecs[:1], tipus="biblioteca")

        assert resposta.status_code == 201
        assert [p["id"] for p in resposta.json()["prestecs"]] == [prestecs[0].pk]

    @pytest.mark.parametrize(
        ("tipus", "text"),
        [
            ("biblioteca", "Has programat la devolució. Porta els llibres a Biblioteca Montbau."),
            (
                "domicili",
                "Has programat la devolució. Un repartidor passarà a recollir els llibres per casa teva.",
            ),
        ],
    )
    def test_l_usuari_rep_una_notificacio(self, client, lector, prestecs, tipus, text):
        programa(client, prestecs, tipus=tipus)

        notificacio = Notificacio.objects.get(usuari=lector)
        assert notificacio.text == text
        assert notificacio.devolucio == Devolucio.objects.get()
        assert notificacio.comanda is None

    def test_la_notificacio_surt_a_la_llista_amb_la_devolucio(self, client, prestecs):
        programa(client, prestecs, tipus="biblioteca")

        [notificacio] = client.get("/api/prestecs/notificacions/").json()
        assert notificacio["comanda"] is None
        assert notificacio["devolucio"] == Devolucio.objects.get().pk


class TestErrorsDeLaPeticio:
    @pytest.mark.parametrize(
        ("cos", "error"),
        [
            ({"tipus": "biblioteca"}, {"prestecs": ["Aquest camp és obligatori."]}),
            ({"prestecs": [], "tipus": "biblioteca"}, {"prestecs": ["Tria almenys un llibre per tornar."]}),
            ({"prestecs": "1", "tipus": "biblioteca"}, {"prestecs": ["Algun dels préstecs no existeix."]}),
            ({"prestecs": [True], "tipus": "biblioteca"}, {"prestecs": ["Algun dels préstecs no existeix."]}),
            ({"prestecs": [999999], "tipus": "biblioteca"}, {"prestecs": ["Algun dels préstecs no existeix."]}),
            ({"prestecs": [1]}, {"tipus": ["Aquest camp és obligatori."]}),
            (
                {"prestecs": [1], "tipus": "correu"},
                {"tipus": ["Tria portar els llibres a la biblioteca o la recollida a casa."]},
            ),
        ],
        ids=[
            "sense-prestecs",
            "llista-buida",
            "no-es-una-llista",
            "booleà",
            "inexistent",
            "sense-tipus",
            "tipus-invalid",
        ],
    )
    def test_dades_invalides(self, client, prestecs, cos, error):
        resposta = client.post(URL, cos, format="json")

        assert resposta.status_code == 400
        for camp, missatges in error.items():
            assert resposta.json()[camp] == missatges
        assert not Devolucio.objects.exists()

    def test_un_prestec_repetit(self, client, prestecs):
        resposta = client.post(
            URL, {"prestecs": [prestecs[0].pk, prestecs[0].pk], "tipus": "biblioteca"}, format="json"
        )

        assert resposta.json() == {
            "prestecs": ["Un llibre no pot sortir dues vegades a la mateixa devolució."]
        }

    def test_un_prestec_d_un_altre_usuari_no_existeix(self, client, biblioteca):
        altre = crea_usuari("altre@example.com")

        resposta = programa(client, [crea_prestec(altre, biblioteca)], tipus="biblioteca")

        assert resposta.status_code == 400
        assert resposta.json() == {"prestecs": ["Algun dels préstecs no existeix."]}

    def test_un_prestec_ja_retornat_no_existeix(self, client, lector, biblioteca):
        retornat = crea_prestec(lector, biblioteca, data_devolucio=timezone.localdate())

        resposta = programa(client, [retornat], tipus="biblioteca")

        assert resposta.json() == {"prestecs": ["Algun dels préstecs no existeix."]}

    def test_llibres_de_biblioteques_diferents(self, client, lector, prestecs):
        altra = crea_biblioteca("altra@example.com", "Biblioteca Sant Pau")

        resposta = programa(client, [prestecs[0], crea_prestec(lector, altra)], tipus="biblioteca")

        assert resposta.status_code == 400
        assert resposta.json() == {
            "prestecs": ["Tots els llibres d'una devolució han de ser de la mateixa biblioteca."]
        }

    def test_a_casa_sense_cap_adreca(self, biblioteca):
        sense_adreca = crea_usuari("sense@example.com", adreca="")
        prestec = crea_prestec(sense_adreca, biblioteca)

        resposta = programa(client_de(sense_adreca), [prestec], tipus="domicili")

        assert resposta.status_code == 400
        assert resposta.json() == {
            "adreca_recollida": ["Indica l'adreça on s'han de recollir els llibres."]
        }

    def test_un_llibre_amb_la_devolucio_ja_programada(self, client, prestecs):
        programa(client, prestecs[:1], tipus="biblioteca")

        resposta = programa(client, prestecs, tipus="domicili")

        assert resposta.status_code == 400
        assert resposta.json() == {
            "prestecs": ["Algun dels llibres ja té la devolució programada."],
            "ja_programats": [prestecs[0].pk],
        }
        assert Devolucio.objects.count() == 1

    def test_despres_de_cancel_lar_es_pot_tornar_a_programar(self, client, prestecs):
        primera = programa(client, prestecs, tipus="biblioteca").json()
        client.post(url_cancellar(primera["id"]))

        resposta = programa(client, prestecs, tipus="domicili")

        assert resposta.status_code == 201


class TestCancellar:
    def test_cancel_la_una_devolucio_programada(self, client, lector, prestecs):
        devolucio = programa(client, prestecs, tipus="biblioteca").json()

        resposta = client.post(url_cancellar(devolucio["id"]))

        assert resposta.status_code == 200
        assert resposta.json()["estat"] == "cancellada"
        assert Devolucio.objects.get().estat == Devolucio.Estat.CANCELLADA
        assert Notificacio.objects.filter(usuari=lector).first().text == "Has cancel·lat la devolució."
        assert Prestec.objects.filter(data_devolucio__isnull=True).count() == 2

    def test_una_devolucio_ja_cancel_lada(self, client, prestecs):
        devolucio = programa(client, prestecs, tipus="biblioteca").json()
        client.post(url_cancellar(devolucio["id"]))

        resposta = client.post(url_cancellar(devolucio["id"]))

        assert resposta.status_code == 409
        assert resposta.json() == {"detail": "Aquesta devolució ja està cancel·lada."}

    @pytest.mark.parametrize("estat", [Devolucio.Estat.RECOLLIDA, Devolucio.Estat.REBUDA])
    def test_si_ja_s_han_recollit_no_es_pot_cancel_lar(self, client, prestecs, estat):
        devolucio = programa(client, prestecs, tipus="domicili").json()
        Devolucio.objects.filter(pk=devolucio["id"]).update(estat=estat)

        resposta = client.post(url_cancellar(devolucio["id"]))

        assert resposta.status_code == 409
        assert resposta.json() == {
            "detail": "Els llibres ja s'han recollit i la devolució no es pot cancel·lar."
        }

    def test_la_devolucio_d_un_altre_usuari_rep_404(self, client, prestecs):
        devolucio = programa(client, prestecs, tipus="biblioteca").json()

        resposta = client_de(crea_usuari("altre@example.com")).post(url_cancellar(devolucio["id"]))

        assert resposta.status_code == 404
        assert Devolucio.objects.get().estat == Devolucio.Estat.PROGRAMADA


class TestLlistes:
    def test_llista_les_devolucions_de_l_usuari(self, client, lector, biblioteca, prestecs):
        primera = programa(client, prestecs[:1], tipus="biblioteca").json()
        segona = programa(client, prestecs[1:], tipus="domicili").json()
        altre = crea_usuari("altre@example.com")
        programa(client_de(altre), [crea_prestec(altre, biblioteca)], tipus="biblioteca")

        resposta = client.get(URL)

        assert resposta.status_code == 200
        assert [d["id"] for d in resposta.json()] == [segona["id"], primera["id"]]

    def test_els_meus_prestecs_diuen_quina_devolucio_tenen(self, client, prestecs):
        devolucio = programa(client, prestecs[:1], tipus="domicili").json()

        resposta = client.get(URL_PRESTECS).json()

        assert resposta[0]["devolucio"] == {"id": devolucio["id"], "tipus": "domicili", "estat": "programada"}
        assert resposta[1]["devolucio"] is None

    def test_una_devolucio_cancel_lada_no_surt_al_prestec(self, client, prestecs):
        devolucio = programa(client, prestecs[:1], tipus="biblioteca").json()
        client.post(url_cancellar(devolucio["id"]))

        assert client.get(URL_PRESTECS).json()[0]["devolucio"] is None


class TestPermisos:
    @pytest.mark.parametrize("metode,url", [("get", URL), ("post", URL), ("post", url_cancellar(1))])
    def test_sense_autenticacio_rep_401(self, metode, url):
        assert getattr(APIClient(), metode)(url).status_code == 401

    @pytest.mark.parametrize("rol", [Usuari.Role.BIBLIOTECA, Usuari.Role.REPARTIDOR])
    def test_nomes_un_lector_pot_programar(self, prestecs, rol):
        client = client_de(crea_usuari(f"altre-{rol}@example.com", rol))

        assert client.get(URL).status_code == 403
        assert programa(client, prestecs, tipus="biblioteca").status_code == 403
