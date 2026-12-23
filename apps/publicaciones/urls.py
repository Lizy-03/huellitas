from django.urls import path

from . import views
from . import gestion
from . import edicion
from . import guardadas
from . import solicitudes
from . import decisiones
from . import reportes

app_name = "publicaciones"

urlpatterns = [
    path(
        "solicitudes/<int:solicitud_id>/publicacion/<int:publicacion_id>/reportar/",
        reportes.reportar_publicacion,
        name="reportar_desde_solicitud"
    ),

    path(
        "crear/",
        views.crear_publicacion,
        name="crear"
    ),

    path(
        "mis-publicaciones/",
        views.mis_publicaciones,
        name="mis_publicaciones"
    ),

    path(
        "foto/<int:fotografia_id>/",
        views.ver_fotografia,
        name="foto"
    ),

    path(
        "<int:publicacion_id>/",
        views.detalle,
        name="detalle"
    ),

    path(
        "mis-publicaciones/<int:publicacion_id>/",
        gestion.gestionar_publicacion,
        name="gestionar"
    ),
    
    path(
        "mis-publicaciones/<int:publicacion_id>/editar/",
        edicion.editar_publicacion,
        name="editar"
    ),
    
        path(
        "guardadas/",
        guardadas.publicaciones_guardadas,
        name="guardadas"
    ),

    path(
        "<int:publicacion_id>/reportar/",
        reportes.reportar_publicacion,
        name="reportar"
    ),

    path(
        "<int:publicacion_id>/guardar/",
        guardadas.gestionar_guardada,
        name="gestionar_guardada"
    ),
    
        path(
        "solicitudes/",
        solicitudes.listado_solicitudes,
        name="solicitudes"
    ),

    path(
        "solicitudes/pendientes/",
        solicitudes.pendientes_recibidas,
        name="pendientes_recibidas"
    ),

    path(
        "solicitudes/<int:solicitud_id>/",
        solicitudes.detalle_solicitud,
        name="detalle_solicitud"
    ),

    path(
        "<int:publicacion_id>/solicitar-adopcion/",
        solicitudes.solicitar_adopcion,
        name="solicitar_adopcion"
    ),
    
    path(
    "solicitudes/<int:solicitud_id>/gestionar/",
    decisiones.gestionar_solicitud,
    name="gestionar_solicitud"
    ),  
]
