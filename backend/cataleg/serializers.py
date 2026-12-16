from django.db import IntegrityError, transaction
from rest_framework import serializers

from cataleg.models import ExemplarBiblioteca, Llibre
from prestecs.llista_espera import avisa_llista_espera
from cataleg.validacions import (
    ISBN_INVALID,
    PORTADA_MAX_LENGTH,
    es_isbn_valid,
    normalitza_isbn,
    valida_portada,
)


class LlibreCercaSerializer(serializers.ModelSerializer):
    disponible = serializers.BooleanField(read_only=True)
    mitjana_valoracions = serializers.FloatField(
        source="mitjana_valoracions_cerca",
        read_only=True,
        allow_null=True,
    )
    nombre_valoracions = serializers.IntegerField(
        source="nombre_valoracions_cerca",
        read_only=True,
    )

    class Meta:
        model = Llibre
        fields = [
            "id",
            "titol",
            "autor",
            "isbn",
            "portada",
            "disponible",
            "mitjana_valoracions",
            "nombre_valoracions",
        ]


class LlibreDetallSerializer(LlibreCercaSerializer):
    """Fitxa d'un llibre (US32-T2): les dades de la cerca i la valoració de qui la mira.

    `la_meva_valoracio` és la puntuació de l'usuari autenticat o `null`, i
    `pot_valorar` diu si és un lector que ha tornat el llibre.
    """

    la_meva_valoracio = serializers.IntegerField(read_only=True, allow_null=True)
    pot_valorar = serializers.BooleanField(read_only=True)

    class Meta(LlibreCercaSerializer.Meta):
        fields = [*LlibreCercaSerializer.Meta.fields, "la_meva_valoracio", "pot_valorar"]


CAMPS_OBLIGATORIS = "Omple tots els camps obligatoris per continuar"
LLIBRE_JA_AL_CATALEG = "Aquest llibre ja és al teu catàleg, actualitza'n els exemplars"
ERRORS_OBLIGATORI = {
    "required": CAMPS_OBLIGATORIS,
    "blank": CAMPS_OBLIGATORIS,
    "null": CAMPS_OBLIGATORIS,
}


class EnterObligatori(serializers.IntegerField):
    """Enter obligatori que, com els camps de text, tracta `""` i els espais com un camp buit."""

    def to_internal_value(self, data):
        if isinstance(data, str) and not data.strip():
            self.fail("blank")
        return super().to_internal_value(data)


class LlibreCatalegSerializer(serializers.Serializer):
    """Llibre del catàleg d'una biblioteca (US17-T3). Contracte a `docs/api-cataleg.md`.

    Treballa amb la fila `ExemplarBiblioteca` de la biblioteca autenticada, que es
    rep a `context["request"].user`, i la mostra amb les dades del llibre.
    """

    id = serializers.IntegerField(read_only=True)
    titol = serializers.CharField(max_length=255, error_messages=ERRORS_OBLIGATORI)
    autor = serializers.CharField(max_length=255, error_messages=ERRORS_OBLIGATORI)
    isbn = serializers.CharField(error_messages=ERRORS_OBLIGATORI)
    portada = serializers.CharField(
        max_length=PORTADA_MAX_LENGTH,
        required=False,
        allow_blank=True,
        default="",
        validators=[valida_portada],
    )
    exemplars = EnterObligatori(min_value=1, error_messages=ERRORS_OBLIGATORI)

    def to_representation(self, exemplar):
        llibre = exemplar.llibre
        return {
            "id": llibre.id,
            "titol": llibre.titol,
            "autor": llibre.autor,
            "isbn": llibre.isbn,
            "portada": llibre.portada,
            "exemplars": exemplar.quantitat,
        }

    def validate_isbn(self, valor):
        if not es_isbn_valid(valor):
            raise serializers.ValidationError(ISBN_INVALID)
        isbn = normalitza_isbn(valor)
        biblioteca = self.context["request"].user
        if ExemplarBiblioteca.objects.filter(
            biblioteca=biblioteca, llibre__isbn=isbn
        ).exists():
            raise serializers.ValidationError(LLIBRE_JA_AL_CATALEG)
        return isbn

    def create(self, validated_data):
        """Afegeix el llibre al catàleg i reaprofita el `Llibre` si ja existeix per l'ISBN.

        Si el llibre ja existeix, se'n mantenen les dades desades (P2 del contracte).
        """
        biblioteca = self.context["request"].user
        llibre, _ = Llibre.objects.get_or_create(
            isbn=validated_data["isbn"],
            defaults={
                "titol": validated_data["titol"],
                "autor": validated_data["autor"],
                "portada": validated_data["portada"],
            },
        )
        try:
            with transaction.atomic():
                exemplar = ExemplarBiblioteca.objects.create(
                    llibre=llibre,
                    biblioteca=biblioteca,
                    quantitat=validated_data["exemplars"],
                )
                # Si en té algun, el llibre ja està disponible en aquesta biblioteca (US30).
                if exemplar.quantitat > 0:
                    avisa_llista_espera(biblioteca, [llibre.pk])
                return exemplar
        except IntegrityError:
            # Dues peticions iguals alhora: la segona topa amb la restricció única.
            raise serializers.ValidationError({"isbn": [LLIBRE_JA_AL_CATALEG]})


