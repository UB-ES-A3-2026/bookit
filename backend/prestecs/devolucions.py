"""Devolució dels llibres en préstec (US9).

L'usuari programa la devolució d'un o més préstecs d'una biblioteca: o porta els
llibres a la biblioteca o un repartidor els recull a casa seva. Mentre no s'han
recollit, la pot cancel·lar. Quan la biblioteca rep els llibres, els préstecs es
tanquen i els exemplars tornen a l'estoc.
"""

from collections import Counter

from django.db import transaction
from django.db.models import F
from django.utils import timezone

from cataleg.models import ExemplarBiblioteca
from prestecs.llista_espera import avisa_llista_espera
from prestecs.models import Devolucio, Notificacio, Parada, Prestec
from usuaris.geocodificacio import geocodifica_text
from usuaris.models import Usuari

Estat = Devolucio.Estat

TEXT_PROGRAMADA_BIBLIOTECA = "Has programat la devolució. Porta els llibres a {biblioteca}."
TEXT_PROGRAMADA_DOMICILI = (
    "Has programat la devolució. Un repartidor passarà a recollir els llibres per casa teva."
)
TEXT_CANCELLADA = "Has cancel·lat la devolució."
TEXT_RECOLLIDA = "El repartidor ha recollit els llibres i els porta a la biblioteca."
TEXT_REBUDA = "La biblioteca ha rebut els llibres que has tornat."


class PrestecsJaProgramats(Exception):
    """Algun dels préstecs ja té una devolució en curs."""

    def __init__(self, ids_prestecs):
        super().__init__(ids_prestecs)
        self.ids_prestecs = ids_prestecs


class DevolucioNoCancellable(Exception):
    """La devolució ja no es pot cancel·lar: està cancel·lada o els llibres ja s'han recollit."""

    def __init__(self, estat_actual):
        super().__init__(estat_actual)
        self.estat_actual = estat_actual


class DevolucioNoRebible(Exception):
    """La biblioteca no pot rebre la devolució en l'estat en què està."""

    def __init__(self, devolucio):
        super().__init__(devolucio.estat)
        self.estat_actual = devolucio.estat
        self.tipus = devolucio.tipus


def notifica_devolucio(devolucio, text):
    return Notificacio.objects.create(usuari_id=devolucio.usuari_id, devolucio=devolucio, text=text)


def programa_devolucio(usuari, prestecs, tipus, adreca_recollida=""):
    """Programa la devolució dels préstecs, que han de ser de l'usuari i d'una biblioteca.

    Els préstecs es bloquegen mentre es comprova que cap no té ja una devolució en
    curs, perquè dues peticions alhora no en programin dues dels mateixos llibres.
    Llança `PrestecsJaProgramats` amb els que ja en tenen.

    Si és una recollida a casa, es geocodifica l'adreça per al mapa i s'assigna a
    un repartidor (US9-T3). Si no hi ha cap forat, es queda programada sense
    repartidor fins que l'ordre `assigna_comandes` la pugui assignar.
    """
    with transaction.atomic():
        ids = [prestec.pk for prestec in prestecs]
        list(Prestec.objects.select_for_update().filter(pk__in=ids).order_by("pk"))
        ja_programats = sorted(
            Prestec.objects.filter(
                pk__in=ids, devolucions__estat__in=Devolucio.ESTATS_ACTIUS
            ).values_list("pk", flat=True)
        )
        if ja_programats:
            raise PrestecsJaProgramats(ja_programats)

        devolucio = Devolucio.objects.create(
            usuari=usuari,
            biblioteca_id=prestecs[0].biblioteca_id,
            tipus=tipus,
            adreca_recollida=adreca_recollida if tipus == Devolucio.Tipus.DOMICILI else "",
        )
        devolucio.prestecs.set(prestecs)

        if tipus == Devolucio.Tipus.BIBLIOTECA:
            text = TEXT_PROGRAMADA_BIBLIOTECA.format(
                biblioteca=prestecs[0].biblioteca.biblioteca.nom
            )
        else:
            text = TEXT_PROGRAMADA_DOMICILI
        notifica_devolucio(devolucio, text)

    if tipus == Devolucio.Tipus.DOMICILI:
        # Fora de la transacció: la geocodificació fa una petició i pot trigar.
        desa_coordenades_recollida(devolucio)
        from prestecs.assignacio import assigna_devolucio

        assigna_devolucio(devolucio)
    return devolucio


def desa_coordenades_recollida(devolucio):
    """Geocodifica l'adreça de recollida per al mapa de la ruta. Retorna si s'han trobat."""
    coordenades = None
    if devolucio.adreca_recollida.strip():
        coordenades = geocodifica_text(f"{devolucio.adreca_recollida}, Catalunya, Espanya")
    devolucio.latitud_recollida, devolucio.longitud_recollida = coordenades or (None, None)
    devolucio.save(update_fields=["latitud_recollida", "longitud_recollida"])
    return coordenades is not None


def cancella_devolucio(devolucio):
    """Cancel·la una devolució que encara no s'ha recollit. Els préstecs continuen oberts.

    Si era una recollida a casa, les seves parades pendents es cancel·len i surten de
    la ruta del repartidor, i el forat que ocupava queda lliure.
    """
    with transaction.atomic():
        actual = Devolucio.objects.select_for_update().get(pk=devolucio.pk)
        if actual.estat != Estat.PROGRAMADA:
            raise DevolucioNoCancellable(actual.estat)
        actual.estat = Estat.CANCELLADA
        actual.save(update_fields=["estat"])
        Parada.objects.filter(devolucio=actual, estat=Parada.Estat.PENDENT).update(
            estat=Parada.Estat.CANCELLADA
        )
        notifica_devolucio(actual, TEXT_CANCELLADA)
    devolucio.estat = actual.estat
    return devolucio


