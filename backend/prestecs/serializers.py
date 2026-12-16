from django.conf import settings
from rest_framework import serializers

from cataleg.models import Llibre
from prestecs.models import Comanda, Devolucio, Notificacio, Pagament, Prestec
from usuaris.adreces import adreca_per_defecte
from usuaris.models import Usuari

# Missatges del contracte (docs/api-comandes.md). Els del límit i l'estoc són
# literals dels criteris d'acceptació de la US6.
CAMP_OBLIGATORI = "Aquest camp és obligatori."
LLISTA_BUIDA = "Afegeix almenys un llibre a la comanda."
LLIBRE_REPETIT = "Un llibre no pot sortir dues vegades a la mateixa comanda."
BIBLIOTECA_INEXISTENT = "La biblioteca no existeix."
LLIBRE_INEXISTENT = "Algun dels llibres no existeix."
LIMIT_SUPERAT = "Has superat el límit de llibres per aquesta comanda, elimina un per continuar"
SENSE_ESTOC = "Aquest llibre no te estoc en aquest moment. Pots apuntar-te a la llista d'espera"
TIPUS_LLIURAMENT_INVALID = "Tria lliurament a domicili o recollida a la biblioteca."
ADRECA_OBLIGATORIA = "Indica l'adreça de lliurament."
RECOLLIDA_SENSE_PAGAMENT = "Les comandes de recollida a la biblioteca no tenen cap pagament."

ERRORS_OBLIGATORI = {"required": CAMP_OBLIGATORI, "null": CAMP_OBLIGATORI}


class LlibreComandaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Llibre
        fields = ("id", "titol", "autor", "portada")


class ComandaSerializer(serializers.ModelSerializer):
    """Format d'una comanda a les respostes de l'API."""

    biblioteca = serializers.SerializerMethodField()
    llibres = serializers.SerializerMethodField()

    class Meta:
        model = Comanda
        fields = (
            "id",
            "estat",
            "biblioteca",
            "llibres",
            "tipus_lliurament",
            "adreca_lliurament",
            "cost_enviament",
            "data_lliurament",
            "creada",
        )

    def get_biblioteca(self, comanda):
        return {"id": comanda.biblioteca_id, "nom": comanda.biblioteca.biblioteca.nom}

    def get_llibres(self, comanda):
        # `all()` aprofita les línies ja carregades amb `prefetch_related` a les llistes.
        linies = sorted(comanda.linies.all(), key=lambda linia: linia.pk)
        return LlibreComandaSerializer([linia.llibre for linia in linies], many=True).data


class ComandaBibliotecaSerializer(ComandaSerializer):
    """Comanda tal com la veu la biblioteca: també diu de quin usuari és (US10)."""

    usuari = serializers.SerializerMethodField()

    class Meta(ComandaSerializer.Meta):
        fields = (
            "id",
            "estat",
            "usuari",
            "biblioteca",
            "llibres",
            "tipus_lliurament",
            "data_lliurament",
            "creada",
        )

    def get_usuari(self, comanda):
        return {"id": comanda.usuari_id, "nom": comanda.usuari.name}


class PrestecSerializer(serializers.ModelSerializer):
    """Un llibre que l'usuari té en préstec (US19-T2), amb la devolució en curs (US9)."""

    llibre = LlibreComandaSerializer()
    biblioteca = serializers.SerializerMethodField()
    termini_superat = serializers.SerializerMethodField()
    devolucio = serializers.SerializerMethodField()

    class Meta:
        model = Prestec
        fields = (
            "id",
            "llibre",
            "biblioteca",
            "data_inici",
            "data_limit",
            "termini_superat",
            "devolucio",
        )

    def get_devolucio(self, prestec):
        """La devolució programada o recollida d'aquest préstec, o None si no en té."""
        # `devolucions_actives` ve del `Prefetch` de la vista; si no hi és, es consulta.
        actives = getattr(prestec, "devolucions_actives", None)
        if actives is None:
            actives = prestec.devolucions.filter(estat__in=Devolucio.ESTATS_ACTIUS)
        devolucio = next(iter(actives), None)
        if devolucio is None:
            return None
        return {"id": devolucio.pk, "tipus": devolucio.tipus, "estat": devolucio.estat}

    def get_biblioteca(self, prestec):
        return {"id": prestec.biblioteca_id, "nom": prestec.biblioteca.biblioteca.nom}

    def get_termini_superat(self, prestec):
        return prestec.termini_superat()


