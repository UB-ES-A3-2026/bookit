"""Fixtures compartides dels tests de prestecs.

Cap test crida Stripe: `stripe_fals` substitueix el client per un que recorda els
paràmetres de cada crida, i `paga_comanda` fa el camí d'una comanda a domicili
(US29): inicia el pagament i el confirma com si Stripe l'hagués cobrat.
"""

from types import SimpleNamespace

import pytest

from prestecs.models import Pagament
from prestecs.serializers import ComandaSerializer
from prestecs.serveis import confirma_pagament

CLAU_PROVA = "sk_test_clau_de_prova"
URL_STRIPE = "https://checkout.stripe.com/c/pay/cs_test_123"


class StripeFals:
    """Fa de client de Stripe: sessions de Checkout i devolucions."""

    def __init__(self):
        self.error = None
        self.parametres = []
        self.devolucions = []
        self.claus = []
        self.v1 = SimpleNamespace(
            checkout=SimpleNamespace(sessions=SimpleNamespace(create=self.crea_sessio)),
            refunds=SimpleNamespace(create=self.crea_devolucio),
        )

    def crea_sessio(self, params):
        self.parametres.append(params)
        if self.error:
            raise self.error
        return SimpleNamespace(id=f"cs_test_{len(self.parametres)}", url=URL_STRIPE)

    def crea_devolucio(self, params):
        self.devolucions.append(params)
        if self.error:
            raise self.error
        return SimpleNamespace(id=f"re_test_{len(self.devolucions)}")


@pytest.fixture
def stripe_fals(monkeypatch, settings):
    """Substitueix el client de Stripe i configura una clau de prova."""
    settings.STRIPE_SECRET_KEY = CLAU_PROVA
    fals = StripeFals()

    def client(clau):
        fals.claus.append(clau)
        return fals

    monkeypatch.setattr("prestecs.pagaments.stripe.StripeClient", client)
    return fals


@pytest.fixture
def paga_comanda(stripe_fals):
    """Demana una comanda a domicili pagant-la i retorna la comanda com la dona l'API."""

    def paga(client, **dades):
        resposta = client.post("/api/prestecs/pagaments/", dades, format="json")
        assert resposta.status_code == 201, resposta.json()
        pagament = Pagament.objects.get(pk=resposta.json()["id"])
        confirma_pagament(pagament.sessio_stripe, f"pi_test_{pagament.pk}")
        pagament.refresh_from_db()
        assert pagament.comanda is not None, pagament.motiu
        return ComandaSerializer(pagament.comanda).data

    return paga
