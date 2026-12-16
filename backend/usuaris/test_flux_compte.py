"""Flux complet del compte per l'API i operacions alhora (US31-T4).

Cada tasca de la US31 ja té els seus tests (`test_editar_perfil.py`,
`test_canvi_contrasenya.py` i `test_esborrar_compte.py`). Aquí se segueix el camí
sencer d'un usuari només amb crides a l'API, de registrar-se fins a esborrar el
compte, i es comproven les peticions del compte que arriben alhora.
"""

import threading
from datetime import date, timedelta

import pytest
from django.db import connection
from rest_framework import status
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.test import APIClient

from cataleg.models import ExemplarBiblioteca, Llibre
from prestecs.models import Comanda, LiniaComanda, Prestec
from usuaris.esborrat import AMB_COMANDES, AMB_PRESTECS
from usuaris.models import Biblioteca, Usuari

URL_REGISTRE = "/api/auth/register/"
URL_LOGIN = "/api/auth/login/"
URL_ME = "/api/auth/me/"
URL_CONTRASENYA = "/api/auth/contrasenya/"
URL_ESBORRAR = "/api/auth/me/esborrar/"
CONTRASENYA = "una-contrasenya-segura"
NOVA = "una-altra-clau-ben-llarga"
CREDENCIALS_INCORRECTES = "El correu o la contrasenya no són correctes."
DADES_REGISTRE = {
    "nom": "Laia Vidal",
    "correu": "laia@example.com",
    "adreca": "C/ de la Muntanya 12, Barcelona",
    "num_carnet": "1234567890",
    "contrasenya": CONTRASENYA,
}


def registra(**camps):
    return APIClient().post(URL_REGISTRE, DADES_REGISTRE | camps, format="json")


def inicia_sessio(correu="laia@example.com", contrasenya=CONTRASENYA):
    return APIClient().post(URL_LOGIN, {"correu": correu, "contrasenya": contrasenya}, format="json")


def sessio(correu="laia@example.com", contrasenya=CONTRASENYA):
    resposta = inicia_sessio(correu, contrasenya)
    assert resposta.status_code == status.HTTP_200_OK, resposta.data
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {resposta.data['access']}")
    return client


def crea_biblioteca():
    usuari = Usuari.objects.create_user(
        email="biblioteca@example.com",
        password=CONTRASENYA,
        name="Biblioteca Montbau",
        address="C/ Major 1",
        library_card_number="biblioteca-1",
        role=Usuari.Role.BIBLIOTECA,
    )
    Biblioteca.objects.create(usuari=usuari, nom="Biblioteca Montbau")
    Usuari.objects.filter(pk=usuari.pk).update(is_active=True)
    usuari.refresh_from_db()
    return usuari


def crea_prestec(usuari, biblioteca, isbn="9788475882574"):
    llibre = Llibre.objects.create(titol="Solitud", autor="Víctor Català", isbn=isbn)
    ExemplarBiblioteca.objects.create(llibre=llibre, biblioteca=biblioteca, quantitat=0)
    comanda = Comanda.objects.create(
        usuari=usuari,
        biblioteca=biblioteca,
        estat=Comanda.Estat.LLIURADA,
        adreca_lliurament="C/ de la Muntanya 12, Barcelona",
    )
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


def en_paral_lel(*funcions):
    """Executa les funcions alhora, cadascuna en un fil amb la seva connexió."""
    barrera = threading.Barrier(len(funcions))
    resultats = [None] * len(funcions)

    def executa(index, funcio):
        try:
            barrera.wait()
            resultats[index] = funcio()
        finally:
            connection.close()

    fils = [threading.Thread(target=executa, args=(i, f)) for i, f in enumerate(funcions)]
    for fil in fils:
        fil.start()
    for fil in fils:
        fil.join()
    return resultats


