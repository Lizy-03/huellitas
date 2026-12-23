from urllib.parse import urlencode
from django.urls import reverse
from apps.principal.navegacion import conservar_origen
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from .models import Publicacion, SolicitudAdopcion
from apps.cuentas.avisos import avisar
from .consultas import publicaciones_visibles
from apps.administracion.sanciones import cuenta_restringida


@never_cache
@login_required
@require_POST
def gestionar_solicitud(request, solicitud_id):

    usuario = request.user

    if (
        not usuario.is_active
        or not usuario.correo_verificado
        or usuario.rol != "usuario"
    ):
        raise PermissionDenied

    referencia = get_object_or_404(
        SolicitudAdopcion.objects.filter(
            Q(solicitante=usuario)
            | Q(publicacion__autor=usuario)
        ).only("publicacion_id"),
        pk=solicitud_id
    )

    accion = request.POST.get("accion", "")
    motivo = request.POST.get("motivo", "").strip()

    def volver():
        filtros = urlencode({
            "estado": request.GET.get("estado", "")[:20],
            "pagina": request.GET.get("pagina", "1")[:12]
        })
        return redirect(conservar_origen(
            request,
            reverse("publicaciones:detalle_solicitud", args=[solicitud_id])+"?"+filtros
        ))

    def error(texto):
        messages.error(request, texto)
        return volver()

    with transaction.atomic():

        publicacion = get_object_or_404(
            Publicacion.objects.select_for_update(),
            pk=referencia.publicacion_id
        )

        solicitud = get_object_or_404(
            SolicitudAdopcion.objects.select_for_update(),
            pk=solicitud_id,
            publicacion=publicacion
        )

        es_propietario = (
            publicacion.autor_id == usuario.id
        )

        es_solicitante = (
            solicitud.solicitante_id == usuario.id
        )

        if not (es_propietario or es_solicitante):
            raise PermissionDenied

        if publicacion.categoria != "adopcion":
            return error("La publicación no corresponde a una adopción.")

        ahora = timezone.now()

        visible = publicaciones_visibles().filter(
            pk=publicacion.pk
        ).exists()

        modificar_publicacion = False

        # Aprobar una solicitud.

        if accion == "aprobar":

            if not es_propietario:
                raise PermissionDenied

            if (
                solicitud.estado != "pendiente"
                or publicacion.estado_caso != "disponible"
                or not visible
            ):
                return error(
                    "Esta solicitud ya no puede aprobarse."
                )

            solicitante = solicitud.solicitante

            if (
                not solicitante.is_active
                or not solicitante.correo_verificado
                or solicitante.rol != "usuario"
                or cuenta_restringida(solicitante.pk)
            ):
                return error(
                    "La cuenta del solicitante no está habilitada."
                )

            if publicacion.solicitudes_adopcion.filter(
                estado="aprobada"
            ).exists():
                return error(
                    "Ya existe una solicitud aprobada."
                )

            solicitud.estado = "aprobada"
            solicitud.motivo_respuesta = ""

            publicacion.estado_caso = "en_proceso"

            modificar_publicacion = True

            mensaje = (
                "Solicitud aprobada. "
                "La adopción está en proceso."
            )

        # Rechazar una solicitud.

        elif accion == "rechazar":

            if not es_propietario:
                raise PermissionDenied

            if solicitud.estado != "pendiente":
                return error(
                    "Solo puedes rechazar solicitudes pendientes."
                )

            if not motivo:
                return error(
                    "Debes indicar el motivo del rechazo."
                )

            if len(motivo) > 500:
                return error(
                    "El motivo no puede superar los 500 caracteres."
                )

            solicitud.estado = "rechazada"
            solicitud.motivo_respuesta = motivo

            mensaje = "Solicitud rechazada."

        # Cancelar una solicitud.

        elif accion == "cancelar":

            if solicitud.estado not in (
                "pendiente",
                "aprobada"
            ):
                return error(
                    "Esta solicitud ya no puede cancelarse."
                )

            if (
                solicitud.estado == "pendiente"
                and not es_solicitante
            ):
                raise PermissionDenied

            if solicitud.estado == "aprobada":

                if publicacion.estado_caso != "en_proceso":
                    return error(
                        "La adopción ya no está en proceso."
                    )

                publicacion.estado_caso = "disponible"

                modificar_publicacion = True

            solicitud.estado = "cancelada"

            if es_propietario:

                solicitud.motivo_respuesta = (
                    "La adopción fue cancelada por el propietario."
                )

            else:

                solicitud.motivo_respuesta = (
                    "La solicitud fue cancelada por el solicitante."
                )

            mensaje = "Solicitud cancelada correctamente."

        # Confirmar que la mascota fue entregada.

        elif accion == "completar":
            if cuenta_restringida(solicitud.solicitante_id):
                return error("La cuenta del solicitante está restringida.")

            if not es_propietario:
                raise PermissionDenied

            if (
                solicitud.estado != "aprobada"
                or publicacion.estado_caso != "en_proceso"
                or not visible
            ):
                return error(
                    "Esta adopción no puede confirmarse."
                )

            solicitud.estado = "completada"

            solicitud.motivo_respuesta = (
                "El propietario confirmó la entrega de la mascota."
            )

            publicacion.estado_caso = "adoptada"
            publicacion.fecha_resolucion = ahora

            modificar_publicacion = True

            pendientes = list(publicacion.solicitudes_adopcion.filter(estado="pendiente").values_list("pk", "solicitante_id"))
            publicacion.solicitudes_adopcion.filter(
                estado="pendiente"
            ).update(
                estado="rechazada",
                motivo_respuesta="La mascota ya fue adoptada.",
                fecha_respuesta=ahora,
                fecha_actualizacion=ahora
            )

            for solicitud_pk, destinatario_pk in pendientes:
                avisar(
                    destinatario_pk,
                    "solicitud",
                    solicitud_pk,
                    "Solicitud actualizada",
                    f"{publicacion} ya fue adoptada."
                )
            mensaje = "Adopción completada correctamente."

        else:

            return error("La acción seleccionada no es válida.")

        solicitud.fecha_respuesta = ahora

        solicitud.save(update_fields=[
            "estado",
            "motivo_respuesta",
            "fecha_respuesta",
            "fecha_actualizacion"
        ])

        destinatario = solicitud.solicitante_id if es_propietario else publicacion.autor_id
        avisar(
            destinatario,
            "solicitud",
            solicitud.pk,
            "Solicitud actualizada",
            f"La solicitud para {publicacion} está {solicitud.get_estado_display().lower()}."
        )

        if modificar_publicacion:

            publicacion.save(update_fields=[
                "estado_caso",
                "fecha_resolucion",
                "fecha_actualizacion"
            ])

    messages.success(request, mensaje)

    return volver()
