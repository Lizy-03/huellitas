from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods
from apps.publicaciones.consultas import publicaciones_visibles
from apps.mensajeria.consultas import conversacion_de_origen
from apps.administracion.consultas_reportes import contexto_reporte_perfil

from .models import Usuario
from .forms import PerfilForm


@never_cache
@login_required
def mi_perfil(request):
    return render(
        request,
        "cuentas/perfil.html",
    {
        "perfil": request.user,
        "es_propio": True,
        "publicaciones": publicaciones_visibles().filter(
            autor=request.user
        )
    }
)


@never_cache
def perfil_publico(request, usuario_id):

    usuario = get_object_or_404(
        Usuario,
        pk=usuario_id,
        is_active=True,
        correo_verificado=True
    )

    return render(
        request,
        "cuentas/perfil.html",
    {
        "perfil": usuario,
        "es_propio": False,
        **contexto_reporte_perfil(request.user, usuario),
        "conversacion_origen_id": conversacion_de_origen(
            request, perfil_id=usuario.pk
        ),
        "publicaciones": publicaciones_visibles().filter(
            autor=usuario
        )
    }
)


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def editar_perfil(request):

    usuario = Usuario.objects.get(pk=request.user.pk)

    foto_anterior = usuario.foto_perfil.name
    almacenamiento = usuario.foto_perfil.storage

    form = PerfilForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None,
        instance=usuario
    )

    if request.method == "POST" and form.is_valid():

        with transaction.atomic():

            cuenta_actual = Usuario.objects.select_for_update().get(pk=request.user.pk)
            foto_anterior = cuenta_actual.foto_perfil.name
            usuario = form.save(commit=False)

            if form.changed_data:
                usuario.save(update_fields=form.changed_data)

            foto_nueva = usuario.foto_perfil.name

            if foto_anterior and foto_anterior != foto_nueva:

                transaction.on_commit(
                    lambda: almacenamiento.delete(foto_anterior),
                    robust=True
                )

        messages.success(
            request,
            "Tu perfil se actualizó correctamente."
        )

        return redirect("cuentas:mi_perfil")

    return render(
        request,
        "cuentas/editar_perfil.html",
        {"form": form}
    )


def foto_publica_produccion(request, nombre):
    """Solo la fotografía de perfil vigente; no sirve el directorio completo."""
    from django.http import FileResponse, Http404
    # El nombre es un segmento, no una ruta controlada por el usuario.
    if request.method not in ("GET", "HEAD") or "/" in nombre or "\\" in nombre or nombre in ("..", "."):
        raise Http404
    cuenta = Usuario.objects.filter(foto_perfil="perfiles/"+nombre).first()
    if not cuenta:
        raise Http404
    propio = request.user.is_authenticated and request.user.pk == cuenta.pk
    publica = cuenta.is_active and cuenta.correo_verificado
    if not (propio or publica):
        raise Http404
    try:
        respuesta = FileResponse(cuenta.foto_perfil.open("rb"), content_type="image/jpeg")
    except OSError:
        raise Http404
    respuesta["X-Content-Type-Options"] = "nosniff"
    respuesta["Cache-Control"] = "private, no-store"
    return respuesta