@pytest.mark.django_db
class TestFluxComplet:
    def test_registre_perfil_contrasenya_i_esborrat(self):
        assert registra().status_code == status.HTTP_201_CREATED
        client = sessio()

        perfil = client.get(URL_ME)
        assert perfil.data["nom"] == "Laia Vidal"
        assert perfil.data["adreca"] == "C/ de la Muntanya 12, Barcelona"
        assert perfil.data["num_carnet"] == "1234567890"

        editat = client.patch(
            URL_ME, {"nom": "Laia Vidal Puig", "adreca": "C/ Nou 3, Girona"}, format="json"
        )
        assert editat.status_code == status.HTTP_200_OK
        assert client.get(URL_ME).data["nom"] == "Laia Vidal Puig"

        canvi = client.post(
            URL_CONTRASENYA,
            {"contrasenya_actual": CONTRASENYA, "contrasenya_nova": NOVA},
            format="json",
        )
        assert canvi.status_code == status.HTTP_200_OK
        assert inicia_sessio(contrasenya=CONTRASENYA).status_code == status.HTTP_401_UNAUTHORIZED
        client = sessio(contrasenya=NOVA)

        assert client.post(URL_ESBORRAR, {"contrasenya": CONTRASENYA}, format="json").status_code == (
            status.HTTP_400_BAD_REQUEST
        )
        esborrat = client.post(URL_ESBORRAR, {"contrasenya": NOVA}, format="json")
        assert esborrat.status_code == status.HTTP_204_NO_CONTENT

        assert client.get(URL_ME).status_code == status.HTTP_401_UNAUTHORIZED
        resposta = inicia_sessio(contrasenya=NOVA)
        assert resposta.status_code == status.HTTP_401_UNAUTHORIZED
        assert resposta.data["detail"] == CREDENCIALS_INCORRECTES

        # El correu i el carnet tornen a estar lliures.
        assert registra().status_code == status.HTTP_201_CREATED
        nou = sessio().get(URL_ME)
        assert nou.data["nom"] == "Laia Vidal"
        assert nou.data["num_carnet"] == "1234567890"
        assert Usuari.objects.filter(email="laia@example.com").count() == 1

    def test_amb_un_prestec_no_pot_esborrar_el_compte_fins_que_el_torna(self):
        registra()
        usuari = Usuari.objects.get(email="laia@example.com")
        prestec = crea_prestec(usuari, crea_biblioteca())
        client = sessio()

        bloquejat = client.post(URL_ESBORRAR, {"contrasenya": CONTRASENYA}, format="json")
        assert bloquejat.status_code == status.HTTP_409_CONFLICT
        assert bloquejat.data == {"detail": AMB_PRESTECS}
        assert client.get(URL_ME).status_code == status.HTTP_200_OK

        prestec.data_devolucio = date.today()
        prestec.save(update_fields=["data_devolucio"])

        assert client.post(URL_ESBORRAR, {"contrasenya": CONTRASENYA}, format="json").status_code == (
            status.HTTP_204_NO_CONTENT
        )
        prestec.refresh_from_db()
        assert prestec.usuari_id == usuari.pk
        assert prestec.linia.comanda.adreca_lliurament == ""

    def test_amb_una_comanda_en_cami_no_pot_esborrar_el_compte(self):
        registra()
        usuari = Usuari.objects.get(email="laia@example.com")
        comanda = Comanda.objects.create(
            usuari=usuari, biblioteca=crea_biblioteca(), estat=Comanda.Estat.EN_CAMI
        )
        client = sessio()

        resposta = client.post(URL_ESBORRAR, {"contrasenya": CONTRASENYA}, format="json")

        assert resposta.status_code == status.HTTP_409_CONFLICT
        assert resposta.data == {"detail": AMB_COMANDES}
        comanda.estat = Comanda.Estat.LLIURADA
        comanda.save(update_fields=["estat"])
        assert client.post(URL_ESBORRAR, {"contrasenya": CONTRASENYA}, format="json").status_code == (
            status.HTTP_204_NO_CONTENT
        )

    def test_una_biblioteca_nomes_pot_canviar_la_contrasenya(self):
        crea_biblioteca()
        client = sessio("biblioteca@example.com")

        dades = client.get(URL_ME)
        assert set(dades.data) == {"id", "nom", "correu", "rol"}
        assert client.patch(URL_ME, {"nom": "Una altra"}, format="json").status_code == (
            status.HTTP_403_FORBIDDEN
        )
        assert client.post(URL_ESBORRAR, {"contrasenya": CONTRASENYA}, format="json").status_code == (
            status.HTTP_403_FORBIDDEN
        )
        canvi = client.post(
            URL_CONTRASENYA,
            {"contrasenya_actual": CONTRASENYA, "contrasenya_nova": NOVA},
            format="json",
        )
        assert canvi.status_code == status.HTTP_200_OK
        assert inicia_sessio("biblioteca@example.com", NOVA).status_code == status.HTTP_200_OK

    def test_un_usuari_amb_el_carnet_canviat_l_allibera_per_a_un_altre(self):
        registra()
        sessio().patch(URL_ME, {"num_carnet": "1111111111"}, format="json")

        resposta = registra(correu="pere@example.com", nom="Pere Vila")

        assert resposta.status_code == status.HTTP_201_CREATED
        assert resposta.data["num_carnet"] == "1234567890"


