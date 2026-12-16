"""Tests de l'esborrat del compte, `POST /api/auth/me/esborrar/` (US31-T3).

Casos de `docs/casos-prova-us31.md` (CP-US31-08 a CP-US31-13): un usuari lector
esborra el compte amb la contrasenya; el compte s'anonimitza i es desactiva, es
conserven les comandes i els préstecs passats sense dades personals, i no es pot
esborrar amb préstecs o comandes en curs.
"""

import threading
from datetime import date, timedelta

import pytest
from django.db import connection
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from cataleg.models import ExemplarBiblioteca, Llibre, LlistaEspera, Valoracio
from prestecs.models import Comanda, Devolucio, LiniaComanda, Notificacio, Prestec
from usuaris.esborrat import AMB_COMANDES, AMB_PRESTECS, NOM_ESBORRAT
from usuaris.models import Adreca, Biblioteca, Usuari

URL = "/api/auth/me/esborrar/"
CONTRASENYA = "Llibres-de-tardor-24"
SENSE_PERMISOS = "No té permisos per realitzar aquesta acció."
CREDENCIALS_INCORRECTES = "El correu o la contrasenya no són correctes."


def crea_usuari(correu="laia@example.com", rol=Usuari.Role.USUARI, carnet="1234567890"):
    return Usuari.objects.create_user(
        email=correu,
        password=CONTRASENYA,
        name="Laia Vidal",
        address="C/ de la Muntanya 12, Barcelona",
        library_card_number=carnet,
        role=rol,
    )


def crea_biblioteca(correu="biblioteca@example.com"):
    usuari = crea_usuari(correu, Usuari.Role.BIBLIOTECA, carnet=correu)
    Biblioteca.objects.create(usuari=usuari, nom="Biblioteca Montbau")
    Usuari.objects.filter(pk=usuari.pk).update(is_active=True)
    usuari.refresh_from_db()
    return usuari


def crea_llibre(isbn="9788475882574"):
    return Llibre.objects.create(titol="Solitud", autor="Víctor Català", isbn=isbn)


def crea_comanda(usuari, biblioteca, estat=Comanda.Estat.LLIURADA, isbn="9788475882574"):
    llibre = crea_llibre(isbn)
    ExemplarBiblioteca.objects.create(llibre=llibre, biblioteca=biblioteca, quantitat=1)
    comanda = Comanda.objects.create(
        usuari=usuari,
        biblioteca=biblioteca,
        estat=estat,
        adreca_lliurament="C/ de la Muntanya 12, Barcelona",
        latitud_lliurament="41.400000",
        longitud_lliurament="2.150000",
    )
    linia = LiniaComanda.objects.create(comanda=comanda, llibre=llibre)
    return comanda, linia


def crea_prestec(usuari, biblioteca, tornat=False, isbn="9788475882574"):
    comanda, linia = crea_comanda(usuari, biblioteca, isbn=isbn)
    avui = date.today()
    return Prestec.objects.create(
        linia=linia,
        usuari=usuari,
        llibre=linia.llibre,
        biblioteca=biblioteca,
        data_inici=avui - timedelta(days=10),
        data_limit=avui + timedelta(days=20),
        data_devolucio=avui if tornat else None,
    )


def client_de(usuari):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {AccessToken.for_user(usuari)}")
    return client


def esborra(usuari, contrasenya=CONTRASENYA, client=None):
    client = client or client_de(usuari)
    return client.post(URL, {"contrasenya": contrasenya}, format="json")


@pytest.fixture
def usuari(db):
    return crea_usuari()


@pytest.fixture
def biblioteca(db):
    return crea_biblioteca()