class ParadaDevolucioNoValida(Exception):
    """La devolució no permet completar aquesta parada (US9-T3)."""

    def __init__(self, missatge="La devolució no permet completar aquesta parada."):
        super().__init__(missatge)


def completa_parada_devolucio(parada, repartidor):
    """Fa el que toca a la devolució quan el repartidor completa una de les seves parades.

    Es crida des de `completa_parada`, dins de la seva transacció. Completar la
    recollida a casa passa la devolució a "recollida" i avisa l'usuari. Completar el
    lliurament a la biblioteca no canvia la devolució: és la biblioteca qui confirma
    que ha rebut els llibres (US9-T2).
    """
    devolucio = Devolucio.objects.select_for_update().get(pk=parada.devolucio_id)
    if devolucio.estat == Estat.CANCELLADA:
        raise ParadaDevolucioNoValida()

    if parada.tipus == Parada.Tipus.RECOLLIDA:
        if devolucio.estat != Estat.PROGRAMADA:
            raise ParadaDevolucioNoValida()
        devolucio.estat = Estat.RECOLLIDA
        devolucio.save(update_fields=["estat"])
        notifica_devolucio(devolucio, TEXT_RECOLLIDA)
    elif devolucio.estat == Estat.PROGRAMADA:
        raise ParadaDevolucioNoValida(
            "Primer has de completar la recollida d'aquesta devolució a casa de l'usuari."
        )
    parada.devolucio = devolucio


def falla_parada_devolucio(parada):
    """Fa el que toca a la devolució quan una de les seves parades falla (US9-T3).

    Es crida des de `fallar_parada`, dins de la seva transacció. Si falla la
    recollida a casa, la devolució continua programada: les altres parades es
    cancel·len i es busca un altre forat, com amb les comandes (US13-T12). Si falla el
    lliurament a la biblioteca, el repartidor ja té els llibres i la devolució
    continua recollida: la biblioteca la rebrà quan li arribin.
    """
    devolucio = Devolucio.objects.select_for_update().get(pk=parada.devolucio_id)
    if parada.tipus != Parada.Tipus.RECOLLIDA or devolucio.estat != Estat.PROGRAMADA:
        return

    Parada.objects.filter(devolucio=devolucio, estat=Parada.Estat.PENDENT).exclude(
        pk=parada.pk
    ).update(estat=Parada.Estat.CANCELLADA)
    devolucio.repartidor = None
    devolucio.data_recollida = None
    devolucio.hora_inici_recollida = None
    devolucio.hora_fi_recollida = None
    devolucio.save(
        update_fields=["repartidor", "data_recollida", "hora_inici_recollida", "hora_fi_recollida"]
    )
    from prestecs.assignacio import assigna_devolucio

    assigna_devolucio(devolucio)


def pot_rebre(devolucio):
    """La biblioteca la pot rebre si l'usuari porta els llibres o si el repartidor ja els ha recollit."""
    if devolucio.estat == Estat.RECOLLIDA:
        return True
    return devolucio.estat == Estat.PROGRAMADA and devolucio.tipus == Devolucio.Tipus.BIBLIOTECA


def rep_devolucio(devolucio, avui=None):
    """La biblioteca rep els llibres: tanca els préstecs i torna els exemplars a l'estoc.

    Llança `DevolucioNoRebible` si està cancel·lada, ja s'ha rebut o és una
    recollida a casa que el repartidor encara no ha fet.
    """
    avui = avui or timezone.localdate()
    with transaction.atomic():
        actual = Devolucio.objects.select_for_update().get(pk=devolucio.pk)
        if not pot_rebre(actual):
            raise DevolucioNoRebible(actual)

        prestecs = list(actual.prestecs.select_for_update().order_by("pk"))
        Prestec.objects.filter(pk__in=[prestec.pk for prestec in prestecs]).update(data_devolucio=avui)
        retorna_a_l_estoc(actual.biblioteca_id, Counter(prestec.llibre_id for prestec in prestecs))

        actual.estat = Estat.REBUDA
        actual.save(update_fields=["estat"])
        notifica_devolucio(actual, TEXT_REBUDA)
    devolucio.estat = actual.estat
    return devolucio


def retorna_a_l_estoc(id_biblioteca, quantitats_per_llibre):
    """Suma els exemplars tornats a l'estoc de la biblioteca.

    Bloqueja per llibre, en el mateix ordre que en confirmar o cancel·lar una
    comanda, perquè no s'esperin mútuament. Si la biblioteca ha tret el llibre del
    catàleg mentre era en préstec, el torna a afegir amb els exemplars rebuts.

    Els llibres que la biblioteca no tenia disponibles avisen la seva llista
    d'espera (US30).
    """
    exemplars = {
        exemplar.llibre_id: exemplar
        for exemplar in ExemplarBiblioteca.objects.select_for_update()
        .filter(biblioteca_id=id_biblioteca, llibre_id__in=quantitats_per_llibre)
        .order_by("llibre_id")
    }
    for id_llibre, quantitat in sorted(quantitats_per_llibre.items()):
        if id_llibre in exemplars:
            ExemplarBiblioteca.objects.filter(pk=exemplars[id_llibre].pk).update(
                quantitat=F("quantitat") + quantitat
            )
        else:
            ExemplarBiblioteca.objects.create(
                biblioteca_id=id_biblioteca, llibre_id=id_llibre, quantitat=quantitat
            )

    disponibles = [
        id_llibre
        for id_llibre in quantitats_per_llibre
        if id_llibre not in exemplars or exemplars[id_llibre].quantitat == 0
    ]
    avisa_llista_espera(Usuari.objects.get(pk=id_biblioteca), disponibles)