@pytest.mark.django_db(transaction=True)
class TestOperacionsAlhora:
    def test_editar_el_perfil_mentre_s_esborra_no_recupera_les_dades(self):
        registra()
        editor = sessio()
        esborrador = sessio()

        resultats = en_paral_lel(
            lambda: editor.patch(
                URL_ME, {"nom": "Laia Vidal Puig", "adreca": "C/ Nou 3"}, format="json"
            ),
            lambda: esborrador.post(URL_ESBORRAR, {"contrasenya": CONTRASENYA}, format="json"),
        )

        assert resultats[0].status_code in (status.HTTP_200_OK, status.HTTP_401_UNAUTHORIZED)
        assert resultats[1].status_code == status.HTTP_204_NO_CONTENT
        usuari = Usuari.objects.get()
        assert usuari.is_active is False
        assert usuari.email == f"esborrat-{usuari.pk}@esborrat.invalid"
        assert usuari.name == "Compte esborrat"
        assert usuari.address == ""
        assert not usuari.has_usable_password()

    def test_canviar_la_contrasenya_mentre_s_esborra_no_la_torna_a_activar(self):
        registra()
        canviador = sessio()
        esborrador = sessio()

        resultats = en_paral_lel(
            lambda: canviador.post(
                URL_CONTRASENYA,
                {"contrasenya_actual": CONTRASENYA, "contrasenya_nova": NOVA},
                format="json",
            ),
            lambda: esborrador.post(URL_ESBORRAR, {"contrasenya": CONTRASENYA}, format="json"),
        )

        assert resultats[0].status_code in (status.HTTP_200_OK, status.HTTP_401_UNAUTHORIZED)
        assert resultats[1].status_code in (status.HTTP_204_NO_CONTENT, status.HTTP_400_BAD_REQUEST)
        usuari = Usuari.objects.get()
        if resultats[1].status_code == status.HTTP_204_NO_CONTENT:
            # L'esborrat ha guanyat o ha arribat abans: el compte queda esborrat del tot.
            assert usuari.is_active is False
            assert not usuari.has_usable_password()
        else:
            # El canvi ha arribat abans: la contrasenya de l'esborrat ja no és la bona.
            assert usuari.is_active is True
            assert usuari.check_password(NOVA)

    def test_dos_canvis_de_contrasenya_alhora_deixen_una_de_les_dues(self):
        registra()
        primer = sessio()
        segon = sessio()

        resultats = en_paral_lel(
            lambda: primer.post(
                URL_CONTRASENYA,
                {"contrasenya_actual": CONTRASENYA, "contrasenya_nova": NOVA},
                format="json",
            ),
            lambda: segon.post(
                URL_CONTRASENYA,
                {"contrasenya_actual": CONTRASENYA, "contrasenya_nova": "encara-una-altra-clau"},
                format="json",
            ),
        )

        assert all(r.status_code < 500 for r in resultats)
        usuari = Usuari.objects.get()
        assert usuari.check_password(NOVA) or usuari.check_password("encara-una-altra-clau")
        assert not usuari.check_password(CONTRASENYA)

    def test_dos_usuaris_que_es_canvien_al_mateix_carnet_alhora(self):
        registra()
        registra(correu="pere@example.com", nom="Pere Vila", num_carnet="0987654321")
        laia = sessio()
        pere = sessio("pere@example.com")

        resultats = en_paral_lel(
            lambda: laia.patch(URL_ME, {"num_carnet": "5555555555"}, format="json"),
            lambda: pere.patch(URL_ME, {"num_carnet": "5555555555"}, format="json"),
        )

        assert sorted(r.status_code for r in resultats) == [
            status.HTTP_200_OK,
            status.HTTP_400_BAD_REQUEST,
        ]
        assert Usuari.objects.filter(library_card_number="5555555555").count() == 1

    def test_un_registre_amb_el_carnet_que_un_usuari_s_esta_posant(self):
        registra()
        laia = sessio()

        resultats = en_paral_lel(
            lambda: laia.patch(URL_ME, {"num_carnet": "5555555555"}, format="json"),
            lambda: registra(correu="pere@example.com", nom="Pere Vila", num_carnet="5555555555"),
        )

        assert all(r.status_code < 500 for r in resultats)
        assert Usuari.objects.filter(library_card_number="5555555555").count() == 1


