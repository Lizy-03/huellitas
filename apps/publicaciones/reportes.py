from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from apps.principal.navegacion import volver_a, conservar_origen
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from apps.mensajeria.consultas import conversacion_de_origen
from apps.administracion.evidencias import datos_publicacion, guardar_originales, guardar_adjuntas
from apps.administracion.sanciones import cuenta_restringida
from .consultas import publicaciones_visibles
from .forms import ReportePublicacionForm
from .models import Publicacion, ReportePublicacion, SolicitudAdopcion


def usuario_habilitado_para_reportar(usuario):
    return (usuario.is_authenticated and usuario.is_active and usuario.rol == "usuario"
            and usuario.correo_verificado and not cuenta_restringida(usuario.pk))


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def reportar_publicacion(request, publicacion_id, solicitud_id=None):
    usuario = request.user
    if not usuario_habilitado_para_reportar(usuario):
        raise PermissionDenied

    if solicitud_id is not None:
        # El solicitante puede reportar el anuncio del propietario aun retirado.
        solicitud = get_object_or_404(SolicitudAdopcion, pk=solicitud_id,
                                      solicitante=usuario, publicacion_id=publicacion_id)
        publicaciones = Publicacion.objects.select_related("autor").prefetch_related("fotografias")
        retorno = reverse("publicaciones:detalle_solicitud", args=[solicitud.pk])
    else:
        publicaciones = publicaciones_visibles()
        retorno = reverse("publicaciones:detalle", args=[publicacion_id])
        origen = conversacion_de_origen(request, publicacion_id=publicacion_id)
        if origen:
            retorno += f"?desde_chat={origen}"

    publicacion = get_object_or_404(publicaciones, pk=publicacion_id)
    retorno = volver_a(
        request,
        retorno,
        "publicaciones:detalle_solicitud" if solicitud_id else "publicaciones:detalle"
    )
    if publicacion.autor_id == usuario.pk:
        raise PermissionDenied
    evidencia, version, fotos = datos_publicacion(publicacion)

    form = ReportePublicacionForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None,
        initial={"version": version},
    )
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            publicacion = get_object_or_404(publicaciones.select_for_update(of=("self",)), pk=publicacion_id)
            evidencia, version, fotos = datos_publicacion(publicacion)
            if form.cleaned_data["version"] != version:
                messages.info(request, "La publicación cambió. Revisa la información antes de reportarla.")
                return redirect(request.get_full_path())
            reporte, creado = ReportePublicacion.objects.get_or_create(
                publicacion=publicacion, reportante=usuario, version=version,
                defaults={
                    "motivo": form.cleaned_data["motivo"],
                    "detalle": form.cleaned_data["detalle"],
                    "evidencia": evidencia
                },
            )
            if creado:
                guardar_originales("publicacion", reporte.pk, [f.imagen for f in fotos])
                guardar_adjuntas("publicacion", reporte.pk, form.cleaned_data)
        messages.info(
            request,
            "Tu reporte fue enviado." if creado else "Ya reportaste esta versión de la publicación."
        )
        return redirect(retorno)
    if request.method == "GET" and ReportePublicacion.objects.filter(
        publicacion=publicacion,
        reportante=usuario,
        version=version
    ).exists():
        messages.info(request, "Ya reportaste esta versión de la publicación.")
        return redirect(retorno)
    return render(request, "publicaciones/reportar.html", {"publicacion": publicacion, "form": form, "retorno": retorno,
        "publicacion_visible": publicaciones_visibles().filter(pk=publicacion_id).exists()})
