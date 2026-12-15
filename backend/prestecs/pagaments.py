"""Pagament del cost d'enviament amb Stripe Checkout (US29).

Només es fa servir el mode de prova de Stripe: amb una clau que no sigui de
prova, o sense clau, el pagament no està disponible i no es crida Stripe.
"""

import stripe
from django.conf import settings

# Pàgines del frontend on Stripe torna l'usuari després de pagar o de desistir.
RUTA_PAGAMENT_CORRECTE = "/pagament/correcte"
RUTA_PAGAMENT_CANCELLAT = "/pagament/cancellat"


class AvisNoValid(Exception):
    """L'avís no ve de Stripe: falta el secret, la signatura o el cos no és vàlid."""


class PagamentNoDisponible(Exception):
    """No es pot crear el pagament: falta la clau de prova o Stripe ha fallat."""


def clau_de_prova():
    """Retorna la clau secreta de Stripe si és de prova; si no, el pagament no està disponible."""
    clau = settings.STRIPE_SECRET_KEY
    if not clau.startswith("sk_test_"):
        raise PagamentNoDisponible("No hi ha cap clau de prova de Stripe configurada.")
    return clau


def client_stripe():
    return stripe.StripeClient(clau_de_prova())


def en_centims(euros):
    return int(euros * 100)


def crea_sessio_pagament(pagament):
    """Crea la sessió de Stripe Checkout del pagament i en retorna (id, url).

    L'import surt del pagament, que el calcula el backend, mai de la petició.
    """
    client = client_stripe()
    parametres = {
        "mode": "payment",
        "line_items": [
            {
                "price_data": {
                    "currency": "eur",
                    "unit_amount": en_centims(pagament.cost_enviament),
                    "product_data": {"name": "Enviament a domicili"},
                },
                "quantity": 1,
            }
        ],
        "client_reference_id": str(pagament.pk),
        "metadata": {"pagament": str(pagament.pk)},
        "success_url": (
            f"{settings.FRONTEND_URL}{RUTA_PAGAMENT_CORRECTE}?pagament={pagament.pk}"
        ),
        "cancel_url": (
            f"{settings.FRONTEND_URL}{RUTA_PAGAMENT_CANCELLAT}?pagament={pagament.pk}"
        ),
    }
    try:
        sessio = client.v1.checkout.sessions.create(params=parametres)
    except stripe.StripeError as error:
        raise PagamentNoDisponible(str(error)) from error
    return sessio.id, sessio.url


def verifica_avis(cos, signatura):
    """Comprova que un avís del webhook l'ha enviat Stripe i en retorna l'esdeveniment.

    Stripe signa cada avís amb el secret del webhook. Sense aquesta comprovació,
    qualsevol podria fer passar un pagament per cobrat.
    """
    secret = settings.STRIPE_WEBHOOK_SECRET
    if not secret.startswith("whsec_") or not signatura:
        raise AvisNoValid("Falta el secret del webhook o la signatura.")
    try:
        avis = stripe.Webhook.construct_event(cos, signatura, secret)
    except (ValueError, stripe.SignatureVerificationError) as error:
        raise AvisNoValid(str(error)) from error
    # Els objectes de Stripe no es fan servir com a diccionaris; el contingut sí.
    return avis.to_dict()


def retorna_import(id_pagament_stripe):
    """Demana a Stripe la devolució completa d'un pagament i en retorna l'identificador."""
    client = client_stripe()
    try:
        devolucio = client.v1.refunds.create(params={"payment_intent": id_pagament_stripe})
    except stripe.StripeError as error:
        raise PagamentNoDisponible(str(error)) from error
    return devolucio.id