class TestEsborrarElCompte:
    def test_retorna_204_i_desactiva_el_compte(self, usuari):
        resposta = esborra(usuari)

        assert resposta.status_code == status.HTTP_204_NO_CONTENT
        usuari.refresh_from_db()
        assert usuari.is_active is False
        assert not usuari.has_usable_password()

    def test_treu_les_dades_personals(self, usuari):
        esborra(usuari)

        usuari.refresh_from_db()
        assert usuari.name == NOM_ESBORRAT
        assert usuari.address == ""
        assert usuari.email == f"esborrat-{usuari.pk}@esborrat.invalid"
        assert usuari.library_card_number == f"esborrat-{usuari.pk}"
        assert "laia" not in usuari.email
        assert usuari.library_card_number != "1234567890"

    def test_esborra_les_adreces_i_la_llista_d_espera(self, usuari):
        Adreca.objects.create(
            usuari=usuari, municipi="Barcelona", carrer="C/ Major 1", pis="2n", codi_postal="08001"
        )
        LlistaEspera.objects.create(usuari=usuari, llibre=crea_llibre())

        esborra(usuari)

        assert not Adreca.objects.filter(usuari=usuari).exists()
        assert not LlistaEspera.objects.filter(usuari=usuari).exists()

    def test_no_toca_les_dades_d_altres_usuaris(self, usuari):
        altre = crea_usuari("pere@example.com", carnet="0987654321")
        Adreca.objects.create(
            usuari=altre, municipi="Girona", carrer="C/ Nou 3", pis="1r", codi_postal="17001"
        )

        esborra(usuari)

        altre.refresh_from_db()
        assert altre.is_active is True
        assert altre.email == "pere@example.com"
        assert Adreca.objects.filter(usuari=altre).count() == 1

    def test_el_token_antic_ja_no_serveix(self, usuari):
        client = client_de(usuari)
        esborra(usuari, client=client)

        resposta = client.get("/api/auth/me/")

        assert resposta.status_code == status.HTTP_401_UNAUTHORIZED
        assert resposta.data["code"] == "user_inactive"

    def test_el_token_de_refresc_ja_no_serveix(self, usuari):
        refresh = RefreshToken.for_user(usuari)
        esborra(usuari)

        resposta = APIClient().post("/api/auth/refresh/", {"refresh": str(refresh)}, format="json")

        assert resposta.status_code == status.HTTP_401_UNAUTHORIZED

    def test_ja_no_pot_iniciar_sessio(self, usuari):
        esborra(usuari)

        resposta = APIClient().post(
            "/api/auth/login/",
            {"correu": "laia@example.com", "contrasenya": CONTRASENYA},
            format="json",
        )

        assert resposta.status_code == status.HTTP_401_UNAUTHORIZED
        assert resposta.data["detail"] == CREDENCIALS_INCORRECTES

    def test_el_correu_i_el_carnet_queden_lliures_per_a_un_registre_nou(self, usuari):
        esborra(usuari)

        resposta = APIClient().post(
            "/api/auth/register/",
            {
                "nom": "Laia Vidal",
                "correu": "laia@example.com",
                "adreca": "C/ Nou 3",
                "num_carnet": "1234567890",
                "contrasenya": "una-contrasenya-segura",
            },
            format="json",
        )

        assert resposta.status_code == status.HTTP_201_CREATED
        assert resposta.data["id"] != usuari.pk

    def test_dos_comptes_esborrats_no_xoquen(self, usuari):
        altre = crea_usuari("pere@example.com", carnet="0987654321")

        assert esborra(usuari).status_code == status.HTTP_204_NO_CONTENT
        assert esborra(altre).status_code == status.HTTP_204_NO_CONTENT


class TestHistorialConservat:
    def test_les_comandes_i_els_prestecs_passats_es_conserven(self, usuari, biblioteca):
        comanda, _ = crea_comanda(usuari, biblioteca, isbn="9788400000001")
        prestec = crea_prestec(usuari, biblioteca, tornat=True)

        esborra(usuari)

        comanda.refresh_from_db()
        prestec.refresh_from_db()
        assert comanda.usuari_id == usuari.pk
        assert comanda.estat == Comanda.Estat.LLIURADA
        assert comanda.biblioteca_id == biblioteca.pk
        assert prestec.usuari_id == usuari.pk
        assert prestec.data_devolucio == date.today()

    def test_les_comandes_passades_perden_l_adreca_de_lliurament(self, usuari, biblioteca):
        comanda, _ = crea_comanda(usuari, biblioteca)

        esborra(usuari)

        comanda.refresh_from_db()
        assert comanda.adreca_lliurament == ""
        assert comanda.latitud_lliurament is None
        assert comanda.longitud_lliurament is None

    def test_les_devolucions_passades_perden_l_adreca_de_recollida(self, usuari, biblioteca):
        prestec = crea_prestec(usuari, biblioteca, tornat=True)
        devolucio = Devolucio.objects.create(
            usuari=usuari,
            biblioteca=biblioteca,
            tipus=Devolucio.Tipus.DOMICILI,
            estat=Devolucio.Estat.REBUDA,
            adreca_recollida="C/ de la Muntanya 12, Barcelona",
            latitud_recollida="41.400000",
            longitud_recollida="2.150000",
        )
        devolucio.prestecs.add(prestec)

        esborra(usuari)

        devolucio.refresh_from_db()
        assert devolucio.adreca_recollida == ""
        assert devolucio.latitud_recollida is None
        assert devolucio.longitud_recollida is None
        assert list(devolucio.prestecs.all()) == [prestec]

    def test_la_biblioteca_no_veu_cap_dada_personal_a_les_comandes(self, usuari, biblioteca):
        crea_comanda(usuari, biblioteca, estat=Comanda.Estat.CANCELLADA)

        esborra(usuari)

        comanda = Comanda.objects.select_related("usuari").get(usuari=usuari)
        text = " ".join(
            str(valor)
            for valor in (
                comanda.usuari.name,
                comanda.usuari.email,
                comanda.usuari.address,
                comanda.usuari.library_card_number,
                comanda.adreca_lliurament,
            )
        )
        assert "Laia" not in text
        assert "laia@example.com" not in text
        assert "Muntanya" not in text
        assert "1234567890" not in text

    def test_es_conserven_les_valoracions_i_les_notificacions(self, usuari, biblioteca):
        comanda, linia = crea_comanda(usuari, biblioteca)
        Valoracio.objects.create(usuari=usuari, llibre=linia.llibre, puntuacio=4)
        Notificacio.objects.create(usuari=usuari, comanda=comanda, text="La comanda ja és a casa.")

        esborra(usuari)

        assert Valoracio.objects.filter(usuari=usuari, puntuacio=4).exists()
        assert Notificacio.objects.filter(usuari=usuari).count() == 1


