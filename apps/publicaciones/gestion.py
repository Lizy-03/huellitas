from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .models import Publicacion
from .filtros_propios import leer_filtros, sufijo_filtros, url_con_filtros


def obtener_resolucion(publicacion):

    if publicacion.estado_moderacion != Publicacion.Moderacion.APROBADA:
        return None

    if (
        publicacion.categoria == Publicacion.Categoria.PERDIDA
        and publicacion.estado_caso == Publicacion.EstadoCaso.BUSCANDO
    ):
        return (
            Publicacion.EstadoCaso.LOCALIZADA,
            "Marcar como localizada"
        )

    if (
        publicacion.categoria == Publicacion.Categoria.ENCONTRADA
        and publicacion.estado_caso == Publicacion.EstadoCaso.BUSCANDO_DUENO
    ):
        return (
            Publicacion.EstadoCaso.REUNIDA,
            "Marcar como reunida con su familia"
        )

    return None

def puede_editar_publicacion(publicacion):

    moderacion_permitida = (
        Publicacion.Moderacion.PENDIENTE,
        Publicacion.Moderacion.APROBADA,
        Publicacion.Moderacion.RECHAZADA
    )

    estados_permitidos = (
        Publicacion.EstadoCaso.DISPONIBLE,
        Publicacion.EstadoCaso.BUSCANDO,
        Publicacion.EstadoCaso.BUSCANDO_DUENO
    )

    return (
        publicacion.estado_moderacion in moderacion_permitida
        and publicacion.estado_caso in estados_permitidos
    )

def puede_eliminar_publicacion(publicacion):

    return publicacion.estado_caso != Publicacion.EstadoCaso.EN_PROCESO


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def gestionar_publicacion(request, publicacion_id):

    usuario = request.user
    filtros = leer_filtros(request.GET)

    if (
        not usuario.is_active
        or usuario.rol != "usuario"
        or not usuario.correo_verificado
    ):
        raise PermissionDenied

    publicaciones = Publicacion.objects.filter(
        autor=usuario
    ).exclude(
        estado_moderacion=Publicacion.Moderacion.ELIMINADA
    )

    if request.method == "POST":

        accion = request.POST.get("accion")

        with transaction.atomic():

            publicacion = get_object_or_404(
                publicaciones.select_for_update(),
                pk=publicacion_id
            )

            if accion == "eliminar":

                if not puede_eliminar_publicacion(publicacion):

                    messages.error(
                        request,
                        "No puedes eliminar una publicación "
                        "con una adopción en proceso."
                    )

                else:

                    publicacion.estado_moderacion = (
                        Publicacion.Moderacion.ELIMINADA
                    )

                    publicacion.save(
                        update_fields=[
                            "estado_moderacion",
                            "fecha_actualizacion"
                        ]
                    )
                    
                    publicacion.guardados.all().delete()
                    
                    publicacion.solicitudes_adopcion.filter(
                        estado="pendiente"
                    ).update(
                        estado="cancelada",
                        motivo_respuesta=(
                            "La publicación fue eliminada "
                            "por su propietario."
                        ),
                        fecha_respuesta=timezone.now(),
                        fecha_actualizacion=timezone.now()
                    )

                    messages.success(
                        request,
                        "La publicación se eliminó correctamente."
                    )

                    return redirect(url_con_filtros(
                        "publicaciones:mis_publicaciones", filtros
                    ))

            elif accion == "resolver":

                if not usuario.correo_verificado:
                    raise PermissionDenied

                resolucion = obtener_resolucion(publicacion)

                if resolucion is None:

                    messages.error(
                        request,
                        "Esta publicación no puede marcarse como resuelta."
                    )

                else:

                    publicacion.estado_caso = resolucion[0]

                    publicacion.fecha_resolucion = (
                        timezone.now()
                    )

                    publicacion.save(
                        update_fields=[
                            "estado_caso",
                            "fecha_resolucion",
                            "fecha_actualizacion"
                        ]
                    )

                    messages.success(
                        request,
                        "El estado de la publicación se actualizó correctamente."
                    )

            else:

                messages.error(
                    request,
                    "La acción solicitada no es válida."
                )

        return redirect(url_con_filtros(
            "publicaciones:gestionar", filtros,
            publicacion_id=publicacion_id
        ))

    publicacion = get_object_or_404(
        publicaciones.select_related(
            "autor"
        ).prefetch_related(
            "fotografias"
        ),
        pk=publicacion_id
    )

    resolucion = obtener_resolucion(publicacion)

    contexto = {
        "publicacion": publicacion,
        "retorno_listado": url_con_filtros("publicaciones:mis_publicaciones", filtros),
        "sufijo_filtros": sufijo_filtros(filtros),
        "puede_editar": puede_editar_publicacion(publicacion),
        "puede_eliminar": puede_eliminar_publicacion(publicacion),
        "accion_resolver": (
            resolucion[1]
            if resolucion and usuario.correo_verificado
            else None
        )
    }

    return render(
        request,
        "publicaciones/gestionar.html",
        contexto
    )