class ConfirmacioComandaSerializer(serializers.Serializer):
    """Dades per confirmar una comanda: la biblioteca, els llibres i com es lliura.

    Aquí es comprova el format de la petició. L'estoc es comprova en crear la
    comanda (`prestecs.serveis.confirma_comanda`), dins de la mateixa transacció.
    """

    biblioteca = serializers.IntegerField(
        error_messages={**ERRORS_OBLIGATORI, "invalid": BIBLIOTECA_INEXISTENT}
    )
    # Sense `child`: si un element no és un número, l'error ha de ser el mateix
    # missatge en una llista, no un error per posició (vegeu `validate_llibres`).
    llibres = serializers.ListField(
        error_messages={**ERRORS_OBLIGATORI, "not_a_list": LLIBRE_INEXISTENT},
    )
    tipus_lliurament = serializers.ChoiceField(
        choices=Comanda.TipusLliurament.choices,
        default=Comanda.TipusLliurament.DOMICILI,
        error_messages={"invalid_choice": TIPUS_LLIURAMENT_INVALID, "null": TIPUS_LLIURAMENT_INVALID},
    )
    # Si no s'envia, és null o és buida, es porta a l'adreça predeterminada de
    # l'usuari o, si no en té, a la del perfil (US33).
    adreca_lliurament = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, default=""
    )

    def validate_biblioteca(self, id_biblioteca):
        biblioteca = Usuari.objects.filter(
            pk=id_biblioteca,
            role=Usuari.Role.BIBLIOTECA,
            is_active=True,
            biblioteca__isnull=False,
        ).first()
        if biblioteca is None:
            raise serializers.ValidationError(BIBLIOTECA_INEXISTENT)
        return biblioteca

    def validate_llibres(self, ids):
        """Retorna els llibres en el mateix ordre en què s'han enviat."""
        if not ids:
            raise serializers.ValidationError(LLISTA_BUIDA)
        # `bool` és un `int` a Python, però `true` no és l'id de cap llibre.
        if any(isinstance(id_llibre, bool) or not isinstance(id_llibre, int) for id_llibre in ids):
            raise serializers.ValidationError(LLIBRE_INEXISTENT)
        if len(set(ids)) != len(ids):
            raise serializers.ValidationError(LLIBRE_REPETIT)

        llibres = Llibre.objects.in_bulk(ids)
        if len(llibres) != len(ids):
            raise serializers.ValidationError(LLIBRE_INEXISTENT)
        if len(ids) > settings.LIMIT_LLIBRES_COMANDA:
            raise serializers.ValidationError(LIMIT_SUPERAT)
        return [llibres[id_llibre] for id_llibre in ids]

    def validate(self, dades):
        if dades["tipus_lliurament"] == Comanda.TipusLliurament.RECOLLIDA:
            dades["adreca_lliurament"] = ""
            return dades

        adreca = dades["adreca_lliurament"]
        if not adreca or not adreca.strip():
            adreca = adreca_per_defecte(self.context["request"].user)
        if not adreca.strip():
            raise serializers.ValidationError({"adreca_lliurament": [ADRECA_OBLIGATORIA]})
        dades["adreca_lliurament"] = adreca.strip()
        return dades


class IniciPagamentSerializer(ConfirmacioComandaSerializer):
    """Dades per pagar una comanda a domicili (US29-T2).

    Són les mateixes que per confirmar-la. Les comandes de recollida no es paguen.
    L'import no s'accepta de la petició: el calcula el backend.
    """

    def validate_tipus_lliurament(self, tipus):
        if tipus == Comanda.TipusLliurament.RECOLLIDA:
            raise serializers.ValidationError(RECOLLIDA_SENSE_PAGAMENT)
        return tipus


class PagamentSerializer(serializers.ModelSerializer):
    """Pagament acabat de crear, amb l'adreça de Stripe on l'usuari ha de pagar."""

    url_pagament = serializers.SerializerMethodField()

    class Meta:
        model = Pagament
        fields = ("id", "estat", "cost_enviament", "url_pagament")

    def get_url_pagament(self, pagament):
        return self.context["url_pagament"]


class EstatPagamentSerializer(serializers.ModelSerializer):
    """Estat d'un pagament, perquè el frontend mostri com ha acabat (US29-T3)."""

    class Meta:
        model = Pagament
        fields = ("id", "estat", "cost_enviament", "motiu", "comanda")


class NotificacioSerializer(serializers.ModelSerializer):
    """Una notificació de l'usuari (US8-T3). És d'una comanda, d'una devolució (US9) o
    d'un llibre de la llista d'espera que torna a estar disponible (US30)."""

    class Meta:
        model = Notificacio
        fields = ("id", "comanda", "devolucio", "llibre", "text", "llegida", "creada")


