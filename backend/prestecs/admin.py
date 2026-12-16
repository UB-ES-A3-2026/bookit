from django.contrib import admin

from prestecs.models import (
    CanviEstat,
    Comanda,
    Devolucio,
    LiniaComanda,
    Notificacio,
    Pagament,
    Prestec,
)


class LiniaComandaInline(admin.TabularInline):
    model = LiniaComanda
    extra = 0


class CanviEstatInline(admin.TabularInline):
    model = CanviEstat
    extra = 0
    readonly_fields = ("estat", "moment")
    can_delete = False

    def has_add_permission(self, request, obj=None):
        # L'historial només el genera l'aplicació en canviar l'estat.
        return False


@admin.register(Comanda)
class ComandaAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "usuari",
        "biblioteca",
        "estat",
        "tipus_lliurament",
        "data_lliurament",
        "repartidor",
        "creada",
    )
    list_filter = ("estat", "tipus_lliurament")
    inlines = [LiniaComandaInline, CanviEstatInline]


@admin.register(Notificacio)
class NotificacioAdmin(admin.ModelAdmin):
    list_display = ("usuari", "comanda", "devolucio", "text", "llegida", "creada")
    list_filter = ("llegida",)
    search_fields = ("usuari__name", "usuari__email", "text")
    readonly_fields = ("usuari", "comanda", "devolucio", "text", "creada")


@admin.register(Prestec)
class PrestecAdmin(admin.ModelAdmin):
    list_display = ("llibre", "usuari", "biblioteca", "data_inici", "data_limit", "data_devolucio")
    list_filter = ("biblioteca",)
    search_fields = ("llibre__titol", "usuari__name", "usuari__email")


@admin.register(Devolucio)
class DevolucioAdmin(admin.ModelAdmin):
    """Devolucions dels préstecs (US9), per consultar-les.

    Els canvis d'estat els fa l'aplicació (programar, cancel·lar, rebre), perquè
    van lligats als préstecs i a l'estoc.
    """

    list_display = ("id", "usuari", "biblioteca", "tipus", "estat", "creada")
    list_filter = ("estat", "tipus", "biblioteca")
    search_fields = ("usuari__name", "usuari__email")
    readonly_fields = ("usuari", "biblioteca", "prestecs", "tipus", "estat", "adreca_recollida", "creada")

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Pagament)
class PagamentAdmin(admin.ModelAdmin):
    """Pagaments de l'enviament (US29). Només es consulten: els canvia Stripe."""

    list_display = ("id", "usuari", "biblioteca", "cost_enviament", "estat", "comanda", "creat")
    list_filter = ("estat",)
    search_fields = ("usuari__name", "usuari__email", "sessio_stripe", "pagament_stripe")
    readonly_fields = [camp.name for camp in Pagament._meta.fields] + ["llibres"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
