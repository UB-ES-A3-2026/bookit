"""Rutes de l'API del mòdul prestecs."""

from django.urls import path

from prestecs.views import (
    AvisStripeView,
    CancellarComandaView,
    CompletarParadaView,
    ComandaLlestaView,
    ComandaRecollidaView,
    ComandesBibliotecaView,
    ComandesView,
    CostEnviamentView,
    FallarParadaView,
    NotificacioLlegidaView,
    NotificacionsLlegidesView,
    NotificacionsView,
    PagamentsView,
    PagamentView,
    PrestecsView,
    RutaAvuiView,
    RutaDemaView,
    RecorregutRutaAvuiView,
)
from prestecs.views_devolucions import (
    CancellarDevolucioView,
    DevolucioRebudaView,
    DevolucionsBibliotecaView,
    DevolucionsView,
)

app_name = "prestecs"

urlpatterns = [
    path("comandes/", ComandesView.as_view(), name="comandes"),
    path("comandes/cost-enviament/", CostEnviamentView.as_view(), name="cost-enviament"),
    path("comandes/<int:pk>/cancellar/", CancellarComandaView.as_view(), name="cancellar-comanda"),
    path("pagaments/", PagamentsView.as_view(), name="pagaments"),
    path("pagaments/webhook/", AvisStripeView.as_view(), name="webhook-stripe"),
    path("pagaments/<int:pk>/", PagamentView.as_view(), name="pagament"),
    path("prestecs/", PrestecsView.as_view(), name="prestecs"),
    path("devolucions/", DevolucionsView.as_view(), name="devolucions"),
    path(
        "devolucions/<int:pk>/cancellar/",
        CancellarDevolucioView.as_view(),
        name="cancellar-devolucio",
    ),
    path("notificacions/", NotificacionsView.as_view(), name="notificacions"),
    path(
        "notificacions/<int:pk>/llegida/",
        NotificacioLlegidaView.as_view(),
        name="notificacio-llegida",
    ),
    path(
        "notificacions/llegides/",
        NotificacionsLlegidesView.as_view(),
        name="notificacions-llegides",
    ),
    path(
        "biblioteca/devolucions/",
        DevolucionsBibliotecaView.as_view(),
        name="devolucions-biblioteca",
    ),
    path(
        "biblioteca/devolucions/<int:pk>/rebuda/",
        DevolucioRebudaView.as_view(),
        name="devolucio-rebuda",
    ),
    path(
        "biblioteca/comandes/",
        ComandesBibliotecaView.as_view(),
        name="comandes-biblioteca",
    ),
    path(
        "biblioteca/comandes/<int:pk>/preparada/",
        ComandaLlestaView.as_view(),
        name="comanda-llesta",
    ),
    path(
        "biblioteca/comandes/<int:pk>/recollida/",
        ComandaRecollidaView.as_view(),
        name="comanda-recollida",
    ),
    path(
        "repartidor/ruta-avui/",
        RutaAvuiView.as_view(),
        name="ruta-avui-repartidor",
    ),
    path(
        "repartidor/ruta-dema/",
        RutaDemaView.as_view(),
        name="ruta-dema-repartidor",
    ),
    path(
        "repartidor/parades/<int:pk>/completar/",
        CompletarParadaView.as_view(),
        name="completar-parada",
    ),
    path(
        "repartidor/parades/<int:pk>/fallida/",
        FallarParadaView.as_view(),
        name="fallar-parada",
    ),
    path(
        "repartidor/ruta-avui/recorregut/",
        RecorregutRutaAvuiView.as_view(),
        name="recorregut-ruta-avui-repartidor",
    ),
]
