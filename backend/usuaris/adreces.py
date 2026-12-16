"""Adreça que es fa servir per defecte en els lliuraments i les recollides (US33)."""

from usuaris.models import Adreca


def text_adreca(adreca):
    """Escriu una adreça desada com a text, en el format de les comandes."""

    return f"{adreca.carrer}, {adreca.pis}, {adreca.codi_postal} {adreca.municipi}"


def adreca_per_defecte(usuari):
    """Retorna l'adreça predeterminada de l'usuari com a text.

    Si l'usuari no té cap adreça marcada com a predeterminada, retorna l'adreça
    del perfil, que pot ser buida.
    """

    adreca = Adreca.objects.filter(usuari=usuari, predeterminada=True).first()
    if adreca is not None:
        return text_adreca(adreca)
    return usuari.address or ""
