"""Vistes de l'API del mòdul cataleg."""

from django.db import transaction
from django.db.models import (
    Avg,
    BooleanField,
    Count,
    Exists,
    IntegerField,
    OuterRef,
    Q,
    Subquery,
    Value,
)
from django.shortcuts import get_object_or_404
from rest_framework import generics
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.status import (
    HTTP_200_OK,
    HTTP_201_CREATED,
    HTTP_204_NO_CONTENT,
    HTTP_403_FORBIDDEN,
)
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from cataleg.authentication import AutenticacioJWTOpcional
from cataleg.models import ExemplarBiblioteca, LlistaEspera, Llibre, Valoracio
from cataleg.permisos import EsBibliotecaActiva
from cataleg.serializers import (
    MevaLlistaEsperaSerializer,
    BibliotecaAmbEstocSerializer,
    EdicioLlibreCatalegSerializer,
    EntradaLlistaEsperaSerializer,
    ExemplarsCatalegSerializer,
    LlibreCatalegSerializer,
    LlibreCercaSerializer,
    LlibreDetallSerializer,
    ValoracioSerializer,
)
from cataleg.serveis import distancia_haversine_km
from prestecs.models import Prestec
from prestecs.permisos import EsUsuariActiu
from usuaris.models import Adreca, Usuari


def amb_disponibilitat_i_valoracions(llibres):
    """Afegeix si hi ha algun exemplar disponible i la mitjana i el nombre de valoracions."""
    exemplar_disponible = ExemplarBiblioteca.objects.filter(
        llibre_id=OuterRef("pk"),
        quantitat__gt=0,
    )
    return llibres.annotate(
        disponible=Exists(exemplar_disponible),
        mitjana_valoracions_cerca=Avg("valoracions__puntuacio"),
        nombre_valoracions_cerca=Count(
            "valoracions",
            distinct=True,
        ),
    )


class CercaLlibresPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = "page_size"
    max_page_size = 100


class CercaLlibresView(generics.ListAPIView):
    """Cerca llibres públicament per títol, autor o ISBN."""

    serializer_class = LlibreCercaSerializer
    permission_classes = [AllowAny]
    authentication_classes = []
    pagination_class = CercaLlibresPagination

    def get_queryset(self):
        # Sense `q` es llista tot el catàleg, paginat.
        cerca = self.request.query_params.get("q", "").strip()
        llibres = Llibre.objects.all()
        if cerca:
            llibres = llibres.filter(
                Q(titol__icontains=cerca)
                | Q(autor__icontains=cerca)
                | Q(isbn__icontains=cerca)
            )

        return amb_disponibilitat_i_valoracions(llibres).order_by("titol", "id")


class CatalegBibliotecaView(generics.ListCreateAPIView):
    """Llista i afegeix els llibres del catàleg de la biblioteca autenticada (US17-T3)."""

    serializer_class = LlibreCatalegSerializer
    permission_classes = [EsBibliotecaActiva]
    pagination_class = None

    def get_queryset(self):
        # Només el catàleg de la biblioteca autenticada (vegeu `EsBibliotecaActiva`).
        return (
            ExemplarBiblioteca.objects.filter(biblioteca=self.request.user)
            .select_related("llibre")
            .order_by("llibre__titol", "llibre_id")
        )


class LlibreCatalegBibliotecaMixin:
    """Troba l'entrada del catàleg de la biblioteca autenticada per l'`id` del llibre (US17-T4).

    Un llibre que no és al catàleg de la biblioteca, encara que el tingui una altra,
    rep el mateix 404 que un llibre inexistent.
    """

    permission_classes = [EsBibliotecaActiva]
    lookup_field = "llibre_id"
    lookup_url_kwarg = "id"

    def get_queryset(self):
        return ExemplarBiblioteca.objects.filter(
            biblioteca=self.request.user
        ).select_related("llibre")


class LlibreCatalegBibliotecaView(
    LlibreCatalegBibliotecaMixin, generics.UpdateAPIView, generics.DestroyAPIView
):
    """Edita les dades d'un llibre del catàleg o el retira (US17-T4).

    Retirar-lo esborra la fila d'exemplars de la biblioteca i manté el `Llibre`,
    que poden tenir altres biblioteques (P4 del contracte).
    """

    serializer_class = EdicioLlibreCatalegSerializer
    http_method_names = ["patch", "delete", "options"]


