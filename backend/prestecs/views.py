"""Vistes de l'API del mòdul prestecs."""

from datetime import timedelta

from django.db.models import F, Prefetch
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from cataleg.permisos import EsBibliotecaActiva
from prestecs.assignacio import assigna_comanda
from prestecs.models import Comanda, Devolucio, Pagament, Parada, Prestec, Ruta
from prestecs.pagaments import AvisNoValid, PagamentNoDisponible, verifica_avis
from prestecs.permisos import EsUsuariActiu
from prestecs.rutes import DadesRutaInconsistents, ErrorServeiRecorregut, calcula_i_desaa_ordre_ruta, calcula_recorregut
from prestecs.serializers import (
    SENSE_ESTOC,
    ComandaBibliotecaSerializer,
    ComandaSerializer,
    ConfirmacioComandaSerializer,
    EstatPagamentSerializer,
    FallarParadaSerializer,
    IniciPagamentSerializer,
    NotificacioSerializer,
    ParadaCompletadaSerializer,
    PagamentSerializer,
    ParadaFallidaSerializer,
    ParadaRutaSerializer,
    PrestecSerializer,
)
from prestecs.serveis import (
    LlibresSenseEstoc,
    ParadaAmbComandaInvalida,
    ParadaDUnDiaFutur,
    ParadaEnEstatTerminal,
    ParadaFallarJaFallida,
    ParadaJaCompletada,
    ParadaNoEsPotFallar,
    TransicioNoPermesa,
    cancella_comanda,
    canvia_estat,
    completa_parada,
    MOTIU_PAGAMENT_REBUTJAT,
    MOTIU_SESSIO_CADUCADA,
    confirma_comanda,
    confirma_pagament,
    cost_enviament,
    desa_coordenades_lliurament,
    fallar_parada,
    inicia_pagament,
    tanca_pagament,
)
from usuaris.permisos import EsRepartidorValidat

# Literal dels criteris d'acceptació de la US20.
JA_HA_SORTIT = "Aquesta comanda ja ha sortit i no es pot cancel·lar"
JA_CANCELLADA = "Aquesta comanda ja està cancel·lada."
PAGAMENT_NO_DISPONIBLE = "Ara mateix no es pot pagar. Torna-ho a provar d'aquí a una estona."
PAGAMENT_OBLIGATORI = "Per demanar una comanda a domicili, primer has de pagar l'enviament."


