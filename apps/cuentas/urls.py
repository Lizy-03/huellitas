from django.urls import path
from django.contrib.auth.views import LoginView, LogoutView

from . import views, avisos, documentos
from .forms import InicioSesionForm
from . import recuperacion
from . import perfil
from . import configuracion
from . import gestion_cuenta
from apps.administracion.reportes_usuario import reportar_perfil
from apps.administracion import usuarios as sanciones

app_name = "cuentas"

urlpatterns = [
    path("notificaciones/", avisos.listado, name="notificaciones"),
    path("notificaciones/contador/", avisos.contador, name="contador_notificaciones"),
    path("notificaciones/leidas/", avisos.marcar, name="marcar_notificaciones"),
    path("documentos/", documentos.aceptar, name="documentos"),
    path("documentos/confirmar-lectura/", documentos.confirmar_lectura, name="confirmar_lectura_documento"),
    path("estado-cuenta/", sanciones.mis_sanciones, name="mis_sanciones"),
    path("estado-cuenta/leidas/", sanciones.marcar_leidas, name="marcar_sanciones_leidas"),
    path(
        "registro/",
        views.registro,
        name="registro"
    ),

    path(
        "iniciar-sesion/",
        LoginView.as_view(
            template_name="cuentas/autenticacion.html",
            authentication_form=InicioSesionForm,
            redirect_authenticated_user=True
        ),
        name="login"
    ),

    path(
        "cerrar-sesion/",
        LogoutView.as_view(),
        name="logout"
    ),

    path(
        "verificacion/",
        views.verificacion_pendiente,
        name="verificacion_pendiente"
    ),

    path(
        "reenviar-verificacion/",
        views.reenviar_verificacion,
        name="reenviar_verificacion"
    ),

    path(
        "verificar/<str:token>/",
        views.verificar,
        name="verificar"
    ),

        path(
        "recuperar-contrasena/",
        recuperacion.solicitar_recuperacion,
        name="recuperar"
    ),

    path(
        "recuperacion-enviada/",
        recuperacion.recuperacion_enviada,
        name="recuperacion_enviada"
    ),

    path(
        "restablecer/<str:token>/",
        recuperacion.restablecer,
        name="restablecer"
    ),

    path(
        "recuperacion-completa/",
        recuperacion.recuperacion_completa,
        name="recuperacion_completa"
    ),

        path(
        "mi-perfil/",
        perfil.mi_perfil,
        name="mi_perfil"
    ),

    path(
        "editar-perfil/",
        perfil.editar_perfil,
        name="editar_perfil"
    ),

    path(
        "perfil/<int:usuario_id>/reportar/",
        reportar_perfil,
        name="reportar_perfil"
    ),

    path(
        "perfil/<int:usuario_id>/",
        perfil.perfil_publico,
        name="perfil_publico"
    ),

        path(
        "configuracion/",
        configuracion.configuracion,
        name="configuracion"
    ),

    path(
        "guardar-tema/",
        configuracion.guardar_tema,
        name="guardar_tema"
    ),

        path(
        "cambiar-correo/",
        gestion_cuenta.cambiar_correo,
        name="cambiar_correo"
    ),

    path(
        "confirmar-correo/<str:token>/",
        gestion_cuenta.confirmar_correo,
        name="confirmar_correo"
    ),

    path(
        "solicitar-eliminacion/",
        gestion_cuenta.solicitar_eliminacion,
        name="solicitar_eliminacion"
    ),

    path(
        "cancelar-eliminacion/",
        gestion_cuenta.cancelar_eliminacion,
        name="cancelar_eliminacion"
    ),
]