# Missatges de la devolució (US9).
LLISTA_PRESTECS_BUIDA = "Tria almenys un llibre per tornar."
PRESTEC_REPETIT = "Un llibre no pot sortir dues vegades a la mateixa devolució."
PRESTEC_INEXISTENT = "Algun dels préstecs no existeix."
BIBLIOTEQUES_DIFERENTS = "Tots els llibres d'una devolució han de ser de la mateixa biblioteca."
TIPUS_DEVOLUCIO_INVALID = "Tria portar els llibres a la biblioteca o la recollida a casa."
ADRECA_RECOLLIDA_OBLIGATORIA = "Indica l'adreça on s'han de recollir els llibres."


class ProgramacioDevolucioSerializer(serializers.Serializer):
    """Dades per programar la devolució de préstecs de l'usuari (US9-T1)."""

    prestecs = serializers.ListField(
        error_messages={**ERRORS_OBLIGATORI, "not_a_list": PRESTEC_INEXISTENT},
    )
    tipus = serializers.ChoiceField(
        choices=Devolucio.Tipus.choices,
        error_messages={
            **ERRORS_OBLIGATORI,
            "invalid_choice": TIPUS_DEVOLUCIO_INVALID,
        },
    )
    # Si no s'envia, és null o és buida, es fa servir l'adreça predeterminada o,
    # si l'usuari no en té, la del perfil (US33).
    adreca_recollida = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, default=""
    )

    def validate_prestecs(self, ids):
        """Retorna els préstecs oberts de l'usuari, en el mateix ordre."""
        if not ids:
            raise serializers.ValidationError(LLISTA_PRESTECS_BUIDA)
        # `bool` és un `int` a Python, però `true` no és l'id de cap préstec.
        if any(not isinstance(id_prestec, int) or isinstance(id_prestec, bool) for id_prestec in ids):
            raise serializers.ValidationError(PRESTEC_INEXISTENT)
        if len(set(ids)) != len(ids):
            raise serializers.ValidationError(PRESTEC_REPETIT)

        # Un préstec d'un altre usuari o ja retornat es tracta com si no existís.
        prestecs = (
            Prestec.objects.filter(
                pk__in=ids,
                usuari=self.context["request"].user,
                data_devolucio__isnull=True,
            )
            .select_related("biblioteca__biblioteca")
            .in_bulk()
        )
        if len(prestecs) != len(ids):
            raise serializers.ValidationError(PRESTEC_INEXISTENT)
        if len({prestec.biblioteca_id for prestec in prestecs.values()}) > 1:
            raise serializers.ValidationError(BIBLIOTEQUES_DIFERENTS)
        return [prestecs[id_prestec] for id_prestec in ids]

    def validate(self, dades):
        if dades["tipus"] == Devolucio.Tipus.BIBLIOTECA:
            dades["adreca_recollida"] = ""
            return dades

        adreca = (dades["adreca_recollida"] or "").strip()
        if not adreca:
            adreca = adreca_per_defecte(self.context["request"].user).strip()
        if not adreca:
            raise serializers.ValidationError({"adreca_recollida": [ADRECA_RECOLLIDA_OBLIGATORIA]})
        dades["adreca_recollida"] = adreca
        return dades


class PrestecDevolucioSerializer(serializers.ModelSerializer):
    """Un préstec dins d'una devolució."""

    llibre = LlibreComandaSerializer()

    class Meta:
        model = Prestec
        fields = ("id", "llibre", "data_limit")


class DevolucioSerializer(serializers.ModelSerializer):
    """Format d'una devolució a les respostes de l'API (US9)."""

    biblioteca = serializers.SerializerMethodField()
    prestecs = serializers.SerializerMethodField()

    class Meta:
        model = Devolucio
        fields = ("id", "estat", "tipus", "biblioteca", "prestecs", "adreca_recollida", "creada")

    def get_biblioteca(self, devolucio):
        return {"id": devolucio.biblioteca_id, "nom": devolucio.biblioteca.biblioteca.nom}

    def get_prestecs(self, devolucio):
        prestecs = sorted(devolucio.prestecs.all(), key=lambda prestec: (prestec.data_limit, prestec.pk))
        return PrestecDevolucioSerializer(prestecs, many=True).data


def coordenada(valor):
    """Coordenada com a número JSON (no com a text, com faria `DecimalField`)."""
    return float(valor) if valor is not None else None


class LlibreParadaSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    titol = serializers.CharField(read_only=True)
    autor = serializers.CharField(read_only=True)
    portada = serializers.CharField(read_only=True)