class ComandesView(generics.GenericAPIView):
    """Comandes de l'usuari autenticat. Contracte a `docs/api-comandes.md`.

    GET les llista amb el seu estat (US8-T3) i POST en confirma una de nova (US6-T2).
    Des de la US29, POST només crea comandes de recollida: les comandes a domicili
    es paguen a `pagaments/` i les crea el webhook de Stripe quan s'han cobrat.
    """

    serializer_class = ConfirmacioComandaSerializer
    permission_classes = [EsUsuariActiu]

    def get(self, request):
        comandes = (
            Comanda.objects.filter(usuari=request.user)
            .select_related("biblioteca__biblioteca")
            .prefetch_related("linies__llibre")
        )
        return Response(ComandaSerializer(comandes, many=True).data)

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        dades = serializer.validated_data
        # Les comandes a domicili només es creen pagant (US29): les crea el webhook
        # de Stripe quan el pagament s'ha cobrat.
        if dades["tipus_lliurament"] == Comanda.TipusLliurament.DOMICILI:
            return Response(
                {"tipus_lliurament": [PAGAMENT_OBLIGATORI]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            comanda = confirma_comanda(
                request.user,
                dades["biblioteca"],
                dades["llibres"],
                dades["tipus_lliurament"],
                dades["adreca_lliurament"],
            )
        except LlibresSenseEstoc as error:
            # `sense_estoc` porta els id dels llibres perquè el frontend ofereixi
            # la llista d'espera (US5).
            return Response(
                {"llibres": [SENSE_ESTOC], "sense_estoc": error.ids_llibres},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Les coordenades són per al mapa del repartidor (US12-T13): si el
        # geocodificador falla, la comanda es crea igualment.
        desa_coordenades_lliurament(comanda)
        return Response(ComandaSerializer(comanda).data, status=status.HTTP_201_CREATED)


class PagamentsView(generics.GenericAPIView):
    """Inicia el pagament del cost d'enviament d'una comanda a domicili (US29-T2).

    Rep les mateixes dades que la confirmació d'una comanda, crea el pagament i
    la sessió de Stripe Checkout i retorna l'adreça on l'usuari ha de pagar. La
    comanda encara no es crea: es crearà quan Stripe confirmi el pagament.
    """

    serializer_class = IniciPagamentSerializer
    permission_classes = [EsUsuariActiu]

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        dades = serializer.validated_data

        try:
            pagament, url = inicia_pagament(
                request.user,
                dades["biblioteca"],
                dades["llibres"],
                dades["adreca_lliurament"],
            )
        except LlibresSenseEstoc as error:
            return Response(
                {"llibres": [SENSE_ESTOC], "sense_estoc": error.ids_llibres},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except PagamentNoDisponible:
            return Response(
                {"detail": PAGAMENT_NO_DISPONIBLE},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        return Response(
            PagamentSerializer(pagament, context={"url_pagament": url}).data,
            status=status.HTTP_201_CREATED,
        )


class PagamentView(generics.RetrieveAPIView):
    """Estat d'un pagament de l'usuari, per saber com ha acabat (US29-T3).

    Un pagament d'un altre usuari rep el mateix 404 que un que no existeix.
    """

    serializer_class = EstatPagamentSerializer
    permission_classes = [EsUsuariActiu]

    def get_queryset(self):
        return Pagament.objects.filter(usuari=self.request.user)


class AvisStripeView(APIView):
    """Webhook on Stripe avisa de com ha anat cada pagament (US29-T3).

    No porta token: és Stripe qui crida, i només s'accepten els avisos amb una
    signatura vàlida. Si Stripe repeteix un avís, no es torna a fer res. Els
    avisos que no fan res aquí també reben 200, perquè Stripe no els reintenti.
    """

    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        try:
            avis = verifica_avis(request.body, request.headers.get("Stripe-Signature", ""))
        except AvisNoValid:
            return Response(status=status.HTTP_400_BAD_REQUEST)

        tipus = avis["type"]
        sessio = avis["data"]["object"]
        if tipus in ("checkout.session.completed", "checkout.session.async_payment_succeeded"):
            # Amb un mètode de pagament asíncron, la sessió es completa abans de
            # cobrar: la comanda es crea quan arriba l'avís del cobrament.
            if sessio.get("payment_status") == "paid":
                confirma_pagament(sessio["id"], sessio.get("payment_intent"))
        elif tipus == "checkout.session.expired":
            tanca_pagament(sessio["id"], Pagament.Estat.CANCELLAT, MOTIU_SESSIO_CADUCADA)
        elif tipus == "checkout.session.async_payment_failed":
            tanca_pagament(sessio["id"], Pagament.Estat.FALLIT, MOTIU_PAGAMENT_REBUTJAT)

        return Response(status=status.HTTP_200_OK)


class CostEnviamentView(generics.GenericAPIView):
    """Cost de cada tipus de lliurament, per mostrar-lo abans de confirmar (US7)."""

    permission_classes = [EsUsuariActiu]

    def get(self, request):
        return Response(
            {tipus: str(cost_enviament(tipus)) for tipus in Comanda.TipusLliurament.values}
        )


class CancellarComandaView(generics.GenericAPIView):
    """L'usuari cancel·la una comanda seva que encara no ha sortit (US20-T1).

    La comanda passa a "cancel·lada" i els exemplars tornen a la biblioteca. Si
    l'enviament s'havia pagat, se'n retorna l'import (US29-T4). Contracte a
    `docs/api-comandes.md`.
    """

    permission_classes = [EsUsuariActiu]

    def get_queryset(self):
        # Una comanda d'un altre usuari rep el mateix 404 que una que no existeix.
        return Comanda.objects.filter(usuari=self.request.user)

    def post(self, request, pk):
        comanda = self.get_object()
        try:
            cancella_comanda(comanda)
        except TransicioNoPermesa as error:
            missatge = JA_CANCELLADA if error.estat_actual == Comanda.Estat.CANCELLADA else JA_HA_SORTIT
            return Response({"detail": missatge}, status=status.HTTP_409_CONFLICT)
        return Response(ComandaSerializer(comanda).data)


class NotificacionsView(generics.ListAPIView):
    """Notificacions de l'usuari autenticat, de la més nova a la més antiga (US8-T3)."""

    serializer_class = NotificacioSerializer
    permission_classes = [EsUsuariActiu]
    pagination_class = None

    def get_queryset(self):
        return self.request.user.notificacions.all()


class NotificacioLlegidaView(generics.GenericAPIView):
    """Marca una notificació de l'usuari com a llegida (US8-T3)."""

    serializer_class = NotificacioSerializer
    permission_classes = [EsUsuariActiu]

    def get_queryset(self):
        # Una notificació d'un altre usuari rep el mateix 404 que una que no existeix.
        return self.request.user.notificacions.all()

    def post(self, request, pk):
        notificacio = self.get_object()
        if not notificacio.llegida:
            notificacio.llegida = True
            notificacio.save(update_fields=["llegida"])
        return Response(self.get_serializer(notificacio).data)


class NotificacionsLlegidesView(generics.GenericAPIView):
    """Marca com a llegides totes les notificacions de l'usuari (US8-T3)."""

    permission_classes = [EsUsuariActiu]

    def post(self, request):
        marcades = request.user.notificacions.filter(llegida=False).update(llegida=True)
        return Response({"marcades": marcades})


class ComandesBibliotecaView(generics.ListAPIView):
    """Comandes pendents de la biblioteca autenticada (US10-T1).

    Són les que encara ha de preparar o ja té preparades, i també les cancel·lades,
    perquè la biblioteca vegi que no les ha de preparar (US20). Surten ordenades per
    data de lliurament; les que encara no en tenen, al final.
    """

    serializer_class = ComandaBibliotecaSerializer
    permission_classes = [EsBibliotecaActiva]
    pagination_class = None

    ESTATS_PENDENTS = [Comanda.Estat.REBUDA, Comanda.Estat.PREPARADA, Comanda.Estat.CANCELLADA]

    def get_queryset(self):
        return (
            Comanda.objects.filter(biblioteca=self.request.user, estat__in=self.ESTATS_PENDENTS)
            .select_related("usuari", "biblioteca__biblioteca")
            .prefetch_related("linies__llibre")
            .order_by(F("data_lliurament").asc(nulls_last=True), "creada", "id")
        )


class ComandaLlestaView(generics.GenericAPIView):
    """La biblioteca marca una comanda seva com a llesta per a recollida (US15-T1).

    "Llesta per a recollida" és l'estat `preparada` (US8). Si és a domicili, en
    aquest moment s'assigna a un repartidor si n'hi ha cap amb un forat a les seves
    franges (US14). Si no, es queda preparada fins que l'ordre `assigna_comandes` la
    pugui assignar. Les comandes de recollida no s'assignen: les lliura la mateixa
    biblioteca (US7-T8).
    """

    permission_classes = [EsBibliotecaActiva]

    def get_queryset(self):
        # Una comanda d'una altra biblioteca rep el mateix 404 que una que no existeix.
        return Comanda.objects.filter(biblioteca=self.request.user)

    def post(self, request, pk):
        comanda = self.get_object()
        try:
            canvia_estat(comanda, Comanda.Estat.PREPARADA, des_de=[Comanda.Estat.REBUDA])
        except TransicioNoPermesa as error:
            return Response({"detail": missatge_no_llesta(error.estat_actual)}, status=status.HTTP_409_CONFLICT)
        assigna_comanda(comanda)
        return Response(ComandaSerializer(comanda).data)


class ComandaRecollidaView(generics.GenericAPIView):
    """La biblioteca lliura una comanda de recollida a l'usuari que la ve a buscar (US7-T8).

    Només les comandes de recollida que ja estan preparades (US15). La comanda passa
    a "lliurada": l'usuari en rep l'avís (US8) i es creen els préstecs (US19).
    """

    permission_classes = [EsBibliotecaActiva]

    def get_queryset(self):
        # Una comanda d'una altra biblioteca rep el mateix 404 que una que no existeix.
        return Comanda.objects.filter(biblioteca=self.request.user)

    def post(self, request, pk):
        comanda = self.get_object()
        if comanda.tipus_lliurament != Comanda.TipusLliurament.RECOLLIDA:
            return Response({"detail": ES_A_DOMICILI}, status=status.HTTP_409_CONFLICT)
        try:
            canvia_estat(comanda, Comanda.Estat.LLIURADA, des_de=[Comanda.Estat.PREPARADA])
        except TransicioNoPermesa as error:
            return Response({"detail": missatge_no_recollida(error.estat_actual)}, status=status.HTTP_409_CONFLICT)
        return Response(ComandaSerializer(comanda).data)


ES_A_DOMICILI = "Aquesta comanda és a domicili: la lliura el repartidor."


def missatge_no_recollida(estat_actual):
    if estat_actual == Comanda.Estat.REBUDA:
        return "Aquesta comanda encara no està llesta per a recollida."
    if estat_actual == Comanda.Estat.LLIURADA:
        return "Aquesta comanda ja està lliurada."
    estat = Comanda.Estat(estat_actual).label.lower()
    return f"Aquesta comanda no es pot lliurar perquè està {estat}."


def missatge_no_llesta(estat_actual):
    if estat_actual == Comanda.Estat.PREPARADA:
        return "Aquesta comanda ja està llesta per a recollida."
    estat = Comanda.Estat(estat_actual).label.lower()
    return f"Aquesta comanda no es pot marcar com a llesta perquè està {estat}."

class RutaAvuiView(APIView):
    """Parades de la ruta d'avui del repartidor, en l'ordre en què les ha de fer."""

    permission_classes = [EsRepartidorValidat]

    def data_ruta(self):
        return timezone.localdate()

    def get(self, request):
        ruta = (
            Ruta.objects
            .filter(
                repartidor=request.user,
                data=self.data_ruta(),
            )
            .first()
        )

        if ruta is None:
            return Response([], status=status.HTTP_200_OK)

        try:
            parades = calcula_i_desaa_ordre_ruta(ruta)
        except DadesRutaInconsistents:
            return Response(
                {"detail": "La ruta conté dades inconsistents."},
                status=status.HTTP_409_CONFLICT,
            )

        dades = ParadaRutaSerializer(parades, many=True).data
        return Response(dades, status=status.HTTP_200_OK)


class RutaDemaView(RutaAvuiView):
    """Parades de la ruta de demà del repartidor, amb el mateix format que la d'avui (US25).

    Només és de consulta: les parades de demà no es poden completar ni marcar com a
    fallides fins al dia de la ruta.
    """

    def data_ruta(self):
        return timezone.localdate() + timedelta(days=1)


class PrestecsView(generics.ListAPIView):
    """Llibres que l'usuari autenticat té en préstec (US19-T2).

    Només surten els que encara no ha tornat, ordenats per data límit, del més
    proper al més llunyà. Contracte a `docs/api-prestecs.md`.
    """

    serializer_class = PrestecSerializer
    permission_classes = [EsUsuariActiu]
    pagination_class = None

    def get_queryset(self):
        return (
            Prestec.objects.filter(usuari=self.request.user, data_devolucio__isnull=True)
            .select_related("llibre", "biblioteca__biblioteca")
            .prefetch_related(
                # La devolució en curs de cada préstec (US9), sense una consulta per préstec.
                Prefetch(
                    "devolucions",
                    queryset=Devolucio.objects.filter(estat__in=Devolucio.ESTATS_ACTIUS),
                    to_attr="devolucions_actives",
                )
            )
            .order_by("data_limit", "id")
        )


class CompletarParadaView(APIView):
    permission_classes = [EsRepartidorValidat]

    def post(self, request, pk):
        parada = get_object_or_404(
            Parada.objects.select_related("ruta", "comanda"),
            pk=pk,
            ruta__repartidor=request.user,
        )

        try:
            parada = completa_parada(parada)
        except ParadaJaCompletada as error:
            return Response(
                {"detail": str(error)},
                status=status.HTTP_409_CONFLICT,
            )
        except (ParadaEnEstatTerminal, ParadaAmbComandaInvalida, ParadaDUnDiaFutur) as error:
            return Response(
                {"detail": str(error)},
                status=status.HTTP_409_CONFLICT,
            )

        dades = ParadaCompletadaSerializer(parada).data
        return Response(dades, status=status.HTTP_200_OK)

class FallarParadaView(APIView):
    permission_classes = [EsRepartidorValidat]

    def post(self, request, pk):
        parada = get_object_or_404(
            Parada.objects.select_related("ruta"),
            pk=pk,
            ruta__repartidor=request.user,
        )

        serializer = FallarParadaSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            parada = fallar_parada(
                parada,
                serializer.validated_data["motiu"],
            )
        except ParadaFallarJaFallida as error:
            if error.motiu != serializer.validated_data["motiu"]:
                return Response(
                    {"detail": "La parada ja està fallida amb un motiu diferent."},
                    status=status.HTTP_409_CONFLICT,
                )
        except (ParadaNoEsPotFallar, ParadaDUnDiaFutur) as error:
            return Response(
                {"detail": str(error)},
                status=status.HTTP_409_CONFLICT,
            )

        return Response(
            ParadaFallidaSerializer(parada).data,
            status=status.HTTP_200_OK,
        )

class RecorregutRutaAvuiView(APIView):
    permission_classes = [EsRepartidorValidat]

    def get(self, request):
        resposta_buida = {
            "geometria": None,
            "distancia_m": None,
            "durada_s": None,
        }
        ruta = Ruta.objects.filter(
            repartidor=request.user,
            data=timezone.localdate(),
        ).first()

        if ruta is None:
            return Response(resposta_buida, status=status.HTTP_200_OK)

        try:
            parades = calcula_i_desaa_ordre_ruta(ruta)
        except DadesRutaInconsistents:
            return Response(
                {"detail": "La ruta conté dades inconsistents."},
                status=status.HTTP_409_CONFLICT,
            )

        parades_serialitzades = ParadaRutaSerializer(parades, many=True).data
        coordenades = [
            [parada["adreca"]["longitud"], parada["adreca"]["latitud"]]
            for parada in parades_serialitzades
            if parada["adreca"]["longitud"] is not None
            and parada["adreca"]["latitud"] is not None
        ]

        if len(coordenades) < 2:
            return Response(resposta_buida, status=status.HTTP_200_OK)

        try:
            dades_recorregut = calcula_recorregut(
                coordenades,
                request.user.perfil_repartidor.vehicle,
            )
        except ErrorServeiRecorregut:
            return Response(resposta_buida, status=status.HTTP_200_OK)

        return Response(dades_recorregut, status=status.HTTP_200_OK)
