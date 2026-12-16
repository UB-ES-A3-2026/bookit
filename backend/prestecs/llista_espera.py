"""Avís als usuaris de la llista d'espera quan un llibre torna a estar disponible (US30).

Un llibre torna a estar disponible a una biblioteca quan en tenia 0 exemplars i en
passa a tenir algun: una devolució rebuda (US9), una comanda cancel·lada o la
biblioteca que n'afegeix al catàleg (US17). Llavors cada usuari de la llista
d'espera del llibre rep una notificació i surt de la llista.
"""

from cataleg.models import LlistaEspera
from prestecs.models import Notificacio
from usuaris.models import Usuari

TEXT_DISPONIBLE = 'El llibre "{titol}" ja està disponible a {biblioteca}. Ja el pots demanar.'


def nom_biblioteca(usuari_biblioteca):
    """Nom de la biblioteca, o el del compte si encara no té el perfil creat."""
    perfil = getattr(usuari_biblioteca, "biblioteca", None)
    return perfil.nom if perfil is not None else usuari_biblioteca.name


def avisa_llista_espera(biblioteca, ids_llibres):
    """Avisa la llista d'espera dels llibres que acaben de tornar a tenir estoc a la biblioteca.

    S'ha de cridar dins de la mateixa transacció que el canvi d'estoc. Només
    s'avisen els usuaris actius amb el rol d'usuari; tots els avisats surten de la
    llista d'aquell llibre. Retorna les notificacions creades.
    """
    ids_llibres = set(ids_llibres)
    if not ids_llibres:
        return []

    entrades = list(
        LlistaEspera.objects.select_for_update(of=("self",))
        .filter(llibre_id__in=ids_llibres, usuari__role=Usuari.Role.USUARI, usuari__is_active=True)
        .select_related("llibre")
        .order_by("data_alta", "pk")
    )
    if not entrades:
        return []

    nom = nom_biblioteca(biblioteca)
    notificacions = Notificacio.objects.bulk_create(
        Notificacio(
            usuari_id=entrada.usuari_id,
            llibre_id=entrada.llibre_id,
            text=TEXT_DISPONIBLE.format(titol=entrada.llibre.titol, biblioteca=nom),
        )
        for entrada in entrades
    )
    LlistaEspera.objects.filter(pk__in=[entrada.pk for entrada in entrades]).delete()
    return notificacions
