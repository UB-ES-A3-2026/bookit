"""Assignació de les comandes preparades als repartidors (US14-T3).

Una comanda preparada (llesta per a recollida, US15) s'assigna al primer forat
lliure d'un repartidor validat. Cada lliurament ocupa `DURADA_LLIURAMENT_MINUTS`
i ha de cabre sencer dins d'una franja de disponibilitat del repartidor, sense
trepitjar els altres lliuraments que ja té aquell dia.

En assignar-la, la comanda entra a la ruta d'aquell dia del repartidor amb dues
parades: la recollida a la biblioteca i el lliurament (US12-T12).

Les comandes de recollida no s'assignen: no les porta cap repartidor, sinó que
l'usuari les recull a la biblioteca (US7-T8, US14-T10).

Les devolucions amb recollida a casa (US9-T3) es reparteixen igual: ocupen un
forat del repartidor i entren a la seva ruta amb dues parades, la recollida a
casa de l'usuari i el lliurament a la biblioteca.
"""

from datetime import datetime, timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from prestecs.models import Comanda, Devolucio, Parada, Ruta
from prestecs.rutes import calcula_i_desaa_ordre_ruta
from usuaris.models import FranjaDisponibilitat, PerfilRepartidor

# Dies, a partir del primer, en què es busca un forat. Amb una setmana es passa
# per tots els dies de la setmana, i per tant per totes les franges.
DIES_A_BUSCAR = 7


def assigna_comanda(comanda, primer_dia=None):
    """Assigna la comanda a un repartidor i li posa el dia i l'hora del lliurament.

    Busca a partir de `primer_dia` (per defecte, demà) el primer dia que algun
    repartidor tingui un forat, i d'aquell dia tria el forat que comença abans.
    Si n'hi ha dos a la mateixa hora, tria el repartidor amb menys lliuraments
    aquell dia.

    També posa la comanda a la ruta del repartidor per a aquell dia
    (`afegeix_a_la_ruta`). Si això falla, la comanda tampoc queda assignada.

    Retorna `True` si l'ha assignada. Si la comanda no està preparada, ja té
    repartidor, és de recollida a la biblioteca o no hi ha cap forat, no la toca i
    retorna `False`.
    """
    primer_dia = primer_dia or timezone.localdate() + timedelta(days=1)
    durada = timedelta(minutes=settings.DURADA_LLIURAMENT_MINUTS)

    with transaction.atomic():
        # Bloquejar els repartidors fa que dues assignacions alhora vagin una
        # darrere l'altra i no posin dues comandes al mateix forat.
        repartidors = list(
            PerfilRepartidor.objects.select_for_update(of=("self",))
            .filter(estat=PerfilRepartidor.Estat.VALIDAT, usuari__is_active=True)
            .order_by("pk")
        )
        actual = Comanda.objects.select_for_update().get(pk=comanda.pk)
        if (
            actual.estat != Comanda.Estat.PREPARADA
            or actual.repartidor_id is not None
            or actual.tipus_lliurament == Comanda.TipusLliurament.RECOLLIDA
        ):
            return False

        for dies in range(DIES_A_BUSCAR):
            dia = primer_dia + timedelta(days=dies)
            forat = millor_forat(repartidors, dia, durada)
            if forat is None:
                continue

            repartidor, inici = forat
            actual.repartidor_id = repartidor.usuari_id
            actual.data_lliurament = dia
            actual.hora_inici_lliurament = inici.time()
            actual.hora_fi_lliurament = (inici + durada).time()
            actual.save(
                update_fields=[
                    "repartidor",
                    "data_lliurament",
                    "hora_inici_lliurament",
                    "hora_fi_lliurament",
                    "actualitzada",
                ]
            )
            afegeix_a_la_ruta(actual)
            for camp in ("repartidor_id", "data_lliurament", "hora_inici_lliurament", "hora_fi_lliurament"):
                setattr(comanda, camp, getattr(actual, camp))
            return True
    return False


