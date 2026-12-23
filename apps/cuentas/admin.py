from django.contrib import admin

from .models import Usuario


@admin.register(Usuario)
class UsuarioAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "email",
        "first_name",
        "last_name",
        "rol",
        "correo_verificado",
        "is_active",
        "date_joined",
    )

    list_filter = (
        "rol",
        "correo_verificado",
        "is_active",
        "tema",
    )

    search_fields = (
        "email",
        "first_name",
        "last_name",
    )

    ordering = ("-date_joined",)

    fields = (
        "email",
        "first_name",
        "last_name",
        "rol",
        "correo_verificado",
        "is_active",
        "foto_perfil",
        "ubicacion",
        "sobre_mi",
        "tema",
        "date_joined",
        "last_login",
        "fecha_aceptacion_terminos",
    )

    readonly_fields = fields

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
