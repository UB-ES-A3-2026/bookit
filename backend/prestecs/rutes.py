from datetime import time
from heapq import heappop, heappush
from itertools import count

from django.db import transaction

from prestecs.models import Comanda, Devolucio, Parada, Ruta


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
