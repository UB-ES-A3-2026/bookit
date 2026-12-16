"""Vistes de l'API del mòdul usuaris."""

import binascii

from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.http import Http404
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode
from rest_framework import generics
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.status import (
    HTTP_200_OK,
    HTTP_201_CREATED,
    HTTP_204_NO_CONTENT,
    HTTP_400_BAD_REQUEST,
    HTTP_409_CONFLICT,
)
from rest_framework_simplejwt.tokens import RefreshToken

from cataleg.permisos import EsBibliotecaActiva
from prestecs.permisos import EsUsuariActiu
from usuaris.esborrat import CompteNoEsborrable, esborra_compte
from usuaris.models import Adreca, FranjaDisponibilitat, Usuari
from usuaris.permisos import EsRepartidorValidat, NomesUsuariModifica
from usuaris.serializers import (
    AdrecaSerializer,
    CAMP_OBLIGATORI,
    BibliotecaRegistreSerializer,
    CanviContrasenyaSerializer,
    EsborrarCompteSerializer,
    FranjaSerializer,
    FrangesSerializer,
    RepartidorRegistreSerializer,
    PerfilUsuariSerializer,
    UbicacioBibliotecaSerializer,
    UsuariActualSerializer,
    UsuariRegistreSerializer,
    ContrasenyaOblidadaSerializer,
    RestablirContrasenyaSerializer,
    enviar_correu_canvi_contrasenya,
    enviar_correu_verificacio,
    missatges_contrasenya,
)


MISSATGE_CONTRASENYA_OBLIDADA = (
    "Si el compte existeix i està actiu, rebràs un correu "
    "amb les instruccions per canviar la contrasenya."
)

ENLLAC_CONTRASENYA_INVALID = (
    "L'enllaç per canviar la contrasenya no és vàlid o ha caducat."
)


class RegistreView(generics.CreateAPIView):
    """Registra un usuari nou (US1). Contracte a `docs/api-registre.md`.

    Retorna 201 amb les dades de l'usuari creat (sense la contrasenya) i els tokens
    `access` i `refresh`, perquè quedi amb la sessió iniciada (US24), o 400 amb els
    errors agrupats per camp.
    """

    serializer_class = UsuariRegistreSerializer
    # Endpoint públic: qualsevol persona s'ha de poder registrar sense sessió.
    permission_classes = [AllowAny]
    # Sense autenticació: així una sessió oberta (p. ex. de l'admin)
    # no obliga a enviar el token CSRF.
    authentication_classes = []

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        usuari = serializer.save()
        # Els mateixos tokens que retorna l'inici de sessió. Només els rep el rol
        # usuari: els repartidors i les biblioteques s'han de validar abans d'entrar.
        refresc = RefreshToken.for_user(usuari)
        dades = {
            **serializer.data,
            "access": str(refresc.access_token),
            "refresh": str(refresc),
        }
        return Response(dades, status=HTTP_201_CREATED)


class UsuariActualView(generics.RetrieveUpdateAPIView):
    """Dades de l'usuari del token (US2) i edició del perfil (US31-T1).

    `GET` retorna 200 amb les dades de l'usuari. `PATCH` canvia el nom, l'adreça o
    el carnet d'un usuari lector i retorna 200 amb les dades noves; una biblioteca
    o un repartidor reben 403. Sense un token vàlid, 401. `PUT` no s'admet: el
    perfil s'edita camp a camp. Contracte a `docs/api-auth.md`.
    """

    permission_classes = [IsAuthenticated, NomesUsuariModifica]
    http_method_names = ["get", "patch", "head", "options"]

    def get_serializer_class(self):
        if self.request.method == "PATCH":
            return PerfilUsuariSerializer
        return UsuariActualSerializer

    def get_object(self):
        return self.request.user


class UbicacioBibliotecaView(generics.RetrieveUpdateAPIView):
    """Ubicació de la biblioteca autenticada. Contracte a `docs/api-compte.md`.

    `GET` retorna el nom, el carrer, el número i les coordenades. `PATCH` canvia
    el carrer o el número i torna a calcular les coordenades. Només per a una
    biblioteca activa: els altres rols reben 403 i sense token, 401.
    """

    permission_classes = [EsBibliotecaActiva]
    serializer_class = UbicacioBibliotecaSerializer
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        return self.request.user.biblioteca


class RegistreRepartidorView(generics.CreateAPIView):
    """Registra un repartidor nou (US1.1). Contracte a `docs/api-registre-repartidor.md`.

    Retorna 201 amb les dades del repartidor i l'estat del perfil (sense la
    contrasenya) o 400 amb els errors agrupats per camp.
    """

    serializer_class = RepartidorRegistreSerializer
    # Endpoint públic, com el registre d'usuaris: mateixos motius que a RegistreView.
    permission_classes = [AllowAny]
    authentication_classes = []


