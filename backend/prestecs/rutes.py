from datetime import time
from heapq import heappop, heappush
from itertools import count
import json
import math

from django.db import transaction

from prestecs.models import Comanda, Devolucio, Parada, Ruta


from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.conf import settings
from usuaris.models import PerfilRepartidor


class DadesRutaInconsistents(ValueError):
    """Indica que les parades no poden formar una ordre vàlida i determinista."""


def _propietari(parada):
    """La comanda o la devolució (US9) de la parada, com a clau comparable."""
    if parada.devolucio_id is not None:
        return ("devolucio", parada.devolucio_id)
    return ("comanda", parada.comanda_id)


def _clau_ordenacio(parada):
    """Desempat secundari determinista per a parades sense restricció entre elles."""

    hora = parada.hora_prevista
    if hora is None:
        hora = time.max
    return (
        hora,
        _propietari(parada),
        parada.id or 0,
    )


def ordena_parades(parades):
    """Calcula un ordre parcial respecte a les dependències recollida-lliurament.

    Les parades sense parella es tracten com a parades independents. Els tipus
    desconeguts i les dades amb dues parades del mateix tipus per comanda (o per
    devolució) generen un error explícit.
    """

    parades = list(parades)
    if not parades:
        return []

    parades_per_id = {parada.id: parada for parada in parades if parada.id is not None}
    parades_per_comanda_tipus = {}

    for parada in parades:
        if parada.tipus not in (
            Parada.Tipus.RECOLLIDA,
            Parada.Tipus.LLIVRAMENT,
        ):
            raise DadesRutaInconsistents(
                f"Tipus de parada desconegut: {parada.tipus}"
            )

        clau = (_propietari(parada), parada.tipus)
        if clau in parades_per_comanda_tipus:
            raise DadesRutaInconsistents(
                "Hi ha dues parades del mateix tipus per a la mateixa comanda"
            )
        parades_per_comanda_tipus[clau] = parada

    seguents = {parada.id or id(parada): [] for parada in parades}
    graus = {parada.id or id(parada): 0 for parada in parades}

    identificadors = {
        parada.id if parada.id is not None else id(parada): parada
        for parada in parades
    }

    for parada in parades:
        if parada.tipus == Parada.Tipus.LLIVRAMENT:
            recollida = parades_per_comanda_tipus.get(
                (_propietari(parada), Parada.Tipus.RECOLLIDA)
            )
            if recollida is not None:
                origen = recollida.id or id(recollida)
                desti = parada.id or id(parada)
                seguents[origen].append(desti)
                graus[desti] += 1

    contador = count()
    disponibles = []
    for identificador, parada in identificadors.items():
        if graus[identificador] == 0:
            heappush(
                disponibles,
                (*_clau_ordenacio(parada), next(contador), identificador),
            )

    resultat = []
    while disponibles:
        *_, identificador = heappop(disponibles)
        parada = identificadors[identificador]
        resultat.append(parada)

        for seguident in seguents[identificador]:
            graus[seguident] -= 1
            if graus[seguident] == 0:
                parada_seguent = identificadors[seguident]
                heappush(
                    disponibles,
                    (
                        *_clau_ordenacio(parada_seguent),
                        next(contador),
                        seguident,
                    ),
                )

    if len(resultat) != len(parades):
        raise DadesRutaInconsistents(
            "Les dependències de recollida i lliurament formen un cicle"
        )

    return resultat


