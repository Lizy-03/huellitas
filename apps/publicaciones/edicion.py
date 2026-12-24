import logging

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .models import Publicacion, Fotografia

from .forms import (
    PublicacionForm,
    EditarPublicacionForm,
    preparar_campos_fotos
)

from .gestion import puede_editar_publicacion
from .filtros_propios import leer_filtros, url_con_filtros
from django.utils import timezone

logger = logging.getLogger(__name__)


def eliminar_archivos_sin_referencia(nombres):

    almacenamiento = Fotografia._meta.get_field(
        "imagen"
    ).storage

    for nombre in nombres:

        if not nombre:

            continue

        try:

            if not Fotografia.objects.filter(
                imagen=nombre
            ).exists():

                almacenamiento.delete(nombre)

        except Exception:

            logger.exception(
                "No se pudo eliminar el archivo %s",
                nombre
            )


def actualizar_fotografias(
    publicacion,
    fotografias,
    fotos_resultantes,
    archivos_nuevos
):

    conservadas = {
        existente.pk
        for _, existente, _ in fotos_resultantes
        if existente is not None
    }

    archivos_retirados = [
        foto.imagen.name
        for foto in fotografias
        if foto.pk not in conservadas
    ]

    publicacion.fotografias.all().delete()

    for orden, (_, existente, nueva) in enumerate(
        fotos_resultantes,
        start=1
    ):

        if existente is not None:

            Fotografia.objects.create(
                pk=existente.pk,
                publicacion=publicacion,
                imagen=existente.imagen.name,
                orden=orden
            )

        else:

            fotografia = Fotografia(
                publicacion=publicacion,
                orden=orden
            )

            fotografia.imagen.save(
                nueva.name,
                nueva,
                save=False
            )

            archivos_nuevos.append(
                fotografia.imagen.name
            )

            fotografia.save()

    transaction.on_commit(
        lambda: eliminar_archivos_sin_referencia(
            archivos_retirados
        ),
        robust=True
    )


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def editar_publicacion(request, publicacion_id):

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
    )

    if request.method == "POST":

        archivos_nuevos = []

        try:

            with transaction.atomic():

                publicacion = get_object_or_404(
                    publicaciones.select_for_update(),
                    pk=publicacion_id
                )

                if not puede_editar_publicacion(publicacion):

                    raise PermissionDenied

                version_actual = (
                    publicacion.fecha_actualizacion.isoformat()
                )

                if request.POST.get("version") != version_actual:

                    messages.warning(
                        request,
                        "La publicación cambió mientras la estabas "
                        "editando. Revisa nuevamente su información."
                    )

                    return redirect(url_con_filtros(
                        "publicaciones:editar", filtros,
                        publicacion_id=publicacion.id
                    ))

                fotografias = list(
                    publicacion.fotografias.all()
                )

                datos_anteriores = {
                    campo: getattr(publicacion, campo)
                    for campo in PublicacionForm.Meta.fields
                }

                form = EditarPublicacionForm(
                    request.POST,
                    request.FILES,
                    instance=publicacion,
                    fotografias=fotografias
                )

                if form.is_valid():

                    publicacion = form.save(commit=False)

                    cambios_datos = any(
                        getattr(publicacion, campo) != valor
                        for campo, valor in datos_anteriores.items()
                    )

                    fotos_resultantes = (
                        form.fotos_resultantes()
                    )

                    ids_anteriores = [
                        foto.pk
                        for foto in fotografias
                    ]

                    ids_resultantes = [
                        existente.pk
                        if existente is not None
                        else None
                        for _, existente, _ in fotos_resultantes
                    ]

                    cambios_fotos = (
                        ids_anteriores != ids_resultantes
                    )

                    if not cambios_datos and not cambios_fotos:

                        messages.info(
                            request,
                            "No se realizaron cambios en la publicación."
                        )

                        return redirect(url_con_filtros(
                            "publicaciones:gestionar", filtros,
                            publicacion_id=publicacion.id
                        ))

                    publicacion.estado_moderacion = (
                        Publicacion.Moderacion.PENDIENTE
                    )

                    # Conserva el motivo de la corrección durante la nueva revisión.
                    # La aprobación administrativa lo limpia; editar no equivale a aprobar.
                    publicacion.fecha_aprobacion = None

                    publicacion.save()

                    publicacion.solicitudes_adopcion.filter(
                        estado="pendiente"
                    ).update(
                        estado="cancelada",
                        motivo_respuesta=(
                            "La publicación fue modificada "
                            "y volverá a revisión."
                        ),
                        fecha_respuesta=timezone.now(),
                        fecha_actualizacion=timezone.now()
                    )

                    if cambios_fotos:

                        actualizar_fotografias(
                            publicacion,
                            fotografias,
                            fotos_resultantes,
                            archivos_nuevos
                        )

                    messages.success(
                        request,
                        "Los cambios se guardaron correctamente. "
                        "La publicación fue enviada a revisión."
                    )

                    return redirect(url_con_filtros(
                        "publicaciones:gestionar", filtros,
                        publicacion_id=publicacion.id
                    ))

        except Exception:

            eliminar_archivos_sin_referencia(
                archivos_nuevos
            )

            raise

    else:

        publicacion = get_object_or_404(
            publicaciones.prefetch_related("fotografias"),
            pk=publicacion_id
        )

        if not puede_editar_publicacion(publicacion):

            raise PermissionDenied

        form = EditarPublicacionForm(
            instance=publicacion,
            fotografias=list(
                publicacion.fotografias.all()
            )
        )

    contexto = {
        "form": form,
        "publicacion": publicacion,
        "retorno_gestion": url_con_filtros(
            "publicaciones:gestionar", filtros, publicacion_id=publicacion.id
        ),
        "campos_fotos": preparar_campos_fotos(form),
        "editando": True
    }

    return render(
        request,
        "publicaciones/crear.html",
        contexto
    )
