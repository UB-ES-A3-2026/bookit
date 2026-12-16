from uuid import uuid4

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import RegexValidator
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied
from rest_framework.validators import UniqueValidator
from rest_framework_simplejwt.serializers import (
    PasswordField,
    TokenObtainPairSerializer,
    TokenRefreshSerializer,
)

from usuaris.geocodificacio import geocodifica_adreca
from usuaris.models import Adreca, Biblioteca, FranjaDisponibilitat, PerfilRepartidor, Usuari
from usuaris.validacions import (
    ADRECA_FORA_ZONA_SERVEI,
    normalitza_codi_postal,
    normalitza,
    valida_codi_postal_zona,
    valida_dni_nie,
    valida_matricula,
    valida_num_seguretat_social,
    valida_telefon,
)

CAMP_OBLIGATORI = "Aquest camp és obligatori."
# Literals dels criteris d'acceptació de la US1.
CORREU_JA_REGISTRAT = "Aquest correu electrònic ja està registrat"
CARNET_JA_REGISTRAT = "Aquest usuari ja està registrat"
VERIFICA_CORREU = "Verifica el teu correu"
# Missatges de l'inici de sessió d'un repartidor que encara no pot entrar.
MISSATGES_ESTAT_REPARTIDOR = {
    PerfilRepartidor.Estat.PENDENT: "Pendent de validació",
    PerfilRepartidor.Estat.REBUTJAT: "Validació incompleta",
}
CORREU_INVALID = "Introduïu una adreça de correu electrònic vàlida."
DNI_CORREU_REGISTRAT = "DNI/correu ja registrat"
ERRORS_OBLIGATORI = {
    "blank": CAMP_OBLIGATORI,
    "required": CAMP_OBLIGATORI,
    "null": CAMP_OBLIGATORI,
}


def neteja_correu(correu):
    """Retorna el correu en minúscules, perquè no hi hagi duplicats per majúscules.

    El límit es comprova aquí i no amb `max_length` perquè, a partir de 320
    caràcters, EmailField també el rebutja i el missatge sortiria repetit.
    """
    if len(correu) > Usuari._meta.get_field("email").max_length:
        raise serializers.ValidationError(CORREU_INVALID)
    return correu.lower()


CAMPS_BIBLIOTECA_INVALIDS = (
    "Algún dels camps no és vàlid o no s'ha introduït, torna a intentar-ho"
)
CORREU_BIBLIOTECA_DUPLICAT = (
    "Aquest correu correspon a un compte existent, torna a probar amb un altre correu"
)


def enviar_correu_verificacio(usuari):
    """Envia l'enllaç per verificar el correu i triar la contrasenya del compte.

    L'enllaç porta a la pàgina de verificació del frontend, que és on la
    biblioteca tria la contrasenya i activa el compte.
    """
    uid = urlsafe_base64_encode(force_bytes(usuari.pk))
    token = default_token_generator.make_token(usuari)
    enllac = f"{settings.FRONTEND_URL}/verificacio/biblioteca/{uid}/{token}"
    send_mail(
        "Verifica el teu compte de biblioteca",
        (
            f"Hola {usuari.name},\n\n"
            "Verifica el correu i tria la contrasenya del teu compte de "
            "biblioteca amb aquest enllaç:\n"
            f"{enllac}\n\n"
            "Aquest enllaç caduca en 24 hores."
        ),
        settings.DEFAULT_FROM_EMAIL,
        [usuari.email],
    )


def missatges_contrasenya(error):
    """Missatges d'una contrasenya rebutjada, tots en català."""
    missatges = []
    for detall in error.error_list:
        if detall.code == "password_too_short":
            minim = detall.params["min_length"]
            missatges.append(
                "Aquesta contrasenya és massa curta. "
                f"Ha de tenir com a mínim {minim} caràcters."
            )
        else:
            missatges.extend(detall.messages)
    return missatges


class UsuariRegistreSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(read_only=True)
    rol = serializers.ChoiceField(
        source="role",
        choices=Usuari.Role.choices,
        read_only=True,
    )
    nom = serializers.CharField(
        source="name",
        max_length=150,
        error_messages={
            "blank": "Aquest camp és obligatori.",
            "required": "Aquest camp és obligatori.",
        },
    )
    correu = serializers.EmailField(
        source="email",
        validators=[
            UniqueValidator(
                queryset=Usuari.objects.all(),
                message=CORREU_JA_REGISTRAT,
                lookup="iexact",
            )
        ],
        error_messages={
            "invalid": CORREU_INVALID,
            "required": "Aquest camp és obligatori.",
            "blank": "Aquest camp és obligatori.",
        },
    )
    adreca = serializers.CharField(
        source="address",
        error_messages={
            "blank": "Aquest camp és obligatori.",
            "required": "Aquest camp és obligatori.",
        },
    )
    num_carnet = serializers.CharField(
        source="library_card_number",
        trim_whitespace=False,
        validators=[
            RegexValidator(
                regex=r"\A[0-9]{10}\Z",
                message="El format d'aquest carnet no és vàlid",
            ),
            UniqueValidator(
                queryset=Usuari.objects.all(),
                message=CARNET_JA_REGISTRAT,
            ),
        ],
        error_messages={
            "blank": "Aquest camp és obligatori.",
            "required": "Aquest camp és obligatori.",
        },
    )
    contrasenya = serializers.CharField(
        source="password",
        write_only=True,
        trim_whitespace=False,
        error_messages={
            "blank": "Aquest camp és obligatori.",
            "required": "Aquest camp és obligatori.",
        },
    )

    class Meta:
        model = Usuari
        fields = (
            "id",
            "nom",
            "correu",
            "adreca",
            "num_carnet",
            "rol",
            "contrasenya",
        )

    def validate_correu(self, value):
        return neteja_correu(value)

    def validate(self, attrs):
        dades_usuari = {
            camp: valor for camp, valor in attrs.items() if camp != "password"
        }
        try:
            validate_password(attrs["password"], user=Usuari(**dades_usuari))
        except DjangoValidationError as error:
            raise serializers.ValidationError(
                {"contrasenya": missatges_contrasenya(error)}
            ) from error
        return attrs

    def create(self, validated_data):
        password = validated_data.pop("password")
        try:
            with transaction.atomic():
                return Usuari.objects.create_user(password=password, **validated_data)
        except IntegrityError as error:
            # Dos registres alhora amb el mateix correu o carnet poden passar tots dos
            # els validadors: la base de dades rebutja el segon. En lloc d'un error
            # 500, rep el mateix missatge que si hagués arribat després (US1-T22).
            if Usuari.objects.filter(email__iexact=validated_data["email"]).exists():
                raise serializers.ValidationError({"correu": [CORREU_JA_REGISTRAT]}) from error
            if Usuari.objects.filter(library_card_number=validated_data["library_card_number"]).exists():
                raise serializers.ValidationError({"num_carnet": [CARNET_JA_REGISTRAT]}) from error
            raise