def calcula_i_desaa_ordre_ruta(ruta):
    """Calcula i desa l'ordre definitiu d'una ruta de manera atòmica.

    Retorna la llista de parades ja ordenades, sense les cancel·lades. Les parades
    pendents d'una comanda que l'usuari ha cancel·lat es marquen com a cancel·lades
    (US13-T11): el repartidor ja no hi ha d'anar. El mateix passa amb les d'una
    devolució cancel·lada (US9-T3).
    """

    with transaction.atomic():
        ruta_bloquejada = Ruta.objects.select_for_update().get(pk=ruta.pk)

        list(
            Parada.objects.select_for_update()
            .filter(ruta=ruta_bloquejada)
            .values_list("pk", flat=True)
        )

        Parada.objects.filter(
            ruta=ruta_bloquejada,
            estat=Parada.Estat.PENDENT,
            comanda__estat=Comanda.Estat.CANCELLADA,
        ).update(estat=Parada.Estat.CANCELLADA)
        Parada.objects.filter(
            ruta=ruta_bloquejada,
            estat=Parada.Estat.PENDENT,
            devolucio__estat=Devolucio.Estat.CANCELLADA,
        ).update(estat=Parada.Estat.CANCELLADA)

        totes = list(
            Parada.objects.select_related(
                "comanda",
                "comanda__usuari",
                "comanda__biblioteca",
                "comanda__biblioteca__biblioteca",
                "devolucio",
                "devolucio__usuari",
                "devolucio__biblioteca",
                "devolucio__biblioteca__biblioteca",
            )
            .prefetch_related("comanda__linies__llibre", "devolucio__prestecs__llibre")
            .filter(ruta=ruta_bloquejada)
            .order_by("id")
        )

        cancellades = [parada for parada in totes if parada.estat == Parada.Estat.CANCELLADA]
        parades = [parada for parada in totes if parada.estat != Parada.Estat.CANCELLADA]
        ordenades = ordena_parades(parades)

        if not totes:
            return []

        # Les cancel·lades van al final perquè els números d'ordre de la ruta
        # (únics per ruta) no coincideixin amb els de les parades que es mostren.
        numerades = ordenades + cancellades
        offset_temporal = len(totes) + 1
        for index, parada in enumerate(numerades, start=1):
            parada.ordre = offset_temporal + index
        Parada.objects.bulk_update(numerades, ["ordre"])

        for index, parada in enumerate(numerades, start=1):
            parada.ordre = index
        Parada.objects.bulk_update(numerades, ["ordre"])

    return ordenades

class ErrorServeiRecorregut(Exception):
    """Indica que el servei extern no ha pogut calcular un recorregut."""


PERFILS_ORS = {
    PerfilRepartidor.Vehicle.BICI: "cycling-regular",
    PerfilRepartidor.Vehicle.COTXE: "driving-car",
}


def calcula_recorregut(coordenades, vehicle):
    """Calcula el recorregut ORS entre coordenades ordenades [longitud, latitud]."""
    if len(coordenades) < 2:
        raise ErrorServeiRecorregut("Calen almenys dues coordenades.")

    perfil = PERFILS_ORS.get(vehicle)
    if perfil is None:
        raise ErrorServeiRecorregut(
            "No hi ha cap perfil ORS aprovat per al vehicle."
        )

    api_key = settings.OPENROUTESERVICE_API_KEY
    if not api_key:
        raise ErrorServeiRecorregut("No s'ha configurat la clau d'ORS.")

    peticio = Request(
        f"https://api.openrouteservice.org/v2/directions/{perfil}/geojson",
        data=json.dumps({"coordinates": coordenades}).encode("utf-8"),
        headers={
            "Authorization": api_key,
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urlopen(peticio, timeout=5) as resposta:
            dades = json.loads(resposta.read().decode("utf-8"))
    except (
        HTTPError,
        URLError,
        TimeoutError,
        OSError,
        json.JSONDecodeError,
        UnicodeDecodeError,
    ) as error:
        raise ErrorServeiRecorregut(
            "El servei de recorreguts no ha retornat una resposta vàlida."
        ) from error

    try:
        geometria = dades["features"][0]["geometry"]["coordinates"]
        resum = dades["features"][0]["properties"]["summary"]
        distancia = resum["distance"]
        durada = resum["duration"]
    except (KeyError, IndexError, TypeError) as error:
        raise ErrorServeiRecorregut(
            "La resposta del servei de recorreguts és incompleta."
        ) from error

    def es_numero_finit(valor):
        return (
            isinstance(valor, (int, float))
            and not isinstance(valor, bool)
            and math.isfinite(valor)
        )

    geometria_valida = (
        isinstance(geometria, list)
        and len(geometria) >= 2
        and all(
            isinstance(punt, list)
            and len(punt) == 2
            and all(es_numero_finit(coordenada) for coordenada in punt)
            and -180 <= punt[0] <= 180
            and -90 <= punt[1] <= 90
            for punt in geometria
        )
    )
    if (
        not geometria_valida
        or not es_numero_finit(distancia)
        or not es_numero_finit(durada)
        or distancia < 0
        or durada < 0
    ):
        raise ErrorServeiRecorregut(
            "La resposta del servei de recorreguts no és vàlida."
        )

    return {
        "geometria": geometria,
        "distancia_m": distancia,
        "durada_s": durada,
    }