class RegistreBibliotecaView(generics.CreateAPIView):
    """Registra una biblioteca amb el compte inactiu fins a verificar-lo."""

    serializer_class = BibliotecaRegistreSerializer
    permission_classes = [AllowAny]
    authentication_classes = []

    def perform_create(self, serializer):
        biblioteca = serializer.save()
        enviar_correu_verificacio(biblioteca.usuari)


ENLLAC_INVALID = "L'enllaç de verificació no és vàlid o ha caducat."


class VerificacioBibliotecaView(generics.GenericAPIView):
    """Verificació del compte d'una biblioteca amb l'enllaç del correu.

    El GET només comprova que l'enllaç sigui vàlid. El POST rep la contrasenya
    que tria la biblioteca, la desa i activa el compte. Com que el token de Django
    depèn de la contrasenya, en desar-la l'enllaç deixa de ser vàlid i només es
    pot fer servir una vegada.
    """

    permission_classes = [AllowAny]
    authentication_classes = []

    def biblioteca_de_l_enllac(self, uidb64, token):
        """Retorna l'usuari de la biblioteca de l'enllaç, o None si no és vàlid."""
        try:
            uid = force_str(urlsafe_base64_decode(uidb64))
            usuari = Usuari.objects.get(pk=uid)
        except (
            TypeError,
            ValueError,
            OverflowError,
            UnicodeDecodeError,
            binascii.Error,
            Usuari.DoesNotExist,
        ):
            return None

        if (
            usuari.role != Usuari.Role.BIBLIOTECA
            or not hasattr(usuari, "biblioteca")
            or not default_token_generator.check_token(usuari, token)
        ):
            return None
        return usuari

    def get(self, request, uidb64, token):
        usuari = self.biblioteca_de_l_enllac(uidb64, token)
        if usuari is None:
            return Response({"detail": ENLLAC_INVALID}, status=HTTP_400_BAD_REQUEST)
        return Response({"correu": usuari.email}, status=HTTP_200_OK)

    def post(self, request, uidb64, token):
        usuari = self.biblioteca_de_l_enllac(uidb64, token)
        if usuari is None:
            return Response({"detail": ENLLAC_INVALID}, status=HTTP_400_BAD_REQUEST)

        contrasenya = request.data.get("contrasenya")
        if not isinstance(contrasenya, str) or not contrasenya:
            return Response(
                {"contrasenya": [CAMP_OBLIGATORI]}, status=HTTP_400_BAD_REQUEST
            )

        try:
            validate_password(contrasenya, user=usuari)
        except DjangoValidationError as error:
            return Response(
                {"contrasenya": missatges_contrasenya(error)},
                status=HTTP_400_BAD_REQUEST,
            )

        usuari.set_password(contrasenya)
        usuari.is_active = True
        usuari.save(update_fields=["password", "is_active"])
        return Response(
            {"detail": "El compte de biblioteca s'ha verificat correctament."},
            status=HTTP_200_OK,
        )


