from apps.administracion.sanciones import cuenta_restringida
from urllib.parse import urlencode
from django.urls import reverse
from apps.principal.navegacion import volver_a, conservar_origen, agregar_parametro, origen
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q, Case, When, Value, IntegerField, Exists, OuterRef, Subquery, Prefetch
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_GET
from django.http import JsonResponse

from .models import Publicacion, SolicitudAdopcion
from apps.cuentas.avisos import avisar
from .forms import SolicitudAdopcionForm
from .consultas import publicaciones_visibles, contar_solicitudes_pendientes


def comprobar_usuario_solicitudes(usuario):

    if (
        not usuario.is_active
        or usuario.rol != "usuario"
        or not usuario.correo_verificado
        or cuenta_restringida(usuario.pk)
    ):

        raise PermissionDenied


def obtener_solicitud_activa(publicacion, usuario):

    return SolicitudAdopcion.objects.filter(
        publicacion=publicacion,
        solicitante=usuario,
        estado__in=[
            SolicitudAdopcion.Estado.PENDIENTE,
            SolicitudAdopcion.Estado.APROBADA
        ]
    ).first()


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def solicitar_adopcion(request, publicacion_id):

    usuario = request.user

    comprobar_usuario_solicitudes(usuario)

    publicaciones = publicaciones_visibles().filter(
        categoria=Publicacion.Categoria.ADOPCION
    )

    if request.method == "POST":

        with transaction.atomic():

            publicacion = get_object_or_404(
                publicaciones.select_for_update(
                    of=("self",)
                ),
                pk=publicacion_id
            )

            if publicacion.autor_id == usuario.id:

                raise PermissionDenied

            existente = obtener_solicitud_activa(
                publicacion,
                usuario
            )

            if existente:

                return redirect(
                    "publicaciones:detalle_solicitud",
                    solicitud_id=existente.id
                )

            if publicacion.estado_caso != Publicacion.EstadoCaso.DISPONIBLE:

                messages.info(
                    request,
                    "Esta mascota ya no está disponible "
                    "para recibir solicitudes."
                )

                return redirect(
                    "publicaciones:detalle",
                    publicacion_id=publicacion.id
                )

            form = SolicitudAdopcionForm(request.POST)

            if form.is_valid():

                solicitud = form.save(commit=False)

                solicitud.publicacion = publicacion

                solicitud.solicitante = usuario

                solicitud.save()
                avisar(
                    publicacion.autor_id,
                    "solicitud",
                    solicitud.pk,
                    "Nueva solicitud de adopción",
                    f"Recibiste una solicitud para {publicacion}."
                )

                messages.success(
                    request,
                    "Tu solicitud de adopción fue enviada correctamente."
                )

                return redirect(
                    "publicaciones:detalle_solicitud",
                    solicitud_id=solicitud.id
                )

    else:

        publicacion = get_object_or_404(
            publicaciones,
            pk=publicacion_id
        )

        if publicacion.autor_id == usuario.id:

            raise PermissionDenied

        existente = obtener_solicitud_activa(
            publicacion,
            usuario
        )

        if existente:

            return redirect(
                "publicaciones:detalle_solicitud",
                solicitud_id=existente.id
            )

        if publicacion.estado_caso != Publicacion.EstadoCaso.DISPONIBLE:

            return redirect(
                "publicaciones:detalle",
                publicacion_id=publicacion.id
            )

        form = SolicitudAdopcionForm()

    return render(
        request,
        "publicaciones/solicitar_adopcion.html",
        {
            "publicacion": publicacion,
            "form": form,
            "retorno_publicacion": volver_a(
                request,
                reverse("publicaciones:detalle", args=[publicacion.pk]),
                "publicaciones:detalle"
            )
        }
    )


