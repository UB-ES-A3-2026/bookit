"""Ordre per assignar a repartidors les comandes preparades que encara no en tenen (US14).

També assigna les recollides a casa de devolucions que encara no tenen repartidor
(US9-T3).
"""

from django.core.management.base import BaseCommand

from prestecs.assignacio import assigna_devolucions_pendents, assigna_pendents


class Command(BaseCommand):
    help = (
        "Assigna a un repartidor les comandes preparades i les recollides de "
        "devolucions que encara no en tenen."
    )

    def handle(self, *args, **options):
        assignades, sense_repartidor = assigna_pendents()
        self.stdout.write(f"Comandes assignades: {assignades}. Sense repartidor disponible: {sense_repartidor}.")

        assignades, sense_repartidor = assigna_devolucions_pendents()
        # Només si n'hi havia cap, perquè la sortida de sempre no canviï.
        if assignades or sense_repartidor:
            self.stdout.write(
                f"Recollides de devolucions assignades: {assignades}. "
                f"Sense repartidor disponible: {sense_repartidor}."
            )
