from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from apps.publicaciones.models import Publicacion

from .models import HistorialAdministrativo
from apps.cuentas.avisos import avisar
from .forms import ModeracionForm


def comprobar_administrador(usuario):

    if not (
        usuario.is_authenticated
        and usuario.is_active
        and usuario.is_staff
        and usuario.correo_verificado
        and usuario.rol == "administrador"
    ):

        raise PermissionDenied


@never_cache
@login_required
def moderacion(request):

    comprobar_administrador(request.user)

    publicaciones = Publicacion.objects.filter(
        estado_moderacion=Publicacion.Moderacion.PENDIENTE
    ).select_related("autor").prefetch_related(
        "fotografias"
    ).order_by("fecha_creacion")

    return render(
        request,
        "administracion/moderacion.html",
        {"publicaciones": publicaciones}
    )


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def revisar_publicacion(request, publicacion_id):

    comprobar_administrador(request.user)

    publicacion = get_object_or_404(
        Publicacion.objects.select_related("autor")
        .prefetch_related("fotografias"),
        pk=publicacion_id
    )

    form = ModeracionForm(
        request.POST if request.method == "POST" else None
    )

    if request.method == "POST" and form.is_valid():

        with transaction.atomic():

            publicacion = get_object_or_404(
                Publicacion.objects.select_for_update(),
                pk=publicacion_id
            )

            if (
                publicacion.estado_moderacion
                != Publicacion.Moderacion.PENDIENTE
            ):

                messages.info(
                    request,
                    "Esta publicación ya fue revisada."
                )

                return redirect("administracion:moderacion")

            accion = form.cleaned_data["accion"]

            if accion == "aprobar":

                publicacion.estado_moderacion = (
                    Publicacion.Moderacion.APROBADA
                )

                publicacion.fecha_aprobacion = timezone.now()
                publicacion.motivo_moderacion = ""

                motivo = ""

            else:

                publicacion.estado_moderacion = (
                    Publicacion.Moderacion.RECHAZADA
                )

                motivo = form.cleaned_data["motivo"]
                publicacion.motivo_moderacion = motivo

            publicacion.save(update_fields=[
                "estado_moderacion",
                "fecha_aprobacion",
                "motivo_moderacion",
                "fecha_actualizacion"
            ])

            avisar(
                publicacion.autor_id,
                "publicacion",
                publicacion.pk,
                "Revisión de publicación",
                f"Tu publicación {publicacion} fue {publicacion.get_estado_moderacion_display().lower()}."
            )

            HistorialAdministrativo.objects.create(
                administrador=request.user,
                publicacion=publicacion,
                accion=accion,
                motivo=motivo
            )

        messages.success(
            request,
            "La revisión se registró correctamente."
        )

        return redirect("administracion:moderacion")

    return render(
        request,
        "administracion/revisar_publicacion.html",
        {
            "publicacion": publicacion,
            "form": form
        }
    )