class IniciSessioSerializer(TokenObtainPairSerializer):
    """Credencials d'inici de sessió: `correu` i `contrasenya`, com a la resta de l'API.

    Els camps públics es tradueixen a `email` i `password`, que són els que
    simplejwt fa servir per autenticar l'usuari.
    """

    default_error_messages = {
        "no_active_account": "El correu o la contrasenya no són correctes.",
    }

    correu = serializers.CharField(
        source="email",
        write_only=True,
        error_messages={
            "required": "Aquest camp és obligatori.",
            "blank": "Aquest camp és obligatori.",
        },
    )
    contrasenya = PasswordField(
        source="password",
        error_messages={
            "required": "Aquest camp és obligatori.",
            "blank": "Aquest camp és obligatori.",
        },
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # simplejwt els afegeix en crear el serializer; aquí els substitueixen els camps en català.
        del self.fields["email"]
        del self.fields["password"]

    def validate_correu(self, value):
        """Passa el correu a minúscules, que és com el desa el registre."""
        return value.lower()

    def validate(self, attrs):
        """Retorna els tokens només si l'estat del compte permet entrar (US2-T3).

        Amb les credencials correctes però un compte que no pot entrar, respon 403
        amb el motiu. Amb una contrasenya incorrecta sempre es respon el 401
        genèric, perquè ningú pugui esbrinar l'estat d'un compte aliè.
        """
        try:
            dades = super().validate(attrs)
        except AuthenticationFailed:
            self.comprova_biblioteca_sense_verificar(attrs["email"], attrs["password"])
            raise
        self.comprova_estat_repartidor(self.user)
        return dades

    @staticmethod
    def comprova_biblioteca_sense_verificar(correu, contrasenya):
        """Django no autentica els comptes inactius, així que la contrasenya es comprova aquí.

        Una biblioteca té el compte inactiu fins que verifica el correu.
        """
        biblioteca = Usuari.objects.filter(
            email=correu, role=Usuari.Role.BIBLIOTECA, is_active=False
        ).first()
        if biblioteca is not None and biblioteca.check_password(contrasenya):
            raise PermissionDenied(VERIFICA_CORREU)

    @staticmethod
    def comprova_estat_repartidor(usuari):
        """Rebutja els repartidors amb el perfil pendent o rebutjat."""
        try:
            estat = usuari.perfil_repartidor.estat
        except PerfilRepartidor.DoesNotExist:
            return
        if estat in MISSATGES_ESTAT_REPARTIDOR:
            raise PermissionDenied(MISSATGES_ESTAT_REPARTIDOR[estat])


class UsuariActualSerializer(serializers.ModelSerializer):
    """Dades de l'usuari autenticat.

    Els tres rols reben `id`, `nom`, `correu` i `rol`. Només el rol `usuari` rep
    també `adreca` i `num_carnet` (US31): el carnet dels altres rols és intern i la
    seva adreça és la de la biblioteca o la que gestiona l'administrador (vegeu
    `docs/api-auth.md`).
    """

    nom = serializers.CharField(source="name", read_only=True)
    correu = serializers.EmailField(source="email", read_only=True)
    rol = serializers.CharField(source="role", read_only=True)

    class Meta:
        model = Usuari
        fields = ("id", "nom", "correu", "rol")

    def to_representation(self, instance):
        dades = super().to_representation(instance)
        if instance.role == Usuari.Role.USUARI:
            dades["adreca"] = instance.address
            dades["num_carnet"] = instance.library_card_number
        return dades


def usuari_actiu_bloquejat(usuari):
    """Torna a llegir `usuari` amb la fila bloquejada fins al final de la transacció.

    Les peticions del compte (US31) llegeixen l'usuari en autenticar el token. Si
    mentrestant s'ha esborrat el compte (`usuaris/esborrat.py`, que bloqueja la
    mateixa fila), desar amb les dades d'abans el tornaria a activar. Aquí s'espera
    que acabi l'esborrat i, si el compte ja no està actiu, es respon 401 com amb el
    token d'un compte desactivat. Cal cridar-la dins d'una transacció.
    """
    actual = Usuari.objects.select_for_update().get(pk=usuari.pk)
    if not actual.is_active:
        raise AuthenticationFailed("User is inactive", code="user_inactive")
    return actual


class PerfilUsuariSerializer(serializers.ModelSerializer):
    """Edició del perfil d'un usuari lector (US31-T1). Contracte a `docs/api-auth.md`.

    Només es poden canviar el nom, l'adreça i el carnet, amb les mateixes regles i
    els mateixos missatges que al registre. El correu, el rol i l'estat del compte
    no es poden canviar: si arriben a la petició, s'ignoren. El carnet ha de
    continuar sent únic, sense comptar el del mateix usuari.
    """

    nom = serializers.CharField(
        source="name",
        max_length=150,
        error_messages={"blank": CAMP_OBLIGATORI, "required": CAMP_OBLIGATORI},
    )
    adreca = serializers.CharField(
        source="address",
        error_messages={"blank": CAMP_OBLIGATORI, "required": CAMP_OBLIGATORI},
    )
    num_carnet = serializers.CharField(
        source="library_card_number",
        trim_whitespace=False,
        validators=[
            RegexValidator(
                regex=r"\A[0-9]{10}\Z",
                message="El format d'aquest carnet no és vàlid",
            ),
        ],
        error_messages={"blank": CAMP_OBLIGATORI, "required": CAMP_OBLIGATORI},
    )

    class Meta:
        model = Usuari
        fields = ("nom", "adreca", "num_carnet")

    def validate_num_carnet(self, value):
        altres = Usuari.objects.exclude(pk=self.instance.pk)
        if altres.filter(library_card_number=value).exists():
            raise serializers.ValidationError(CARNET_JA_REGISTRAT)
        return value

    def update(self, instance, validated_data):
        try:
            with transaction.atomic():
                usuari = usuari_actiu_bloquejat(instance)
                for camp, valor in validated_data.items():
                    setattr(usuari, camp, valor)
                # Només es desen els camps del perfil: desar-ho tot tornaria a escriure
                # el correu, l'estat o la contrasenya que l'usuari tenia en llegir-lo.
                usuari.save(update_fields=list(validated_data))
                return usuari
        except IntegrityError as error:
            # Dos usuaris poden demanar el mateix carnet alhora i passar tots dos la
            # comprovació: la base de dades rebutja el segon. Rep el mateix missatge
            # que si hagués arribat després, en lloc d'un error 500.
            raise serializers.ValidationError({"num_carnet": [CARNET_JA_REGISTRAT]}) from error

    def to_representation(self, instance):
        return UsuariActualSerializer(instance).data


class UbicacioBibliotecaSerializer(serializers.ModelSerializer):
    """Ubicació de la biblioteca autenticada. Contracte a `docs/api-compte.md`.

    La biblioteca hi pot canviar el carrer i el número. Si l'adreça canvia, es
    tornen a calcular les coordenades com fa l'administrador: si no es troben,
    l'adreça es desa igualment i les coordenades queden buides. El nom i les
    coordenades no es poden canviar per aquí.
    """

    nom = serializers.CharField(read_only=True)
    carrer = serializers.CharField(
        max_length=255,
        error_messages={"blank": CAMP_OBLIGATORI, "required": CAMP_OBLIGATORI},
    )
    numero_porta = serializers.CharField(max_length=20, allow_blank=True, required=False)
    latitud = serializers.DecimalField(max_digits=9, decimal_places=6, read_only=True)
    longitud = serializers.DecimalField(max_digits=9, decimal_places=6, read_only=True)

    class Meta:
        model = Biblioteca
        fields = ("nom", "carrer", "numero_porta", "latitud", "longitud")

    def update(self, instance, validated_data):
        ha_canviat = any(
            valor != getattr(instance, camp) for camp, valor in validated_data.items()
        )
        if not ha_canviat:
            return instance

        with transaction.atomic():
            usuari_actiu_bloquejat(instance.usuari)
            for camp, valor in validated_data.items():
                setattr(instance, camp, valor)
            instance.save(update_fields=list(validated_data))

        # Fora de la transacció: la geocodificació és una petició externa lenta.
        instance.calcula_coordenades()
        return instance


class RenovacioTokenSerializer(TokenRefreshSerializer):
    """Renovació del token d'accés que també rebutja els comptes esborrats.

    simplejwt busca l'usuari del token de refresc amb `get()` i, si el compte ja
    no existeix, la petició acaba en un error 500. Aquí es respon 401, com amb un
    compte desactivat.
    """

    def validate(self, attrs):
        try:
            return super().validate(attrs)
        except Usuari.DoesNotExist:
            raise AuthenticationFailed(
                self.error_messages["no_active_account"], "no_active_account"
            )


class BibliotecaRegistreSerializer(serializers.Serializer):
    nom = serializers.CharField(
        max_length=150,
        error_messages={
            "blank": CAMPS_BIBLIOTECA_INVALIDS,
            "required": CAMPS_BIBLIOTECA_INVALIDS,
        },
    )
    correu = serializers.EmailField(
        error_messages={
            "blank": CAMPS_BIBLIOTECA_INVALIDS,
            "required": CAMPS_BIBLIOTECA_INVALIDS,
            "invalid": CAMPS_BIBLIOTECA_INVALIDS,
        },
    )

    def validate_correu(self, value):
        if Usuari.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError(CORREU_BIBLIOTECA_DUPLICAT)
        return value.lower()

    def create(self, validated_data):
        with transaction.atomic():
            usuari = Usuari.objects.create_user(
                validated_data["correu"],
                None,
                {
                    "name": validated_data["nom"],
                    "address": "",
                    "library_card_number": f"biblioteca-{uuid4().hex}",
                    "role": Usuari.Role.BIBLIOTECA,
                    "is_active": False,
                },
            )
            return Biblioteca.objects.create(
                usuari=usuari,
                nom=validated_data["nom"],
            )

    def to_representation(self, instance):
        return {
            "nom": instance.nom,
            "correu": instance.usuari.email,
        }


class RepartidorRegistreSerializer(serializers.ModelSerializer):
    """Registre d'un repartidor. Contracte a `docs/api-registre-repartidor.md`.

    Treballa sobre `Usuari`: els camps del perfil van per `perfil_repartidor`,
    així que a `validated_data` arriben agrupats sota aquesta clau.
    """

    rol = serializers.ChoiceField(
        source="role",
        choices=Usuari.Role.choices,
        read_only=True,
    )
    estat = serializers.CharField(source="perfil_repartidor.estat", read_only=True)
    nom = serializers.CharField(
        source="name",
        max_length=150,
        error_messages=ERRORS_OBLIGATORI,
    )
    cognoms = serializers.CharField(
        source="perfil_repartidor.cognoms",
        max_length=150,
        error_messages=ERRORS_OBLIGATORI,
    )
    correu = serializers.EmailField(
        source="email",
        validators=[
            UniqueValidator(
                queryset=Usuari.objects.all(),
                message=DNI_CORREU_REGISTRAT,
                lookup="iexact",
            )
        ],
        error_messages={
            **ERRORS_OBLIGATORI,
            "invalid": CORREU_INVALID,
        },
    )
    dni = serializers.CharField(
        source="perfil_repartidor.dni",
        validators=[valida_dni_nie],
        error_messages=ERRORS_OBLIGATORI,
    )
    telefon = serializers.CharField(
        source="perfil_repartidor.telefon",
        validators=[valida_telefon],
        error_messages=ERRORS_OBLIGATORI,
    )
    # allow_blank: així un vehicle buit dona "obligatori" (validate_vehicle) i no
    # l'error d'opció no vàlida, que és el que retorna ChoiceField per defecte.
    vehicle = serializers.ChoiceField(
        source="perfil_repartidor.vehicle",
        choices=PerfilRepartidor.Vehicle.choices,
        allow_blank=True,
        error_messages={
            **ERRORS_OBLIGATORI,
            "invalid_choice": '"bici", "moto" o "cotxe" no és una opció vàlida.',
        },
    )
    matricula = serializers.CharField(
        source="perfil_repartidor.matricula",
        required=False,
        allow_blank=True,
        allow_null=True,
        validators=[valida_matricula],
    )
    num_seguretat_social = serializers.CharField(
        source="perfil_repartidor.num_seguretat_social",
        validators=[valida_num_seguretat_social],
        error_messages=ERRORS_OBLIGATORI,
    )
    contrasenya = serializers.CharField(
        source="password",
        write_only=True,
        trim_whitespace=False,
        error_messages=ERRORS_OBLIGATORI,
    )

    class Meta:
        model = Usuari
        fields = (
            "id",
            "nom",
            "cognoms",
            "correu",
            "dni",
            "telefon",
            "vehicle",
            "matricula",
            "num_seguretat_social",
            "rol",
            "estat",
            "contrasenya",
        )

    def validate_correu(self, value):
        return neteja_correu(value)

    def validate_dni(self, value):
        """Normalitza el DNI/NIE abans de comprovar que no estigui registrat."""
        dni = normalitza(value)
        if PerfilRepartidor.objects.filter(dni=dni).exists():
            raise serializers.ValidationError(DNI_CORREU_REGISTRAT)
        return dni

    def validate_telefon(self, value):
        return normalitza(value)

    def validate_vehicle(self, value):
        if not value:
            raise serializers.ValidationError(CAMP_OBLIGATORI)
        return value

    def validate_matricula(self, value):
        return normalitza(value)

    def validate_num_seguretat_social(self, value):
        return normalitza(value)

    def validate(self, attrs):
        """Comprova la matrícula segons el vehicle i la contrasenya."""
        perfil = attrs["perfil_repartidor"]
        errors = {}

        if perfil["vehicle"] == PerfilRepartidor.Vehicle.BICI:
            perfil["matricula"] = ""
        elif not perfil.get("matricula"):
            errors["matricula"] = [CAMP_OBLIGATORI]

        try:
            validate_password(
                attrs["password"],
                user=Usuari(email=attrs["email"], name=attrs["name"]),
            )
        except DjangoValidationError as error:
            errors["contrasenya"] = missatges_contrasenya(error)

        if errors:
            raise serializers.ValidationError(errors)
        return attrs

    def create(self, validated_data):
        """Crea l'usuari i el seu perfil; si un dels dos falla, no es desa res."""
        perfil = validated_data.pop("perfil_repartidor")
        password = validated_data.pop("password")
        with transaction.atomic():
            usuari = Usuari.objects.create_user(
                password=password,
                role=Usuari.Role.REPARTIDOR,
                # Un repartidor no té carnet, però el camp és únic i no admet
                # nuls. El DNI fa el valor únic i mai coincideix amb un carnet
                # real, que són 10 xifres.
                library_card_number=f"repartidor-{perfil['dni']}",
                **validated_data,
            )
            PerfilRepartidor.objects.create(usuari=usuari, **perfil)
        return usuari


# Missatges del contracte de les franges (docs/api-franges.md).
DIA_INVALID = "Tria un dia de la setmana, del 0 (dilluns) al 6 (diumenge)."
HORA_INVALIDA = "Escriu l'hora amb el format HH:MM."
FRANJA_AL_REVES = "La franja ha d'acabar després de començar."
FRANGES_NO_SON_LLISTA = "Envia les franges en una llista."
ERRORS_HORA = {**ERRORS_OBLIGATORI, "invalid": HORA_INVALIDA}


class FranjaSerializer(serializers.ModelSerializer):
    """Una franja de disponibilitat del repartidor (US14-T2)."""

    dia = serializers.ChoiceField(
        choices=FranjaDisponibilitat.Dia.choices,
        error_messages={**ERRORS_OBLIGATORI, "invalid_choice": DIA_INVALID},
    )
    hora_inici = serializers.TimeField(
        format="%H:%M", input_formats=["%H:%M"], error_messages=ERRORS_HORA
    )
    hora_fi = serializers.TimeField(
        format="%H:%M", input_formats=["%H:%M"], error_messages=ERRORS_HORA
    )

    class Meta:
        model = FranjaDisponibilitat
        fields = ("id", "dia", "hora_inici", "hora_fi")

    def validate(self, dades):
        if dades["hora_fi"] <= dades["hora_inici"]:
            raise serializers.ValidationError({"hora_fi": [FRANJA_AL_REVES]})
        return dades


class FrangesSerializer(serializers.Serializer):
    """Totes les franges del repartidor, que substitueixen les que tenia.

    Una llista buida vol dir que el repartidor no està disponible cap dia.
    """

    franges = FranjaSerializer(many=True, allow_empty=True, error_messages=ERRORS_OBLIGATORI)

    def to_internal_value(self, data):
        # DRF posaria aquest error dins de `non_field_errors`; així surt com els
        # altres, directament a `franges`.
        franges = data.get("franges") if isinstance(data, dict) else None
        if franges is not None and not isinstance(franges, list):
            raise serializers.ValidationError({"franges": [FRANGES_NO_SON_LLISTA]})
        return super().to_internal_value(data)

    def validate_franges(self, franges):
        """Comprova que cap franja se'n trepitgi una altra del mateix dia.

        Dues franges que es toquen (de 9:00 a 13:00 i de 13:00 a 17:00) no es
        trepitgen.
        """
        ordenades = sorted(franges, key=lambda franja: (franja["dia"], franja["hora_inici"]))
        for anterior, seguent in zip(ordenades, ordenades[1:]):
            if anterior["dia"] == seguent["dia"] and seguent["hora_inici"] < anterior["hora_fi"]:
                dia = FranjaDisponibilitat.Dia(anterior["dia"]).label.lower()
                raise serializers.ValidationError(
                    f"Les franges del {dia} de {anterior['hora_inici']:%H:%M} a "
                    f"{anterior['hora_fi']:%H:%M} i de {seguent['hora_inici']:%H:%M} a "
                    f"{seguent['hora_fi']:%H:%M} es trepitgen."
                )
        return franges


class AdrecaSerializer(serializers.ModelSerializer):
    predeterminada = serializers.BooleanField(read_only=True)
    latitud = serializers.DecimalField(
        max_digits=9,
        decimal_places=6,
        read_only=True,
    )
    longitud = serializers.DecimalField(
        max_digits=9,
        decimal_places=6,
        read_only=True,
    )

    class Meta:
        model = Adreca
        fields = (
            "id",
            "municipi",
            "carrer",
            "pis",
            "codi_postal",
            "latitud",
            "longitud",
            "predeterminada",
        )
        read_only_fields = (
            "id",
            "latitud",
            "longitud",
            "predeterminada",
        )

    def validate_codi_postal(self, value):
        codi_postal = normalitza_codi_postal(value)
        try:
            valida_codi_postal_zona(codi_postal)
        except DjangoValidationError:
            raise serializers.ValidationError(ADRECA_FORA_ZONA_SERVEI)
        return codi_postal

    def validate(self, attrs):
        codi_postal = attrs.get("codi_postal")

        if codi_postal is None and self.instance is not None:
            codi_postal = self.instance.codi_postal

        if codi_postal is not None:
            codi_postal = normalitza_codi_postal(codi_postal)
            try:
                valida_codi_postal_zona(codi_postal)
            except DjangoValidationError:
                raise serializers.ValidationError(
                    {"codi_postal": [ADRECA_FORA_ZONA_SERVEI]}
                )
            attrs["codi_postal"] = codi_postal

        return attrs

    def create(self, validated_data):
        adreca = Adreca.objects.create(**validated_data)
        coordenades = geocodifica_adreca(adreca)

        adreca.latitud = None
        adreca.longitud = None

        if coordenades is not None:
            adreca.latitud, adreca.longitud = coordenades

        adreca.save(update_fields=["latitud", "longitud"])
        return adreca

    def update(self, instance, validated_data):
        camps_ubicacio = {
            "municipi",
            "carrer",
            "codi_postal",
        }
        ha_canviat_ubicacio = any(
            camp in validated_data
            and validated_data[camp] != getattr(instance, camp)
            for camp in camps_ubicacio
        )

        for camp, valor in validated_data.items():
            setattr(instance, camp, valor)
        instance.save()

        if ha_canviat_ubicacio:
            coordenades = geocodifica_adreca(instance)

            instance.latitud = None
            instance.longitud = None

            if coordenades is not None:
                instance.latitud, instance.longitud = coordenades

            instance.save(update_fields=["latitud", "longitud"])

        return instance

class ContrasenyaOblidadaSerializer(serializers.Serializer):
    correu = serializers.EmailField(
        error_messages={
            "invalid": CORREU_INVALID,
            "required": CAMP_OBLIGATORI,
            "blank": CAMP_OBLIGATORI,
        },
    )

    def validate_correu(self, value):
        return value.strip().lower()


def enviar_correu_canvi_contrasenya(usuari):
    """Envia a l'usuari actiu un enllaç segur per canviar la contrasenya."""
    uid = urlsafe_base64_encode(force_bytes(usuari.pk))
    token = default_token_generator.make_token(usuari)
    enllac = (
        f"{settings.FRONTEND_URL.rstrip('/')}"
        f"/canviar-contrasenya/{uid}/{token}"
    )
    send_mail(
        "Canvi de contrasenya del teu compte",
        (
            f"Hola {usuari.name},\n\n"
            "Has demanat canviar la contrasenya del teu compte. "
            "Segueix aquest enllaç per continuar:\n"
            f"{enllac}\n\n"
            "Aquest enllaç té una validesa limitada. "
            "Si no has demanat aquest canvi, ignora aquest missatge."
        ),
        settings.DEFAULT_FROM_EMAIL,
        [usuari.email],
    )

class RestablirContrasenyaSerializer(serializers.Serializer):
    contrasenya = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
        error_messages=ERRORS_OBLIGATORI,
    )

    def validate_contrasenya(self, value):
        try:
            validate_password(value, user=self.context["usuari"])
        except DjangoValidationError as error:
            raise serializers.ValidationError(
                missatges_contrasenya(error)
            ) from error
        return value