class ParadaRutaSerializer(serializers.Serializer):
    """Una parada de la ruta del repartidor.

    És d'una comanda o d'una devolució recollida a casa (US9-T3): `comanda` i
    `devolucio` diuen de quina és, i l'altre camp val `null`. `estat` és el de la
    comanda o el de la devolució.
    """

    id = serializers.IntegerField(read_only=True)
    ordre = serializers.IntegerField(read_only=True)
    tipus = serializers.CharField(read_only=True)
    comanda = serializers.IntegerField(source="comanda_id", read_only=True)
    devolucio = serializers.IntegerField(source="devolucio_id", read_only=True)
    estat = serializers.SerializerMethodField()
    # Estat propi de la parada (US13-T5): el frontend amaga els botons de les
    # parades que ja s'han completat o han fallat.
    estat_parada = serializers.CharField(source="estat", read_only=True)
    motiu = serializers.CharField(read_only=True)
    llibres = serializers.SerializerMethodField()
    adreca = serializers.SerializerMethodField()

    def get_estat(self, parada):
        if parada.es_devolucio:
            return parada.devolucio.estat
        return parada.comanda.estat

    def get_llibres(self, parada):
        if parada.es_devolucio:
            prestecs = sorted(parada.devolucio.prestecs.all(), key=lambda prestec: prestec.pk)
            llibres = [prestec.llibre for prestec in prestecs]
        else:
            llibres = [linia.llibre for linia in parada.comanda.linies.all()]
        return LlibreParadaSerializer(llibres, many=True).data

    def get_adreca(self, parada):
        if parada.es_devolucio:
            return self.adreca_devolucio(parada)
        comanda = parada.comanda

        # Les coordenades són per al mapa de la ruta (US12-T13); valen `null` si no
        # se saben, i llavors la parada només surt a la llista.
        if parada.tipus == "recollida":
            biblioteca = comanda.biblioteca.biblioteca
            return {
                "biblioteca": {
                    "id": comanda.biblioteca_id,
                    "nom": biblioteca.nom,
                },
                "text": None,
                "latitud": coordenada(biblioteca.latitud),
                "longitud": coordenada(biblioteca.longitud),
            }

        return {
            "biblioteca": None,
            # Les comandes anteriors a `adreca_lliurament` no la tenen desada.
            "text": comanda.adreca_lliurament or comanda.usuari.address,
            "latitud": coordenada(comanda.latitud_lliurament),
            "longitud": coordenada(comanda.longitud_lliurament),
        }

    def adreca_devolucio(self, parada):
        """En una devolució, es recull a casa de l'usuari i es porta a la biblioteca."""
        devolucio = parada.devolucio
        if parada.tipus == "recollida":
            return {
                "biblioteca": None,
                "text": devolucio.adreca_recollida,
                "latitud": coordenada(devolucio.latitud_recollida),
                "longitud": coordenada(devolucio.longitud_recollida),
            }

        biblioteca = devolucio.biblioteca.biblioteca
        return {
            "biblioteca": {"id": devolucio.biblioteca_id, "nom": biblioteca.nom},
            "text": None,
            "latitud": coordenada(biblioteca.latitud),
            "longitud": coordenada(biblioteca.longitud),
        }


class ParadaCompletadaSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    ordre = serializers.IntegerField(read_only=True)
    tipus = serializers.CharField(read_only=True)
    estat = serializers.CharField(read_only=True)
    completada_el = serializers.DateTimeField(read_only=True)
    comanda = serializers.IntegerField(source="comanda_id", read_only=True)
    devolucio = serializers.IntegerField(source="devolucio_id", read_only=True)

class FallarParadaSerializer(serializers.Serializer):
    motiu = serializers.CharField(
        max_length=500,
        allow_blank=False,
        trim_whitespace=True,
        error_messages={
            "required": "Aquest camp és obligatori.",
            "blank": "Aquest camp és obligatori.",
            "max_length": "El motiu no pot tenir més de 500 caràcters.",
        },
    )


class ParadaFallidaSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    ordre = serializers.IntegerField(read_only=True)
    tipus = serializers.CharField(read_only=True)
    estat = serializers.CharField(read_only=True)
    motiu = serializers.CharField(read_only=True)
    completada_el = serializers.DateTimeField(read_only=True)
    comanda = serializers.IntegerField(source="comanda_id", read_only=True)
    devolucio = serializers.IntegerField(source="devolucio_id", read_only=True)


class DevolucioBibliotecaSerializer(DevolucioSerializer):
    """Devolució tal com la veu la biblioteca: també diu de quin usuari és (US9-T2)."""

    usuari = serializers.SerializerMethodField()

    class Meta(DevolucioSerializer.Meta):
        fields = (
            "id",
            "estat",
            "tipus",
            "usuari",
            "biblioteca",
            "prestecs",
            "adreca_recollida",
            "creada",
        )

    def get_usuari(self, devolucio):
        return {"id": devolucio.usuari_id, "nom": devolucio.usuari.name}