@never_cache
@login_required
def listado_solicitudes(request):

    comprobar_usuario_solicitudes(request.user)

    bandeja = request.GET.get(
        "bandeja",
        "recibidas"
    )

    if bandeja not in ("recibidas", "enviadas"):

        bandeja = "recibidas"

    estado = request.GET.get("estado", "")

    solicitudes = SolicitudAdopcion.objects.select_related(
        "publicacion",
        "publicacion__autor",
        "solicitante"
    ).prefetch_related(
        "publicacion__fotografias"
    )

    if bandeja == "recibidas":

        solicitudes = solicitudes.filter(
            publicacion__autor=request.user
        )

    else:

        solicitudes = solicitudes.filter(
            solicitante=request.user
        )

    if estado in SolicitudAdopcion.Estado.values:

        solicitudes = solicitudes.filter(estado=estado)

    else:

        estado = ""

    # Paginar publicaciones, no solicitudes individuales.
    solicitudes_ordenadas = solicitudes.annotate(
        prioridad=Case(
            When(estado="pendiente", then=Value(0)),
            When(estado="aprobada", then=Value(1)),
            default=Value(2),
            output_field=IntegerField()
        )
    ).order_by("prioridad", "-fecha_creacion", "-pk")

    por_publicacion = solicitudes.filter(publicacion_id=OuterRef("pk"))

    grupos = Publicacion.objects.filter(
        Exists(por_publicacion)
    ).select_related("autor").prefetch_related(
        "fotografias",
        Prefetch(
            "solicitudes_adopcion",
            queryset=solicitudes_ordenadas,
            to_attr="solicitudes_grupo"
        )
    ).annotate(
        tiene_pendientes=Exists(por_publicacion.filter(estado="pendiente")),
        ultima_solicitud=Subquery(
            por_publicacion.order_by("-fecha_creacion", "-pk")
            .values("fecha_creacion")[:1]
        )
    ).order_by("-tiene_pendientes", "-ultima_solicitud", "-pk")

    paginador = Paginator(grupos, 12)
    pagina = paginador.get_page(request.GET.get("pagina"))
    for mascota in pagina:
        mascota.solicitudes_activas = [
            solicitud for solicitud in mascota.solicitudes_grupo
            if solicitud.estado in ("pendiente", "aprobada")
        ]
        mascota.solicitudes_historicas = [
            solicitud for solicitud in mascota.solicitudes_grupo
            if solicitud.estado not in ("pendiente", "aprobada")
        ]

    contexto = {
        "grupos": pagina,
        "pagina": pagina,
        "bandeja": bandeja,
        "estado": estado,
        "estados": SolicitudAdopcion.Estado.choices
    }

    return render(
        request,
        "publicaciones/solicitudes.html",
        contexto
    )


@never_cache
@login_required
def detalle_solicitud(request, solicitud_id):

    comprobar_usuario_solicitudes(request.user)

    solicitudes = SolicitudAdopcion.objects.select_related(
        "publicacion",
        "publicacion__autor",
        "solicitante"
    ).filter(
        Q(solicitante=request.user)
        | Q(publicacion__autor=request.user)
    )

    solicitud = get_object_or_404(
        solicitudes,
        pk=solicitud_id
    )

    es_propietario = (
        solicitud.publicacion.autor_id == request.user.id
    )

    publicacion_visible = publicaciones_visibles().filter(
        pk=solicitud.publicacion_id
    ).exists()

    bandeja = "recibidas" if es_propietario else "enviadas"
    estado = request.GET.get("estado", "")
    if estado not in SolicitudAdopcion.Estado.values:
        estado = ""
    datos_filtro = {"bandeja": bandeja, "estado": estado, "pagina": request.GET.get("pagina", "1")[:12]}
    retorno = origen(request)
    if retorno:
        datos_filtro["volver"] = retorno["url"]
    filtros = urlencode(datos_filtro)
    return render(
        request,
        "publicaciones/detalle_solicitud.html",
        {
            "solicitud": solicitud,
            "es_propietario": es_propietario,
            "retorno_solicitudes": reverse("publicaciones:solicitudes")+"?"+filtros,
            "filtros_solicitud": filtros,
            "publicacion_visible": publicacion_visible
        }
    )

@never_cache
@login_required
@require_GET
def pendientes_recibidas(request):

    comprobar_usuario_solicitudes(request.user)

    return JsonResponse({
        "cantidad": contar_solicitudes_pendientes(request.user)
    })
