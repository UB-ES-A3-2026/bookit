"""Esborrat del compte d'un usuari lector (US31-T3). Contracte a `docs/api-auth.md`.

Esborrar el compte l'anonimitza: el registre de l'usuari no s'elimina, perquè les
comandes, els préstecs i les devolucions passades en depenen i les biblioteques
els han de poder continuar consultant. Se'n treuen les dades personals, es
desactiva i ja no s'hi pot iniciar sessió. El correu i el carnet queden lliures
per a un registre nou.
"""

from django.db import transaction

from cataleg.models import LlistaEspera
from prestecs.models import Comanda, Devolucio, Prestec
from usuaris.models import Adreca, Usuari

NOM_ESBORRAT = "Compte esborrat"
AMB_PRESTECS = "No pots esborrar el compte mentre tinguis llibres en préstec. Torna'ls primer."
AMB_COMANDES = (
    "No pots esborrar el compte mentre tinguis comandes en curs. "
    "Espera que t'arribin o cancel·la-les primer."
)
ESTATS_EN_CURS = (Comanda.Estat.REBUDA, Comanda.Estat.PREPARADA, Comanda.Estat.EN_CAMI)


class CompteNoEsborrable(Exception):
    """El compte té préstecs o comandes en curs. `motiu` és el text per a l'usuari."""

    def __init__(self, motiu):
        super().__init__(motiu)
        self.motiu = motiu


def motiu_per_no_esborrar(usuari):
    """Retorna per què no es pot esborrar el compte, o `None` si es pot."""
    if Prestec.objects.filter(usuari=usuari, data_devolucio__isnull=True).exists():
        return AMB_PRESTECS
    if Comanda.objects.filter(usuari=usuari, estat__in=ESTATS_EN_CURS).exists():
        return AMB_COMANDES
    return None


def esborra_compte(usuari):
    """Anonimitza i desactiva el compte de `usuari`.

    Tot passa en una transacció i amb la fila de l'usuari bloquejada, de manera
    que dues peticions alhora no l'esborren dues vegades. Llança
    `CompteNoEsborrable` si té préstecs o comandes en curs, i aleshores no canvia
    res.
    """
    with transaction.atomic():
        usuari = Usuari.objects.select_for_update().get(pk=usuari.pk)
        motiu = motiu_per_no_esborrar(usuari)
        if motiu:
            raise CompteNoEsborrable(motiu)

        Adreca.objects.filter(usuari=usuari).delete()
        LlistaEspera.objects.filter(usuari=usuari).delete()
        # L'historial es conserva per a les biblioteques, però sense saber on vivia.
        Comanda.objects.filter(usuari=usuari).update(
            adreca_lliurament="", latitud_lliurament=None, longitud_lliurament=None
        )
        Devolucio.objects.filter(usuari=usuari).update(
            adreca_recollida="", latitud_recollida=None, longitud_recollida=None
        )

        usuari.name = NOM_ESBORRAT
        # Valors únics que no són dades de ningú: el correu i el carnet originals
        # queden lliures, i el domini `.invalid` no pot rebre correu.
        usuari.email = f"esborrat-{usuari.pk}@esborrat.invalid"
        usuari.library_card_number = f"esborrat-{usuari.pk}"
        usuari.address = ""
        usuari.is_active = False
        usuari.set_unusable_password()
        usuari.save(
            update_fields=[
                "name",
                "email",
                "library_card_number",
                "address",
                "is_active",
                "password",
            ]
        )
        return usuari