CONTRASENYA_ACTUAL_INCORRECTA = "La contrasenya actual no és correcta."


class CanviContrasenyaSerializer(serializers.Serializer):
    """Canvi de contrasenya amb la sessió iniciada (US31-T2). Contracte a `docs/api-auth.md`.

    Serveix per als tres rols. Cal la contrasenya actual, i la nova ha de passar els
    mateixos validadors que al registre, amb els mateixos missatges en català.
    Cap de les dues no es retorna mai.
    """

    contrasenya_actual = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
        error_messages={"blank": CAMP_OBLIGATORI, "required": CAMP_OBLIGATORI},
    )
    contrasenya_nova = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
        error_messages={"blank": CAMP_OBLIGATORI, "required": CAMP_OBLIGATORI},
    )

    def validate_contrasenya_actual(self, value):
        if not self.context["request"].user.check_password(value):
            raise serializers.ValidationError(CONTRASENYA_ACTUAL_INCORRECTA)
        return value

    def validate(self, attrs):
        try:
            validate_password(attrs["contrasenya_nova"], user=self.context["request"].user)
        except DjangoValidationError as error:
            raise serializers.ValidationError(
                {"contrasenya_nova": missatges_contrasenya(error)}
            ) from error
        return attrs

    def save(self):
        with transaction.atomic():
            usuari = usuari_actiu_bloquejat(self.context["request"].user)
            usuari.set_password(self.validated_data["contrasenya_nova"])
            usuari.save(update_fields=["password"])
            return usuari


CONTRASENYA_INCORRECTA = "La contrasenya no és correcta."


class EsborrarCompteSerializer(serializers.Serializer):
    """Confirmació per esborrar el compte (US31-T3): la contrasenya de l'usuari."""

    contrasenya = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
        error_messages={"blank": CAMP_OBLIGATORI, "required": CAMP_OBLIGATORI},
    )

    def validate_contrasenya(self, value):
        if not self.context["request"].user.check_password(value):
            raise serializers.ValidationError(CONTRASENYA_INCORRECTA)
        return value