@pytest.mark.django_db
class TestPeticionsQueArribenDespresDEsborrar:
    """Una petició que ja havia llegit l'usuari abans que s'esborrés el compte.

    És el pitjor ordre de les operacions alhora: l'esborrat acaba primer i la
    petició del perfil o de la contrasenya desa després amb les dades d'abans.
    """

    def usuari_i_copia_antiga(self):
        registra()
        usuari = Usuari.objects.get(email="laia@example.com")
        return usuari, Usuari.objects.get(pk=usuari.pk)

    def test_editar_el_perfil_no_torna_a_activar_el_compte(self):
        from usuaris.esborrat import esborra_compte
        from usuaris.serializers import PerfilUsuariSerializer

        usuari, antic = self.usuari_i_copia_antiga()
        esborra_compte(usuari)

        serializer = PerfilUsuariSerializer(antic, data={"nom": "Laia Vidal Puig"}, partial=True)
        assert serializer.is_valid()
        with pytest.raises(AuthenticationFailed) as error:
            serializer.save()

        assert error.value.get_codes() == "user_inactive"

        usuari.refresh_from_db()
        assert usuari.is_active is False
        assert usuari.email == f"esborrat-{usuari.pk}@esborrat.invalid"
        assert usuari.name == "Compte esborrat"
        assert usuari.library_card_number == f"esborrat-{usuari.pk}"
        assert not usuari.has_usable_password()

    def test_canviar_la_contrasenya_no_en_torna_a_posar_una(self):
        from rest_framework.test import APIRequestFactory

        from usuaris.esborrat import esborra_compte
        from usuaris.serializers import CanviContrasenyaSerializer

        usuari, antic = self.usuari_i_copia_antiga()
        peticio = APIRequestFactory().post(URL_CONTRASENYA)
        peticio.user = antic
        serializer = CanviContrasenyaSerializer(
            data={"contrasenya_actual": CONTRASENYA, "contrasenya_nova": NOVA},
            context={"request": peticio},
        )
        assert serializer.is_valid()
        esborra_compte(usuari)

        with pytest.raises(AuthenticationFailed):
            serializer.save()

        usuari.refresh_from_db()
        assert usuari.is_active is False
        assert not usuari.has_usable_password()
