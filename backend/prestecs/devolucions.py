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
from prestecs.models import Devolucio, Notificacio, Prestec

Estat = Devolucio.Estat

TEXT_PROGRAMADA_BIBLIOTECA = "Has programat la devolució. Porta els llibres a {biblioteca}."
TEXT_PROGRAMADA_DOMICILI = (
    "Has programat la devolució. Un repartidor passarà a recollir els llibres per casa teva."
)
TEXT_CANCELLADA = "Has cancel·lat la devolució."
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
    return devolucio


def cancella_devolucio(devolucio):
    """Cancel·la una devolució que encara no s'ha recollit. Els préstecs continuen oberts."""
    with transaction.atomic():
        actual = Devolucio.objects.select_for_update().get(pk=devolucio.pk)
        if actual.estat != Estat.PROGRAMADA:
            raise DevolucioNoCancellable(actual.estat)
        actual.estat = Estat.CANCELLADA
        actual.save(update_fields=["estat"])
        notifica_devolucio(actual, TEXT_CANCELLADA)
    devolucio.estat = actual.estat
    return devolucio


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
