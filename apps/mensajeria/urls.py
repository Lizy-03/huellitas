from django.urls import path

from . import views
from apps.administracion.reportes_usuario import reportar_mensaje


app_name = "mensajeria"

urlpatterns = [
    path("mensaje/<int:mensaje_id>/imagen/", views.imagen_mensaje, name="imagen"),

    path(
        "",
        views.bandeja,
        name="bandeja"
    ),

    path(
        "publicacion/<int:publicacion_id>/",
        views.contactar_publicacion,
        name="contactar_publicacion"
    ),

    path(
        "solicitud/<int:solicitud_id>/",
        views.contactar_solicitud,
        name="contactar_solicitud"
    ),

    path(
        "no-leidos/",
        views.no_leidos,
        name="no_leidos"
    ),

    path(
        "mensaje/<int:mensaje_id>/reportar/",
        reportar_mensaje,
        name="reportar_mensaje"
    ),

    path(
        "<int:conversacion_id>/",
        views.detalle,
        name="detalle"
    ),

]
