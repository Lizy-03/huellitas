from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.core.paginator import Paginator
from django.shortcuts import render, redirect
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .models import Publicacion, Fotografia, ReportePublicacion
from .forms import PublicacionForm, preparar_campos_fotos

from django.http import FileResponse
from django.urls import reverse
from apps.principal.errores import error_404
from apps.principal.navegacion import volver_a
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_safe

from .consultas import publicaciones_visibles
from .filtros_propios import (ESTADOS_FILTRO, leer_filtros, aplicar_filtros,
                             sufijo_filtros, url_con_filtros)
from .solicitudes import obtener_solicitud_activa
from .reportes import usuario_habilitado_para_reportar
from apps.administracion.evidencias import datos_publicacion
from apps.administracion.sanciones import cuenta_restringida
from apps.mensajeria.consultas import conversacion_de_origen


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def crear_publicacion(request):

    if request.user.rol != "usuario":
        raise PermissionDenied

    if not request.user.correo_verificado:

        return redirect(
            "cuentas:verificacion_pendiente"
        )

    form = PublicacionForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None
    )

    if request.method == "POST" and form.is_valid():

        with transaction.atomic():

            publicacion = form.save(commit=False)

            publicacion.autor = request.user

            publicacion.estado_moderacion = (
                Publicacion.Moderacion.PENDIENTE
            )

            estados = {
                "adopcion": Publicacion.EstadoCaso.DISPONIBLE,
                "perdida": Publicacion.EstadoCaso.BUSCANDO,
                "encontrada": Publicacion.EstadoCaso.BUSCANDO_DUENO,
            }

            publicacion.estado_caso = estados[
                publicacion.categoria
            ]

            publicacion.save()

            principal = form.cleaned_data["foto_principal"]

            fotos = [
                (
                    numero,
                    form.cleaned_data.get(f"foto{numero}")
                )
                for numero in ("1", "2", "3")
            ]

            fotos = [
                (numero, foto)
                for numero, foto in fotos
                if foto
            ]

            fotos.sort(
                key=lambda elemento: elemento[0] != principal
            )

            for orden, (_, foto) in enumerate(fotos, start=1):

                Fotografia.objects.create(
                    publicacion=publicacion,
                    imagen=foto,
                    orden=orden
                )

        messages.success(
            request,
            "Tu publicación fue enviada a revisión."
        )

        return redirect(
            "publicaciones:mis_publicaciones"
        )

    return render(
        request,
        "publicaciones/crear.html",
        {
            "form": form,
            "campos_fotos": preparar_campos_fotos(form),
            "editando": False,
            "retorno_creacion": volver_a(request, reverse("principal:inicio"),
                "principal:inicio", "cuentas:mi_perfil", "publicaciones:mis_publicaciones")
        }
    )


@never_cache
@login_required
def mis_publicaciones(request):

    filtros = leer_filtros(request.GET)
    publicaciones = Publicacion.objects.filter(
        autor=request.user
    ).exclude(
        estado_moderacion=Publicacion.Moderacion.ELIMINADA
    ).prefetch_related("fotografias")
    publicaciones = aplicar_filtros(publicaciones, filtros)
    pagina = Paginator(publicaciones, 9).get_page(filtros["pagina"])
    filtros["pagina"] = pagina.number

    return render(
        request,
        "publicaciones/mis_publicaciones.html",
        {
            "publicaciones": pagina,
            "pagina": pagina,
            "filtros": filtros,
            "hay_filtros": any(filtros[c] for c in ("q", "categoria", "estado")),
            "categorias": Publicacion.Categoria.choices,
            "estados": ESTADOS_FILTRO,
            "sufijo_gestion": sufijo_filtros(filtros),
            "url_anterior": url_con_filtros(
                "publicaciones:mis_publicaciones", filtros,
                pagina=pagina.previous_page_number()
            ) if pagina.has_previous() else "",
            "url_siguiente": url_con_filtros(
                "publicaciones:mis_publicaciones", filtros,
                pagina=pagina.next_page_number()
            ) if pagina.has_next() else "",
        }
    )


@never_cache
@require_safe
def ver_fotografia(request, fotografia_id):

    foto = Fotografia.objects.select_related("publicacion__autor").filter(pk=fotografia_id).first()
    if foto is None:
        return error_404(request)

    publicacion = foto.publicacion
    usuario = request.user

    es_publica = (
        publicacion.estado_moderacion == "aprobada"
        and publicacion.autor.is_active
        and publicacion.autor.correo_verificado
        and not cuenta_restringida(publicacion.autor_id)
    )

    es_autor = (
        usuario.is_authenticated
        and usuario.is_active
        and usuario.pk == publicacion.autor_id
        and publicacion.estado_moderacion != "eliminada"
    )

    es_admin = (
        usuario.is_authenticated
        and usuario.is_active
        and usuario.is_staff
        and usuario.correo_verificado
        and usuario.rol == "administrador"
    )

    if not (es_publica or es_autor or es_admin):
        return error_404(request)

    try:

        return FileResponse(
            foto.imagen.open("rb"),
            content_type="image/jpeg"
        )

    except FileNotFoundError:

        return error_404(request)

@never_cache
def detalle(request, publicacion_id):

    publicacion = get_object_or_404(
        publicaciones_visibles(),
        pk=publicacion_id
    )

    usuario = request.user

    solicitud_activa = None

    puede_solicitar = False

    if (
        usuario.is_authenticated
        and usuario.is_active
        and usuario.rol == "usuario"
        and usuario.correo_verificado
        and publicacion.categoria == Publicacion.Categoria.ADOPCION
        and publicacion.autor_id != usuario.id
    ):

        solicitud_activa = obtener_solicitud_activa(
            publicacion,
            usuario
        )

        puede_solicitar = (
            publicacion.estado_caso == Publicacion.EstadoCaso.DISPONIBLE
            and solicitud_activa is None
        )

    puede_reportar = (
        usuario_habilitado_para_reportar(usuario)
        and publicacion.autor_id != usuario.pk
    )

    reporte_enviado = False

    if puede_reportar:
        reporte_enviado = ReportePublicacion.objects.filter(
            publicacion=publicacion, reportante=usuario, version=datos_publicacion(publicacion)[1]
        ).exists()

    return render(
        request,
        "publicaciones/detalle.html",
        {
            "publicacion": publicacion,
            "solicitud_activa": solicitud_activa,
            "puede_solicitar": puede_solicitar,
            "puede_reportar": puede_reportar,
            "reporte_enviado": reporte_enviado,
            "conversacion_origen_id": conversacion_de_origen(
                request, publicacion_id=publicacion.pk
            )
        }
    )