class TestNoEsPotEsborrar:
    def test_amb_un_prestec_sense_tornar(self, usuari, biblioteca):
        crea_prestec(usuari, biblioteca)

        resposta = esborra(usuari)

        assert resposta.status_code == status.HTTP_409_CONFLICT
        assert resposta.data == {"detail": AMB_PRESTECS}

    def test_amb_una_devolucio_programada_pero_no_rebuda(self, usuari, biblioteca):
        prestec = crea_prestec(usuari, biblioteca)
        devolucio = Devolucio.objects.create(
            usuari=usuari, biblioteca=biblioteca, tipus=Devolucio.Tipus.BIBLIOTECA
        )
        devolucio.prestecs.add(prestec)

        resposta = esborra(usuari)

        assert resposta.status_code == status.HTTP_409_CONFLICT
        assert resposta.data == {"detail": AMB_PRESTECS}

    @pytest.mark.parametrize(
        "estat", [Comanda.Estat.REBUDA, Comanda.Estat.PREPARADA, Comanda.Estat.EN_CAMI]
    )
    def test_amb_una_comanda_en_curs(self, usuari, biblioteca, estat):
        crea_comanda(usuari, biblioteca, estat=estat)

        resposta = esborra(usuari)

        assert resposta.status_code == status.HTTP_409_CONFLICT
        assert resposta.data == {"detail": AMB_COMANDES}

    def test_si_no_es_pot_no_canvia_res(self, usuari, biblioteca):
        comanda, _ = crea_comanda(usuari, biblioteca, estat=Comanda.Estat.EN_CAMI)
        Adreca.objects.create(
            usuari=usuari, municipi="Barcelona", carrer="C/ Major 1", pis="2n", codi_postal="08001"
        )
        client = client_de(usuari)

        esborra(usuari, client=client)

        usuari.refresh_from_db()
        comanda.refresh_from_db()
        assert usuari.is_active is True
        assert usuari.email == "laia@example.com"
        assert usuari.check_password(CONTRASENYA)
        assert Adreca.objects.filter(usuari=usuari).count() == 1
        assert comanda.adreca_lliurament != ""
        assert client.get("/api/auth/me/").status_code == status.HTTP_200_OK

    @pytest.mark.parametrize("estat", [Comanda.Estat.LLIURADA, Comanda.Estat.CANCELLADA])
    def test_les_comandes_acabades_i_els_prestecs_tornats_no_ho_impedeixen(
        self, usuari, biblioteca, estat
    ):
        crea_comanda(usuari, biblioteca, estat=estat, isbn="9788400000001")
        crea_prestec(usuari, biblioteca, tornat=True)

        resposta = esborra(usuari)

        assert resposta.status_code == status.HTTP_204_NO_CONTENT

    def test_es_comprova_la_contrasenya_abans_que_els_prestecs(self, usuari, biblioteca):
        crea_prestec(usuari, biblioteca)

        resposta = esborra(usuari, contrasenya="no-es-la-meva")

        assert resposta.status_code == status.HTTP_400_BAD_REQUEST


