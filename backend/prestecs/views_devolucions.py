"""Vistes de la devolució dels llibres en préstec (US9).

Contracte a `docs/api-prestecs.md`. Són en un mòdul a part de `views.py` perquè
la devolució és un flux sencer amb vistes de l'usuari, de la biblioteca i del
repartidor.
"""

from rest_framework import generics, status
from rest_framework.response import Response

from prestecs.devolucions import (
    DevolucioNoCancellable,
    PrestecsJaProgramats,
    cancella_devolucio,
    programa_devolucio,
)
from prestecs.models import Devolucio
from prestecs.permisos import EsUsuariActiu
from prestecs.serializers import DevolucioSerializer, ProgramacioDevolucioSerializer

JA_PROGRAMAT = "Algun dels llibres ja té la devolució programada."
DEVOLUCIO_JA_CANCELLADA = "Aquesta devolució ja està cancel·lada."
DEVOLUCIO_JA_RECOLLIDA = "Els llibres ja s'han recollit i la devolució no es pot cancel·lar."


class DevolucionsView(generics.GenericAPIView):
    """Devolucions de l'usuari: GET les llista i POST en programa una de nova (US9-T1)."""

    serializer_class = ProgramacioDevolucioSerializer
    permission_classes = [EsUsuariActiu]

    def get_queryset(self):
        return (
            Devolucio.objects.filter(usuari=self.request.user)
            .select_related("biblioteca__biblioteca")
            .prefetch_related("prestecs__llibre")
        )

    def get(self, request):
        return Response(DevolucioSerializer(self.get_queryset(), many=True).data)

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        dades = serializer.validated_data

        try:
            devolucio = programa_devolucio(
                request.user, dades["prestecs"], dades["tipus"], dades["adreca_recollida"]
            )
        except PrestecsJaProgramats as error:
            return Response(
                {"prestecs": [JA_PROGRAMAT], "ja_programats": error.ids_prestecs},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(DevolucioSerializer(devolucio).data, status=status.HTTP_201_CREATED)


class CancellarDevolucioView(generics.GenericAPIView):
    """L'usuari cancel·la una devolució seva mentre els llibres no s'han recollit (US9-T1)."""

    permission_classes = [EsUsuariActiu]

    def get_queryset(self):
        # Una devolució d'un altre usuari rep el mateix 404 que una que no existeix.
        return Devolucio.objects.filter(usuari=self.request.user)

    def post(self, request, pk):
        devolucio = self.get_object()
        try:
            cancella_devolucio(devolucio)
        except DevolucioNoCancellable as error:
            missatge = (
                DEVOLUCIO_JA_CANCELLADA
                if error.estat_actual == Devolucio.Estat.CANCELLADA
                else DEVOLUCIO_JA_RECOLLIDA
            )
            return Response({"detail": missatge}, status=status.HTTP_409_CONFLICT)
        return Response(DevolucioSerializer(devolucio).data)