def afegeix_a_la_ruta(comanda):
    """Posa una comanda assignada a la ruta del dia del seu repartidor (US12-T12).

    Si el repartidor encara no té ruta per al dia del lliurament, la crea. Hi
    afegeix la recollida a la biblioteca i el lliurament, si encara no hi són, i
    torna a calcular l'ordre de tota la ruta (US12-T2), que segueix l'hora de
    lliurament de cada comanda.

    Si la comanda es torna a planificar (US13-T3, US13-T12) i cau a la mateixa
    ruta on ja era, les seves parades fallides o cancel·lades tornen a estar
    pendents: una ruta només pot tenir una parada de cada tipus per comanda.
    """
    # Es crida des de `assigna_comanda`, amb els repartidors bloquejats: dues
    # assignacions no poden afegir parades a la mateixa ruta alhora.
    ruta, _ = Ruta.objects.get_or_create(
        repartidor_id=comanda.repartidor_id, data=comanda.data_lliurament
    )

    # Ordre provisional al final de la ruta: no pot coincidir amb cap altre.
    seguent = (ruta.parades.aggregate(Max("ordre"))["ordre__max"] or 0) + 1
    for posicio, tipus in enumerate((Parada.Tipus.RECOLLIDA, Parada.Tipus.LLIVRAMENT)):
        parada, creada = Parada.objects.get_or_create(
            ruta=ruta, comanda=comanda, tipus=tipus, defaults={"ordre": seguent + posicio}
        )
        if not creada and parada.estat in (Parada.Estat.FALLIDA, Parada.Estat.CANCELLADA):
            parada.estat = Parada.Estat.PENDENT
            parada.motiu = ""
            parada.save(update_fields=["estat", "motiu"])

    calcula_i_desaa_ordre_ruta(ruta)
    return ruta


def assigna_pendents(primer_dia=None):
    """Prova d'assignar totes les comandes a domicili preparades que encara no tenen repartidor.

    Les més antigues van primer. Retorna quantes s'han assignat i quantes no. Les
    comandes de recollida no hi compten, perquè no s'assignen mai.
    """
    assignades = sense_repartidor = 0
    pendents = Comanda.objects.filter(
        estat=Comanda.Estat.PREPARADA,
        repartidor__isnull=True,
        tipus_lliurament=Comanda.TipusLliurament.DOMICILI,
    ).order_by("creada", "id")
    for comanda in pendents:
        if assigna_comanda(comanda, primer_dia):
            assignades += 1
        else:
            sense_repartidor += 1
    return assignades, sense_repartidor


def millor_forat(repartidors, dia, durada):
    """Retorna el repartidor i l'hora d'inici del primer forat del dia, o `None`."""
    franges = {}
    for franja in FranjaDisponibilitat.objects.filter(repartidor__in=repartidors, dia=dia.weekday()):
        franges.setdefault(franja.repartidor_id, []).append(franja)

    ocupats = forats_ocupats(repartidors, dia)

    candidats = []
    for repartidor in repartidors:
        franges_seves = sorted(franges.get(repartidor.pk, []), key=lambda franja: franja.hora_inici)
        ocupats_seus = sorted(ocupats.get(repartidor.usuari_id, []))
        inici = primer_forat(dia, franges_seves, ocupats_seus, durada)
        if inici is not None:
            candidats.append((inici, len(ocupats_seus), repartidor.pk, repartidor))

    if not candidats:
        return None
    inici, _, _, repartidor = min(candidats, key=lambda candidat: candidat[:3])
    return repartidor, inici


def forats_ocupats(repartidors, dia):
    """Hores que cada repartidor ja té ocupades aquell dia, per usuari del repartidor.

    Hi compten els lliuraments de comandes i les recollides de devolucions a casa
    (US9-T3), menys les cancel·lades.
    """
    ocupats = {}
    lliuraments = (
        Comanda.objects.filter(repartidor__perfil_repartidor__in=repartidors, data_lliurament=dia)
        .exclude(estat=Comanda.Estat.CANCELLADA)
        .exclude(hora_inici_lliurament__isnull=True)
        .values_list("repartidor_id", "hora_inici_lliurament", "hora_fi_lliurament")
    )
    recollides = (
        Devolucio.objects.filter(repartidor__perfil_repartidor__in=repartidors, data_recollida=dia)
        .exclude(estat=Devolucio.Estat.CANCELLADA)
        .exclude(hora_inici_recollida__isnull=True)
        .values_list("repartidor_id", "hora_inici_recollida", "hora_fi_recollida")
    )
    for repartidor, inici, fi in [*lliuraments, *recollides]:
        ocupats.setdefault(repartidor, []).append(
            (datetime.combine(dia, inici), datetime.combine(dia, fi))
        )
    return ocupats


