import time

from django.core.management.base import BaseCommand
from django.db.models import Q

from usuaris.models import Biblioteca


class Command(BaseCommand):
    help = (
        "Calcula les coordenades de les biblioteques que tenen adreça però encara "
        "no tenen coordenades (US28)."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--totes",
            action="store_true",
            help="Recalcula totes les biblioteques amb adreça, també les que ja en tenen.",
        )
        parser.add_argument(
            "--pausa",
            type=float,
            default=1.0,
            help="Segons d'espera entre peticions al geocodificador (per defecte, 1).",
        )

    def handle(self, *args, **options):
        biblioteques = Biblioteca.objects.exclude(carrer="")
        if not options["totes"]:
            biblioteques = biblioteques.filter(
                Q(latitud__isnull=True) | Q(longitud__isnull=True)
            )
        biblioteques = biblioteques.order_by("id")

        processades = 0
        no_trobades = []
        for biblioteca in biblioteques.iterator():
            if processades and options["pausa"]:
                time.sleep(options["pausa"])
            if not biblioteca.calcula_coordenades():
                no_trobades.append(biblioteca.nom)
            processades += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Biblioteques processades: {processades}. "
                f"Amb coordenades: {processades - len(no_trobades)}."
            )
        )
        for nom in no_trobades:
            self.stdout.write(
                self.style.WARNING(
                    f"No s'ha trobat l'adreça de {nom}: revisa-la a l'admin."
                )
            )