class ExemplarsCatalegBibliotecaView(LlibreCatalegBibliotecaMixin, generics.UpdateAPIView):
    """Canvia el nombre d'exemplars d'un llibre del catàleg (US17-T4)."""

    serializer_class = ExemplarsCatalegSerializer
    http_method_names = ["patch", "options"]

    def patch(self, request, *args, **kwargs):
        # No és parcial: `exemplars` és l'únic camp i és obligatori.
        return self.update(request, *args, **kwargs)


MISSATGE_SENSE_ESTOC = "Cap biblioteca te aquest llibre en estoc"
MISSATGE_SENSE_ADRECA = "Afegeix una adreça per continuar"
MISSATGE_ANONIM = "Registrat per ordenar les biblioteques per distància"


class BibliotequesAmbEstocLlibreView(APIView):
    authentication_classes = [AutenticacioJWTOpcional]
    permission_classes = [AllowAny]

    def get(self, request, id):
        llibre = get_object_or_404(Llibre, pk=id)
        exemplars = list(
            ExemplarBiblioteca.objects.filter(
                llibre=llibre,
                quantitat__gt=0,
                biblioteca__is_active=True,
                biblioteca__role=Usuari.Role.BIBLIOTECA,
                biblioteca__biblioteca__isnull=False,
            )
            .select_related(
                "llibre",
                "biblioteca",
                "biblioteca__biblioteca",
            )
            .order_by(
                "biblioteca__biblioteca__nom",
                "biblioteca_id",
            )
        )

        usuari_autenticat = (
            request.user
            and request.user.is_authenticated
        )
        adreca_predeterminada = None
        ordenada_per_distancia = False

        if usuari_autenticat:
            adreca_predeterminada = (
                Adreca.objects
                .filter(
                    usuari=request.user,
                    predeterminada=True,
                )
                .only("latitud", "longitud")
                .first()
            )

        adreca_amb_coordenades = (
            adreca_predeterminada is not None
            and adreca_predeterminada.latitud is not None
            and adreca_predeterminada.longitud is not None
        )

        if adreca_amb_coordenades:
            for exemplar in exemplars:
                biblioteca = exemplar.biblioteca.biblioteca
                if (
                    biblioteca.latitud is not None
                    and biblioteca.longitud is not None
                ):
                    exemplar.distancia_km = round(
                        distancia_haversine_km(
                            adreca_predeterminada.latitud,
                            adreca_predeterminada.longitud,
                            biblioteca.latitud,
                            biblioteca.longitud,
                        ),
                        1,
                    )

            exemplars.sort(
                key=lambda exemplar: (
                    not hasattr(exemplar, "distancia_km"),
                    getattr(exemplar, "distancia_km", float("inf")),
                    exemplar.biblioteca.biblioteca.nom.casefold(),
                    exemplar.biblioteca_id,
                )
            )
            ordenada_per_distancia = True

        if not exemplars:
            missatge = MISSATGE_SENSE_ESTOC
        elif not usuari_autenticat:
            missatge = MISSATGE_ANONIM
        elif not adreca_amb_coordenades:
            missatge = MISSATGE_SENSE_ADRECA
        else:
            missatge = None

        dades = BibliotecaAmbEstocSerializer(
            exemplars,
            many=True,
        ).data

        return Response({
            "biblioteques": dades,
            "ordenada_per_distancia": ordenada_per_distancia,
            "missatge": missatge,
        })

class LlistaEsperaLlibreView(APIView):
    """Apuntar-se a la llista d'espera d'un llibre i sortir-ne.

    Només per a usuaris lectors actius (US30-T2): una biblioteca o un repartidor
    reben 403.
    """

    authentication_classes = [JWTAuthentication]
    permission_classes = [EsUsuariActiu]

    def post(self, request, id):
        llibre = get_object_or_404(Llibre, pk=id)

        entrada, creada = LlistaEspera.objects.get_or_create(
            usuari=request.user,
            llibre=llibre,
        )

        dades = EntradaLlistaEsperaSerializer(entrada).data
        estat = HTTP_201_CREATED if creada else HTTP_200_OK
        return Response(dades, status=estat)

    def delete(self, request, id):
        llibre = get_object_or_404(Llibre, pk=id)

        LlistaEspera.objects.filter(
            usuari=request.user,
            llibre=llibre,
        ).delete()

        return Response(status=HTTP_204_NO_CONTENT)