class EdicioLlibreCatalegSerializer(LlibreCatalegSerializer):
    """Edita les dades d'un llibre del catàleg (US17-T4). Contracte a `docs/api-cataleg.md`.

    Rep la fila `ExemplarBiblioteca` de la biblioteca i canvia el `Llibre`, que és
    compartit entre biblioteques (P2). L'ISBN (P3) i els exemplars no s'editen aquí:
    si s'envien, s'ignoren.
    """

    isbn = None
    exemplars = None

    def update(self, exemplar, validated_data):
        llibre = exemplar.llibre
        for camp, valor in validated_data.items():
            setattr(llibre, camp, valor)
        llibre.save(update_fields=list(validated_data))
        return exemplar


class ExemplarsCatalegSerializer(LlibreCatalegSerializer):
    """Canvia el nombre total d'exemplars d'un llibre del catàleg (US17-T4).

    Amb 0 el llibre continua al catàleg, però sense cap exemplar disponible. Si en
    tenia 0 i n'hi posa algun, s'avisa la llista d'espera del llibre (US30).
    """

    titol = None
    autor = None
    isbn = None
    portada = None
    exemplars = EnterObligatori(min_value=0, error_messages=ERRORS_OBLIGATORI)

    def update(self, exemplar, validated_data):
        with transaction.atomic():
            # Es bloqueja per saber quants n'hi havia just abans del canvi.
            anterior = ExemplarBiblioteca.objects.select_for_update().get(pk=exemplar.pk).quantitat
            exemplar.quantitat = validated_data["exemplars"]
            exemplar.save(update_fields=["quantitat"])
            if anterior == 0 and exemplar.quantitat > 0:
                avisa_llista_espera(exemplar.biblioteca, [exemplar.llibre_id])
        return exemplar

class BibliotecaAmbEstocSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    nom = serializers.CharField(read_only=True)
    carrer = serializers.CharField(read_only=True)
    numero_porta = serializers.CharField(read_only=True)
    latitud = serializers.FloatField(read_only=True, allow_null=True)
    longitud = serializers.FloatField(read_only=True, allow_null=True)
    exemplars = serializers.IntegerField(read_only=True)
    distancia_km = serializers.FloatField(read_only=True, required=False)

    def to_representation(self, exemplar):
        usuari_biblioteca = exemplar.biblioteca
        biblioteca = usuari_biblioteca.biblioteca

        dades = {
            "id": usuari_biblioteca.id,
            "nom": biblioteca.nom,
            "carrer": biblioteca.carrer,
            "numero_porta": biblioteca.numero_porta,
            "latitud": (
                float(biblioteca.latitud)
                if biblioteca.latitud is not None
                else None
            ),
            "longitud": (
                float(biblioteca.longitud)
                if biblioteca.longitud is not None
                else None
            ),
            "exemplars": exemplar.quantitat,
        }

        if hasattr(exemplar, "distancia_km"):
            dades["distancia_km"] = exemplar.distancia_km

        return dades

class EntradaLlistaEsperaSerializer(serializers.Serializer):
    llibre = serializers.IntegerField(source="llibre_id", read_only=True)
    data_alta = serializers.DateTimeField(read_only=True)


class LlibreLlistaEsperaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Llibre
        fields = ("id", "titol", "autor", "portada")


class MevaLlistaEsperaSerializer(serializers.Serializer):
    """Un llibre de la llista d'espera de l'usuari (US30-T2)."""

    llibre = LlibreLlistaEsperaSerializer(read_only=True)
    data_alta = serializers.DateTimeField(read_only=True)


PUNTUACIO_INVALIDA = "La puntuació ha de ser un nombre enter de l'1 al 5."


class ValoracioSerializer(serializers.Serializer):
    """Valoració d'un llibre per part de l'usuari (US32-T1).

    Només porta la puntuació: el llibre surt de la ruta i l'usuari, del token.
    """

    llibre = serializers.IntegerField(source="llibre_id", read_only=True)
    puntuacio = serializers.IntegerField(
        min_value=1,
        max_value=5,
        error_messages={
            "required": PUNTUACIO_INVALIDA,
            "null": PUNTUACIO_INVALIDA,
            "invalid": PUNTUACIO_INVALIDA,
            "min_value": PUNTUACIO_INVALIDA,
            "max_value": PUNTUACIO_INVALIDA,
            "max_string_length": PUNTUACIO_INVALIDA,
        },
    )
