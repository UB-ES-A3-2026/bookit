"""Rutes de l'API del mòdul cataleg."""

from django.urls import path

from cataleg.views import (
    CatalegBibliotecaView,
    CercaLlibresView,
    ExemplarsCatalegBibliotecaView,
    LlibreCatalegBibliotecaView,
)

from cataleg.views import (
    BibliotequesAmbEstocLlibreView,
    LlibreDetallView,
    LlistaEsperaLlibreView,
    MevaLlistaEsperaView,
    ValoracioLlibreView,
)

app_name = "cataleg"

urlpatterns = [
    path("llibres/", CercaLlibresView.as_view(), name="cerca-llibres"),
    path("llibres/<int:id>/", LlibreDetallView.as_view(), name="detall-llibre"),
    path(
        "biblioteca/llibres/",
        CatalegBibliotecaView.as_view(),
        name="cataleg-biblioteca",
    ),
    path(
        "biblioteca/llibres/<int:id>/",
        LlibreCatalegBibliotecaView.as_view(),
        name="llibre-cataleg-biblioteca",
    ),
    path(
        "biblioteca/llibres/<int:id>/exemplars/",
        ExemplarsCatalegBibliotecaView.as_view(),
        name="exemplars-cataleg-biblioteca",
    ),
    path(
        "llibres/<int:id>/biblioteques/",
        BibliotequesAmbEstocLlibreView.as_view(),
        name="biblioteques-amb-estoc-llibre",
    ),

    path(
        "llibres/<int:id>/llista-espera/",
        LlistaEsperaLlibreView.as_view(),
        name="llista-espera-llibre",
    ),
    path("llista-espera/", MevaLlistaEsperaView.as_view(), name="meva-llista-espera"),
    path(
        "llibres/<int:id>/valoracio/",
        ValoracioLlibreView.as_view(),
        name="valoracio-llibre",
    ),
]