NOMES_LLIBRES_TORNATS = "Només pots valorar els llibres que has tingut en préstec i ja has tornat."


class ValoracioLlibreView(APIView):
    """Valoració de l'usuari d'un llibre (US32-T1). Contracte a `docs/api-valoracions.md`.

    PUT crea la valoració (201) o la canvia (200), i només si l'usuari ha tingut
    el llibre en préstec i ja l'ha tornat. DELETE la treu (204), també si no n'hi
    havia cap. Només per a usuaris lectors amb el compte actiu.
    """

    authentication_classes = [JWTAuthentication]
    permission_classes = [EsUsuariActiu]

    def put(self, request, id):
        llibre = get_object_or_404(Llibre, pk=id)

        ha_tornat = Prestec.objects.filter(
            usuari=request.user,
            llibre=llibre,
            data_devolucio__isnull=False,
        ).exists()
        if not ha_tornat:
            return Response({"detail": NOMES_LLIBRES_TORNATS}, status=HTTP_403_FORBIDDEN)

        serializer = ValoracioSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        with transaction.atomic():
            valoracio, creada = Valoracio.objects.update_or_create(
                usuari=request.user,
                llibre=llibre,
                defaults={"puntuacio": serializer.validated_data["puntuacio"]},
            )

        estat = HTTP_201_CREATED if creada else HTTP_200_OK
        return Response(ValoracioSerializer(valoracio).data, status=estat)

    def delete(self, request, id):
        llibre = get_object_or_404(Llibre, pk=id)
        Valoracio.objects.filter(usuari=request.user, llibre=llibre).delete()
        return Response(status=HTTP_204_NO_CONTENT)


class LlibreDetallView(generics.RetrieveAPIView):
    """Fitxa pública d'un llibre (US32-T2). Contracte a `docs/api-valoracions.md`.

    Retorna les mateixes dades que la cerca i, si qui la mira ha iniciat sessió,
    la seva valoració i si pot valorar el llibre. Un token absent o invàlid es
    tracta com una visita anònima.
    """

    serializer_class = LlibreDetallSerializer
    authentication_classes = [AutenticacioJWTOpcional]
    permission_classes = [AllowAny]
    lookup_url_kwarg = "id"

    def get_queryset(self):
        usuari = self.request.user
        llibres = amb_disponibilitat_i_valoracions(Llibre.objects.all())

        if not (usuari and usuari.is_authenticated):
            return llibres.annotate(
                la_meva_valoracio=Value(None, output_field=IntegerField()),
                pot_valorar=Value(False, output_field=BooleanField()),
            )

        la_meva = Valoracio.objects.filter(llibre_id=OuterRef("pk"), usuari=usuari)
        if usuari.is_active and usuari.role == Usuari.Role.USUARI:
            pot_valorar = Exists(
                Prestec.objects.filter(
                    llibre_id=OuterRef("pk"),
                    usuari=usuari,
                    data_devolucio__isnull=False,
                )
            )
        else:
            pot_valorar = Value(False, output_field=BooleanField())

        return llibres.annotate(
            la_meva_valoracio=Subquery(la_meva.values("puntuacio")[:1]),
            pot_valorar=pot_valorar,
        )


class MevaLlistaEsperaView(generics.ListAPIView):
    """Els llibres de la llista d'espera de l'usuari, del més recent al més antic (US30-T2)."""

    authentication_classes = [JWTAuthentication]
    permission_classes = [EsUsuariActiu]
    serializer_class = MevaLlistaEsperaSerializer
    pagination_class = None

    def get_queryset(self):
        return (
            LlistaEspera.objects.filter(usuari=self.request.user)
            .select_related("llibre")
            .order_by("-data_alta", "-pk")
        )
