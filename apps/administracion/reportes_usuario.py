from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from apps.principal.navegacion import volver_a, conservar_origen
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from apps.mensajeria.consultas import conversacion_de_origen
from apps.mensajeria.models import Mensaje
from apps.publicaciones.reportes import usuario_habilitado_para_reportar

from .consultas_reportes import evidencia_perfil, huella_perfil
from .forms import ReporteMensajeForm, ReportePerfilForm
from .models import ReporteMensaje, ReportePerfil, ImagenEvidencia
from .evidencias import guardar_adjuntas, guardar_originales
from apps.mensajeria.models import ImagenMensaje


def comprobar_reportante(usuario):
    if not usuario_habilitado_para_reportar(usuario):
        raise PermissionDenied


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def reportar_mensaje(request, mensaje_id):

    usuario = request.user
    comprobar_reportante(usuario)

    mensaje = get_object_or_404(
        Mensaje.objects.filter(
            Q(conversacion__interesado=usuario)
            | Q(conversacion__publicacion__autor=usuario)
        ).select_related("remitente", "conversacion__publicacion"),
        pk=mensaje_id
    )

    if (
        mensaje.remitente_id == usuario.pk
        or mensaje.remitente.rol != "usuario"
        or mensaje.remitente_id not in (
            mensaje.conversacion.interesado_id,
            mensaje.conversacion.publicacion.autor_id
        )
    ):
        raise PermissionDenied

    retorno = reverse("mensajeria:detalle", args=[mensaje.conversacion_id])

    pagina = request.GET.get("historial", "1")
    if pagina.isascii() and pagina.isdecimal() and 1 < int(pagina[:8]) and len(pagina) <= 8:
        retorno += f"?historial={int(pagina)}"

    retorno = volver_a(request, retorno, "mensajeria:detalle")

    if ReporteMensaje.objects.filter(mensaje=mensaje, reportante=usuario).exists():
        messages.info(request, "Ya reportaste este mensaje.")
        return redirect(retorno)

    form = ReporteMensajeForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None
    )

    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            reporte, creado = ReporteMensaje.objects.get_or_create(
                mensaje=mensaje, reportante=usuario,
                defaults={"motivo": form.cleaned_data["motivo"], "detalle": form.cleaned_data["detalle"]},
            )
            if creado:
                imagen = ImagenMensaje.objects.filter(mensaje=mensaje).first()
                if imagen:
                    ImagenEvidencia.objects.create(
                        tipo="mensaje",
                        reporte_id=reporte.pk,
                        clase="original",
                        orden=1,
                        contenido=imagen.contenido
                    )
                guardar_adjuntas("mensaje", reporte.pk, form.cleaned_data)
        if creado:
            messages.success(request, "Tu reporte de mensaje fue enviado.")
        else:
            messages.info(request, "Ya reportaste este mensaje.")

        return redirect(retorno)

    return render(
        request,
        "administracion/reportar_elemento.html",
        {
            "tipo": "mensaje",
            "mensaje": mensaje,
            "form": form,
            "retorno": retorno,
            "tiene_imagen": ImagenMensaje.objects.filter(mensaje=mensaje).exists()
        }
    )


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def reportar_perfil(request, usuario_id):

    usuario = request.user
    comprobar_reportante(usuario)

    if usuario.pk == usuario_id:
        raise PermissionDenied

    perfiles = get_user_model().objects.filter(
        is_active=True, correo_verificado=True, rol="usuario"
    )

    perfil = get_object_or_404(perfiles, pk=usuario_id)
    evidencia = evidencia_perfil(perfil)
    version = huella_perfil(evidencia)

    retorno = reverse("cuentas:perfil_publico", args=[perfil.pk])
    origen = conversacion_de_origen(request, perfil_id=perfil.pk)

    if origen:
        retorno += f"?desde_chat={origen}"

    retorno = volver_a(request, retorno, "cuentas:perfil_publico")

    if ReportePerfil.objects.filter(
        perfil=perfil, reportante=usuario, huella_perfil=version
    ).exists():
        messages.info(request, "Ya reportaste esta versión del perfil.")
        return redirect(retorno)

    form = ReportePerfilForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None,
        initial={"version": version}
    )

    if request.method == "POST" and form.is_valid():

        with transaction.atomic():
            perfil = get_object_or_404(perfiles.select_for_update(), pk=usuario_id)
            evidencia = evidencia_perfil(perfil)
            version = huella_perfil(evidencia)

            if form.cleaned_data["version"] != version:
                messages.info(request, "El perfil cambió. Revisa la información actual antes de reportarlo.")
                destino = reverse("cuentas:reportar_perfil", args=[perfil.pk])
                if origen:
                    destino += f"?desde_chat={origen}"
                return redirect(conservar_origen(request, destino))

            reporte, creado = ReportePerfil.objects.get_or_create(
                perfil=perfil,
                reportante=usuario,
                huella_perfil=version,
                defaults={
                    "motivo": form.cleaned_data["motivo"],
                    "detalle": form.cleaned_data["detalle"],
                    **evidencia
                }
            )
            if creado:
                guardar_originales("perfil", reporte.pk, [perfil.foto_perfil])
                guardar_adjuntas("perfil", reporte.pk, form.cleaned_data)

        if creado:
            messages.success(request, "Tu reporte de perfil fue enviado.")
        else:
            messages.info(request, "Ya reportaste esta versión del perfil.")

        return redirect(retorno)

    return render(
        request,
        "administracion/reportar_elemento.html",
        {"tipo": "perfil", "perfil": perfil, "form": form, "retorno": retorno}
    )