class FrangesRepartidorView(generics.GenericAPIView):
    """Franges de disponibilitat del repartidor autenticat (US14-T2).

    GET les retorna i PUT les substitueix totes per les que s'envien, perquè el
    repartidor desa l'horari de la setmana sencer d'una vegada. Contracte a
    `docs/api-franges.md`.
    """

    serializer_class = FrangesSerializer
    permission_classes = [EsRepartidorValidat]

    def resposta(self, perfil):
        return Response({"franges": FranjaSerializer(perfil.franges.all(), many=True).data})

    def get(self, request):
        return self.resposta(request.user.perfil_repartidor)

    def put(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        perfil = request.user.perfil_repartidor
        with transaction.atomic():
            perfil.franges.all().delete()
            FranjaDisponibilitat.objects.bulk_create(
                FranjaDisponibilitat(repartidor=perfil, **franja)
                for franja in serializer.validated_data["franges"]
            )
        return self.resposta(perfil)


class AdrecaListCreateView(generics.ListCreateAPIView):
    """Llista i crea les adreces de l'usuari autenticat."""

    serializer_class = AdrecaSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = None

    def get_queryset(self):
        return Adreca.objects.filter(usuari=self.request.user).order_by("id")

    def perform_create(self, serializer):
        serializer.save(usuari=self.request.user)


class AdrecaDetailView(
    generics.RetrieveAPIView,
    generics.UpdateAPIView,
    generics.DestroyAPIView,
):
    """Consulta, edita i suprimeix una adreça pròpia."""

    serializer_class = AdrecaSerializer
    permission_classes = [IsAuthenticated]
    lookup_field = "id"

    def get_queryset(self):
        return Adreca.objects.filter(usuari=self.request.user).order_by("id")


class AdrecaPredeterminadaView(generics.GenericAPIView):
    """Marca una adreça com a predeterminada i desmarca l'anterior."""

    permission_classes = [IsAuthenticated]
    serializer_class = AdrecaSerializer

    def get_queryset(self):
        return Adreca.objects.filter(
            usuari=self.request.user
        ).order_by("id")

    def post(self, request, id):
        try:
            with transaction.atomic():
                adreces = self.get_queryset().select_for_update()

                adreca = adreces.filter(id=id).first()
                if adreca is None:
                    raise Http404

                if adreca.predeterminada:
                    return Response(
                        AdrecaSerializer(adreca).data,
                        status=HTTP_200_OK,
                    )

                adreces.filter(predeterminada=True).update(
                    predeterminada=False
                )

                adreca.predeterminada = True
                adreca.save(update_fields=["predeterminada"])

        except IntegrityError:
            return Response(
                {"detail": "No s'ha pogut actualitzar l'adreça predeterminada."},
                status=HTTP_409_CONFLICT,
            )

        return Response(
            AdrecaSerializer(adreca).data,
            status=HTTP_200_OK,
        )


class ContrasenyaOblidadaView(generics.GenericAPIView):
    serializer_class = ContrasenyaOblidadaSerializer
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        usuari = Usuari.objects.filter(
            email__iexact=serializer.validated_data["correu"],
            is_active=True,
        ).first()

        if usuari is not None:
            enviar_correu_canvi_contrasenya(usuari)

        return Response(
            {"detail": MISSATGE_CONTRASENYA_OBLIDADA},
            status=HTTP_200_OK,
        )

class RestablirContrasenyaView(generics.GenericAPIView):
    serializer_class = RestablirContrasenyaSerializer
    permission_classes = [AllowAny]
    authentication_classes = []

    def usuari_de_l_enllac(self, uidb64, token):
        try:
            uid = force_str(urlsafe_base64_decode(uidb64))
            usuari = Usuari.objects.get(pk=uid, is_active=True)
        except (
            TypeError,
            ValueError,
            OverflowError,
            UnicodeDecodeError,
            binascii.Error,
            Usuari.DoesNotExist,
        ):
            return None

        if not default_token_generator.check_token(usuari, token):
            return None
        return usuari

    def post(self, request, uidb64, token):
        usuari = self.usuari_de_l_enllac(uidb64, token)
        if usuari is None:
            return Response(
                {"detail": ENLLAC_CONTRASENYA_INVALID},
                status=HTTP_400_BAD_REQUEST,
            )

        serializer = self.get_serializer(
            data=request.data,
            context={**self.get_serializer_context(), "usuari": usuari},
        )
        serializer.is_valid(raise_exception=True)

        usuari.set_password(serializer.validated_data["contrasenya"])
        usuari.save(update_fields=["password"])

        return Response(
            {"detail": "La contrasenya s'ha canviat correctament."},
            status=HTTP_200_OK,
        )


CONTRASENYA_CANVIADA = "Has canviat la contrasenya."


class CanviContrasenyaView(generics.GenericAPIView):
    """Canvia la contrasenya de l'usuari del token (US31-T2). Contracte a `docs/api-auth.md`.

    Serveix per als tres rols. Retorna 200 si la contrasenya actual és correcta i
    la nova compleix les regles del registre, 400 amb l'error al camp si no, i 401
    sense un token vàlid. Els tokens que ja s'havien emès continuen valent fins que
    caduquen: no hi ha llista negra de tokens.
    """

    serializer_class = CanviContrasenyaSerializer
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({"detail": CONTRASENYA_CANVIADA}, status=HTTP_200_OK)


class EsborrarCompteView(generics.GenericAPIView):
    """Esborra el compte de l'usuari del token (US31-T3). Contracte a `docs/api-auth.md`.

    Només per a usuaris lectors (una biblioteca o un repartidor reben 403). Cal la
    contrasenya: si no és correcta, 400. Amb préstecs o comandes en curs, 409 amb
    el motiu i no es canvia res. Si es pot, el compte s'anonimitza i es desactiva
    (`usuaris/esborrat.py`) i es retorna 204; a partir d'aquí el token rep 401.
    """

    serializer_class = EsborrarCompteSerializer
    permission_classes = [IsAuthenticated, EsUsuariActiu]

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            esborra_compte(request.user)
        except CompteNoEsborrable as error:
            return Response({"detail": error.motiu}, status=HTTP_409_CONFLICT)
        return Response(status=HTTP_204_NO_CONTENT)