class TestContrasenya:
    def test_una_contrasenya_incorrecta_no_esborra_el_compte(self, usuari):
        resposta = esborra(usuari, contrasenya="no-es-la-meva")

        assert resposta.status_code == status.HTTP_400_BAD_REQUEST
        assert resposta.data == {"contrasenya": ["La contrasenya no és correcta."]}
        usuari.refresh_from_db()
        assert usuari.is_active is True
        assert usuari.name == "Laia Vidal"

    @pytest.mark.parametrize("cos", [{}, {"contrasenya": ""}])
    def test_la_contrasenya_es_obligatoria(self, usuari, cos):
        resposta = client_de(usuari).post(URL, cos, format="json")

        assert resposta.status_code == status.HTTP_400_BAD_REQUEST
        assert resposta.data == {"contrasenya": ["Aquest camp és obligatori."]}
        usuari.refresh_from_db()
        assert usuari.is_active is True

    def test_la_contrasenya_no_es_retalla(self, usuari):
        resposta = esborra(usuari, contrasenya=f" {CONTRASENYA} ")

        assert resposta.status_code == status.HTTP_400_BAD_REQUEST


class TestPermisos:
    @pytest.mark.parametrize("rol", [Usuari.Role.BIBLIOTECA, Usuari.Role.REPARTIDOR])
    def test_les_biblioteques_i_els_repartidors_no_poden_esborrar_el_compte(self, db, rol):
        compte = crea_usuari(rol=rol)

        resposta = esborra(compte)

        assert resposta.status_code == status.HTTP_403_FORBIDDEN
        assert resposta.data == {"detail": SENSE_PERMISOS}
        compte.refresh_from_db()
        assert compte.is_active is True
        assert compte.name == "Laia Vidal"

    def test_sense_token_retorna_401(self, usuari):
        resposta = APIClient().post(URL, {"contrasenya": CONTRASENYA}, format="json")

        assert resposta.status_code == status.HTTP_401_UNAUTHORIZED
        assert resposta.data == {"detail": "Credencials d'autenticació no disponibles."}
        usuari.refresh_from_db()
        assert usuari.is_active is True

    def test_un_token_invalid_retorna_401(self, usuari):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION="Bearer no-es-un-token")

        resposta = client.post(URL, {"contrasenya": CONTRASENYA}, format="json")

        assert resposta.status_code == status.HTTP_401_UNAUTHORIZED
        assert resposta.data["code"] == "token_not_valid"

    def test_un_token_caducat_retorna_401(self, usuari):
        token = AccessToken.for_user(usuari)
        token.set_exp(lifetime=-timedelta(seconds=1))
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

        resposta = client.post(URL, {"contrasenya": CONTRASENYA}, format="json")

        assert resposta.status_code == status.HTTP_401_UNAUTHORIZED

    def test_un_compte_ja_esborrat_no_es_pot_tornar_a_esborrar(self, usuari):
        client = client_de(usuari)
        esborra(usuari, client=client)

        resposta = esborra(usuari, client=client)

        assert resposta.status_code == status.HTTP_401_UNAUTHORIZED

    @pytest.mark.parametrize("metode", ["get", "put", "patch", "delete"])
    def test_nomes_s_admet_post(self, usuari, metode):
        resposta = getattr(client_de(usuari), metode)(URL)

        assert resposta.status_code == status.HTTP_405_METHOD_NOT_ALLOWED


@pytest.mark.django_db(transaction=True)
def test_dues_peticions_alhora_esborren_el_compte_una_sola_vegada():
    usuari = crea_usuari()
    clients = [client_de(usuari), client_de(usuari)]
    barrera = threading.Barrier(2)
    respostes = []

    def demana(client):
        try:
            barrera.wait()
            respostes.append(esborra(usuari, client=client))
        finally:
            connection.close()

    fils = [threading.Thread(target=demana, args=(client,)) for client in clients]
    for fil in fils:
        fil.start()
    for fil in fils:
        fil.join()

    codis = sorted(resposta.status_code for resposta in respostes)
    assert status.HTTP_204_NO_CONTENT in codis
    assert all(
        codi in (status.HTTP_204_NO_CONTENT, status.HTTP_401_UNAUTHORIZED) for codi in codis
    )
    usuari.refresh_from_db()
    assert usuari.is_active is False
    assert usuari.email == f"esborrat-{usuari.pk}@esborrat.invalid"