def assigna_devolucio(devolucio, primer_dia=None):
    """Assigna la recollida a casa d'una devolució a un repartidor (US9-T3).

    Fa el mateix que `assigna_comanda`: busca el primer forat a partir de
    `primer_dia` (per defecte, demà), hi posa la devolució i l'afegeix a la ruta
    d'aquell dia del repartidor. Retorna `True` si l'ha assignada. Si no és una
    recollida a casa programada, ja té repartidor o no hi ha cap forat, no la toca i
    retorna `False`.
    """
    primer_dia = primer_dia or timezone.localdate() + timedelta(days=1)
    durada = timedelta(minutes=settings.DURADA_LLIURAMENT_MINUTS)

    with transaction.atomic():
        repartidors = list(
            PerfilRepartidor.objects.select_for_update(of=("self",))
            .filter(estat=PerfilRepartidor.Estat.VALIDAT, usuari__is_active=True)
            .order_by("pk")
        )
        actual = Devolucio.objects.select_for_update().get(pk=devolucio.pk)
        if (
            actual.estat != Devolucio.Estat.PROGRAMADA
            or actual.tipus != Devolucio.Tipus.DOMICILI
            or actual.repartidor_id is not None
        ):
            return False

        for dies in range(DIES_A_BUSCAR):
            dia = primer_dia + timedelta(days=dies)
            forat = millor_forat(repartidors, dia, durada)
            if forat is None:
                continue

            repartidor, inici = forat
            actual.repartidor_id = repartidor.usuari_id
            actual.data_recollida = dia
            actual.hora_inici_recollida = inici.time()
            actual.hora_fi_recollida = (inici + durada).time()
            actual.save(
                update_fields=["repartidor", "data_recollida", "hora_inici_recollida", "hora_fi_recollida"]
            )
            afegeix_devolucio_a_la_ruta(actual)
            for camp in ("repartidor_id", "data_recollida", "hora_inici_recollida", "hora_fi_recollida"):
                setattr(devolucio, camp, getattr(actual, camp))
            return True
    return False


def afegeix_devolucio_a_la_ruta(devolucio):
    """Posa una devolució assignada a la ruta del dia del seu repartidor (US9-T3).

    Com `afegeix_a_la_ruta`, però amb les parades de la devolució: primer la
    recollida a casa de l'usuari i després el lliurament a la biblioteca.
    """
    ruta, _ = Ruta.objects.get_or_create(
        repartidor_id=devolucio.repartidor_id, data=devolucio.data_recollida
    )
    seguent = (ruta.parades.aggregate(Max("ordre"))["ordre__max"] or 0) + 1
    for posicio, tipus in enumerate((Parada.Tipus.RECOLLIDA, Parada.Tipus.LLIVRAMENT)):
        parada, creada = Parada.objects.get_or_create(
            ruta=ruta, devolucio=devolucio, tipus=tipus, defaults={"ordre": seguent + posicio}
        )
        if not creada and parada.estat in (Parada.Estat.FALLIDA, Parada.Estat.CANCELLADA):
            parada.estat = Parada.Estat.PENDENT
            parada.motiu = ""
            parada.save(update_fields=["estat", "motiu"])

    calcula_i_desaa_ordre_ruta(ruta)
    return ruta


def assigna_devolucions_pendents(primer_dia=None):
    """Prova d'assignar les recollides a casa programades que encara no tenen repartidor.

    Les més antigues van primer. Retorna quantes s'han assignat i quantes no.
    """
    assignades = sense_repartidor = 0
    pendents = Devolucio.objects.filter(
        estat=Devolucio.Estat.PROGRAMADA,
        tipus=Devolucio.Tipus.DOMICILI,
        repartidor__isnull=True,
    ).order_by("creada", "id")
    for devolucio in pendents:
        if assigna_devolucio(devolucio, primer_dia):
            assignades += 1
        else:
            sense_repartidor += 1
    return assignades, sense_repartidor


def primer_forat(dia, franges, ocupats, durada):
    """Primera hora del dia en què cap un lliurament sencer dins d'alguna franja.

    `franges` van ordenades per hora d'inici i `ocupats` són els lliuraments que
    el repartidor ja té aquell dia, ordenats, com a parelles (inici, fi).
    """
    for franja in franges:
        inici = datetime.combine(dia, franja.hora_inici)
        for ocupat_inici, ocupat_fi in ocupats:
            if inici + durada <= ocupat_inici:
                break
            if inici < ocupat_fi:
                inici = ocupat_fi
        if franja.cobreix(inici, inici + durada):
            return inici
    return None
