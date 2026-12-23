from django.urls import path

from . import views, gestion_reportes, usuarios

app_name = "administracion"

urlpatterns = [
    path("infracciones/<int:infraccion_id>/", usuarios.detalle_infraccion, name="detalle_infraccion"),
    path("usuarios/", usuarios.usuarios, name="usuarios"),
    path("usuarios/<int:usuario_id>/", usuarios.detalle_usuario, name="detalle_usuario"),
    path("sanciones/<int:sancion_id>/levantar/", usuarios.levantar, name="levantar_sancion"),
    path("contadores/", usuarios.contadores, name="contadores"),
    path("evidencia/<int:imagen_id>/", gestion_reportes.imagen_evidencia, name="imagen_evidencia"),
    path("reportes/", gestion_reportes.gestion_reportes, name="reportes"),
    path("reportes/<str:tipo>/<int:reporte_id>/",
         gestion_reportes.revisar_reporte, name="revisar_reporte"),
    path(
        "moderacion/",
        views.moderacion,
        name="moderacion"
    ),

    path(
        "moderacion/<int:publicacion_id>/",
        views.revisar_publicacion,
        name="revisar_publicacion"
    ),
]
