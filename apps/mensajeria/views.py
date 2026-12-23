from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q, Count, OuterRef, Subquery, Exists
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods

from apps.publicaciones.models import Publicacion, SolicitudAdopcion
from apps.publicaciones.consultas import publicaciones_visibles

from .models import Conversacion, Mensaje, ImagenMensaje
from apps.administracion.imagenes import respuesta_imagen
from apps.administracion.sanciones import cuenta_restringida
from apps.administracion.models import ReporteMensaje
from .forms import MensajeForm

from django.http import JsonResponse
from apps.principal.errores import error_404
from django.urls import reverse
from .consultas import contar_mensajes_no_leidos, solicitud_actual_conversacion

def usuario_habilitado(usuario):

    return (
        usuario.is_authenticated
        and usuario.is_active
        and usuario.correo_verificado
        and usuario.rol == "usuario"
        and not cuenta_restringida(usuario.pk)
    )


def comprobar_usuario(usuario):

    if not usuario_habilitado(usuario):
        raise PermissionDenied


def conversaciones_usuario(usuario):

    return Conversacion.objects.filter(
        Q(interesado=usuario)
        | Q(publicacion__autor=usuario)
    ).select_related(
        "interesado",
        "publicacion__autor"
    )


def puede_escribir(publicacion, interesado):

    if not usuario_habilitado(interesado):
        return False

    if not usuario_habilitado(publicacion.autor):
        return False

    if interesado.pk == publicacion.autor_id:
        return False

    if publicacion.estado_moderacion != "aprobada":
        return False

    if publicacion.categoria == "adopcion":

        if publicacion.estado_caso not in (
            "disponible",
            "en_proceso"
        ):
            return False

        return SolicitudAdopcion.objects.filter(
            publicacion=publicacion,
            solicitante=interesado,
            estado__in=[
                "pendiente",
                "aprobada"
            ]
        ).exists()

    if publicacion.categoria == "perdida":
        return publicacion.estado_caso == "buscando"

    if publicacion.categoria == "encontrada":
        return publicacion.estado_caso == "buscando_dueno"

    return False


def contexto_chat(publicacion, interesado, usuario, solicitud):

    es_autor = publicacion.autor_id == usuario.pk

    categoria = {
        "adopcion": "Adopción",
        "perdida": "Mascota perdida",
        "encontrada": "Mascota encontrada"
    }.get(publicacion.categoria, publicacion.get_categoria_display())

    autor = (
        "Publicado por ti"
        if es_autor
        else f"Publicado por {publicacion.autor.first_name or publicacion.autor.get_full_name()}"
    )

    if publicacion.categoria == "adopcion" and solicitud:

        solicitante = interesado.first_name or interesado.get_full_name()
        etiqueta = f"Solicitud de {solicitante}" if es_autor else "Tu solicitud"

        estado = f"{etiqueta}: {solicitud.get_estado_display().lower()}"
        tono = solicitud.estado

    else:

        estado = publicacion.get_estado_caso_display()
        tono = publicacion.estado_caso

    return {"categoria": categoria, "autor": autor, "estado": estado, "tono": tono}


def motivo_chat_inhabilitado(publicacion, interesado, conversacion=None, solicitud=None):

    motivos_resolucion = {
        "adoptada": "La mascota ya fue adoptada.",
        "localizada": "La mascota perdida ya fue localizada.",
        "reunida": "La mascota ya se reunió con su familia."
    }

    if publicacion.estado_caso in motivos_resolucion:
        return motivos_resolucion[publicacion.estado_caso]

    if not usuario_habilitado(interesado) or not usuario_habilitado(publicacion.autor):
        return "Una de las cuentas participantes ya no está habilitada para enviar mensajes."

    if publicacion.estado_moderacion == "pendiente":
        return "La publicación está pendiente de revisión."

    if publicacion.estado_moderacion != "aprobada":
        return "La publicación ya no está disponible."

    if conversacion and conversacion.cerrada:
        return "Esta conversación no admite nuevos mensajes."

    if publicacion.categoria == "adopcion":

        if solicitud is None:
            solicitud = solicitud_actual_conversacion(publicacion, interesado)

        if not solicitud:
            return "No hay una solicitud de adopción válida para continuar la conversación."

        motivos = {
            "rechazada": "La solicitud de adopción fue rechazada.",
            "cancelada": "La solicitud de adopción fue cancelada.",
            "completada": "La adopción ya fue completada."
        }

        if solicitud.estado in motivos:
            return motivos[solicitud.estado]

    return "Por el momento no se pueden enviar nuevos mensajes para esta publicación."


def renderizar_bandeja(
    request,
    conversacion=None,
    publicacion=None,
    otro_usuario=None,
    formulario=None,
    mensajes_chat=None,
    pagina_mensajes=None,
    puede_enviar=False
):

    usuario = request.user

    ultimo_mensaje = Mensaje.objects.filter(
        conversacion_id=OuterRef("pk")
    ).order_by("-id")

    conversaciones = conversaciones_usuario(usuario).annotate(

        cantidad_no_leidos=Count(
            "mensajes",
            filter=(
                Q(mensajes__fecha_lectura__isnull=True)
                & ~Q(mensajes__remitente=usuario)
            )
        ),

        ultimo_texto=Subquery(
            ultimo_mensaje.values("texto")[:1]
        ),
        ultimo_id=Subquery(ultimo_mensaje.values("id")[:1])

    ).order_by("-fecha_actualizacion", "-id")

    pagina_bandeja = Paginator(
        conversaciones,
        20
    ).get_page(request.GET.get("bandeja_pagina"))

    for elemento in pagina_bandeja:

        if elemento.publicacion.autor_id == usuario.pk:
            elemento.otro_usuario = elemento.interesado

        else:
            elemento.otro_usuario = elemento.publicacion.autor

        elemento.autor_contexto = (
            "Publicado por ti"
            if elemento.publicacion.autor_id == usuario.pk
            else f"Publicado por {elemento.publicacion.autor.first_name or elemento.publicacion.autor.get_full_name()}"
        )

    contexto_publicacion = None
    motivo_inhabilitado = ""
    publicacion_visible = False

    if publicacion:

        publicacion_visible = publicaciones_visibles().filter(
            pk=publicacion.pk
        ).exists()

        interesado = conversacion.interesado if conversacion else (
            otro_usuario if publicacion.autor_id == usuario.pk else usuario
        )

        solicitud = None

        if publicacion.categoria == "adopcion":
            solicitud = solicitud_actual_conversacion(publicacion, interesado)

        contexto_publicacion = contexto_chat(publicacion, interesado, usuario, solicitud)

        if not puede_enviar:
            motivo_inhabilitado = motivo_chat_inhabilitado(
                publicacion, interesado, conversacion, solicitud
            )

    ids_mensajes_reportados = set()
    if mensajes_chat:
        ids_mensajes_reportados = set(
            ReporteMensaje.objects.filter(
                reportante=usuario,
                mensaje_id__in=[mensaje.pk for mensaje in mensajes_chat]
            ).values_list("mensaje_id", flat=True)
        )

    return render(
        request,
        "mensajeria/bandeja.html",
        {
            "pagina_bandeja": pagina_bandeja,
            "conversacion": conversacion,
            "publicacion": publicacion,
            "otro_usuario": otro_usuario,
            "publicacion_visible": publicacion_visible,
            "formulario": formulario,
            "mensajes_chat": mensajes_chat,
            "ids_mensajes_reportados": ids_mensajes_reportados,
            "pagina_mensajes": pagina_mensajes,
            "puede_enviar": puede_enviar,
            "contexto_publicacion": contexto_publicacion,
            "motivo_inhabilitado": motivo_inhabilitado
        }
    )


@never_cache
@login_required
@require_GET
def bandeja(request):

    comprobar_usuario(request.user)

    return renderizar_bandeja(request)

def es_ajax(request):

    return (
        request.headers.get("X-Requested-With")
        == "XMLHttpRequest"
    )


def respuesta_envio(request, conversacion):

    destino = reverse(
        "mensajeria:detalle",
        kwargs={"conversacion_id": conversacion.pk}
    )

    if es_ajax(request):

        return JsonResponse({
            "enviado": True,
            "url": destino
        })

    return redirect(destino)


def respuesta_formulario_invalido(formulario):

    errores = [str(e) for lista in formulario.errors.values() for e in lista] or ["No se pudo enviar el mensaje."]

    return JsonResponse(
        {"error": str(errores[0])},
        status=400
    )

def iniciar_conversacion(
    request,
    publicacion,
    interesado,
    solicitud_id=None
):

    existente = Conversacion.objects.filter(
        publicacion=publicacion,
        interesado=interesado
    ).first()

    if existente:

        if request.method == "POST":

            return detalle(
                request,
                conversacion_id=existente.pk
            )

        return redirect(
            "mensajeria:detalle",
            conversacion_id=existente.pk
        )

    if not puede_escribir(publicacion, interesado):

        raise PermissionDenied

    formulario = MensajeForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None
    )

    if request.method == "POST":

        if not formulario.is_valid():

            if es_ajax(request):

                return respuesta_formulario_invalido(
                    formulario
                )

        else:

            with transaction.atomic():

                publicacion = get_object_or_404(
                    Publicacion.objects.select_for_update(),
                    pk=publicacion.pk
                )

                interesado = get_object_or_404(
                    get_user_model(),
                    pk=interesado.pk
                )

                if request.user.pk not in (
                    publicacion.autor_id,
                    interesado.pk
                ):

                    raise PermissionDenied

                if not puede_escribir(
                    publicacion,
                    interesado
                ):

                    raise PermissionDenied

                if solicitud_id is not None:

                    get_object_or_404(
                        SolicitudAdopcion,
                        pk=solicitud_id,
                        publicacion=publicacion,
                        solicitante=interesado,
                        estado__in=["pendiente", "aprobada"]
                    )

                conversacion, creada = (
                    Conversacion.objects.get_or_create(
                        publicacion=publicacion,
                        interesado=interesado
                    )
                )

                if conversacion.cerrada:

                    raise PermissionDenied

                mensaje = Mensaje.objects.create(
                    conversacion=conversacion,
                    remitente=request.user,
                    texto=formulario.cleaned_data["texto"]
                )
                if formulario.cleaned_data.get("imagen"):
                    ImagenMensaje.objects.create(mensaje=mensaje, contenido=formulario.cleaned_data["imagen"])

                conversacion.save(
                    update_fields=["fecha_actualizacion"]
                )

            return respuesta_envio(
                request,
                conversacion
            )

    if request.user.pk == publicacion.autor_id:

        otro_usuario = interesado

    else:

        otro_usuario = publicacion.autor

    return renderizar_bandeja(
        request,
        publicacion=publicacion,
        otro_usuario=otro_usuario,
        formulario=formulario,
        puede_enviar=True
    )
    
@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def contactar_publicacion(request, publicacion_id):

    comprobar_usuario(request.user)

    publicacion = get_object_or_404(
        publicaciones_visibles(),
        pk=publicacion_id
    )

    if publicacion.autor_id == request.user.pk:
        raise PermissionDenied

    return iniciar_conversacion(
        request,
        publicacion,
        request.user
    )


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def contactar_solicitud(request, solicitud_id):

    comprobar_usuario(request.user)

    solicitud = get_object_or_404(
        SolicitudAdopcion.objects.filter(
            Q(solicitante=request.user)
            | Q(publicacion__autor=request.user)
        ).select_related(
            "publicacion__autor",
            "solicitante"
        ),
        pk=solicitud_id,
        estado__in=["pendiente", "aprobada"]
    )

    return iniciar_conversacion(
        request,
        solicitud.publicacion,
        solicitud.solicitante,
        solicitud_id=solicitud.pk
    )

@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def detalle(request, conversacion_id):

    comprobar_usuario(request.user)

    conversacion = get_object_or_404(
        conversaciones_usuario(request.user),
        pk=conversacion_id
    )

    formulario = MensajeForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None
    )

    if request.method == "POST":

        if not formulario.is_valid():

            if es_ajax(request):

                return respuesta_formulario_invalido(
                    formulario
                )

        else:

            with transaction.atomic():

                publicacion = get_object_or_404(
                    Publicacion.objects.select_for_update(),
                    pk=conversacion.publicacion_id
                )

                conversacion = get_object_or_404(
                    Conversacion.objects.select_for_update(),
                    pk=conversacion_id
                )

                if request.user.pk not in (
                    publicacion.autor_id,
                    conversacion.interesado_id
                ):

                    raise PermissionDenied

                if conversacion.cerrada or not puede_escribir(
                    publicacion,
                    conversacion.interesado
                ):

                    texto_error = motivo_chat_inhabilitado(
                        publicacion, conversacion.interesado, conversacion
                    )

                    if es_ajax(request):

                        return JsonResponse(
                            {"error": texto_error},
                            status=409
                        )

                    messages.error(
                        request,
                        texto_error
                    )

                    return redirect(
                        "mensajeria:detalle",
                        conversacion_id=conversacion.pk
                    )

                mensaje = Mensaje.objects.create(
                    conversacion=conversacion,
                    remitente=request.user,
                    texto=formulario.cleaned_data["texto"]
                )
                if formulario.cleaned_data.get("imagen"):
                    ImagenMensaje.objects.create(mensaje=mensaje, contenido=formulario.cleaned_data["imagen"])

                conversacion.save(
                    update_fields=["fecha_actualizacion"]
                )

            return respuesta_envio(
                request,
                conversacion
            )

    historial = conversacion.mensajes.select_related(
        "remitente"
    ).annotate(tiene_imagen=Exists(ImagenMensaje.objects.filter(mensaje_id=OuterRef("pk")))).order_by("-id")

    pagina_mensajes = Paginator(
        historial,
        50
    ).get_page(request.GET.get("historial"))

    mensajes_chat = list(
        reversed(list(pagina_mensajes))
    )

    if request.method == "GET":

        conversacion.mensajes.filter(
            pk__in=[
                mensaje.pk for mensaje in mensajes_chat
            ],
            fecha_lectura__isnull=True
        ).exclude(
            remitente=request.user
        ).update(
            fecha_lectura=timezone.now()
        )

    publicacion = conversacion.publicacion

    if publicacion.autor_id == request.user.pk:

        otro_usuario = conversacion.interesado

    else:

        otro_usuario = publicacion.autor

    puede_enviar = (
        not conversacion.cerrada
        and puede_escribir(
            publicacion,
            conversacion.interesado
        )
    )

    return renderizar_bandeja(
        request,
        conversacion=conversacion,
        publicacion=publicacion,
        otro_usuario=otro_usuario,
        formulario=formulario,
        mensajes_chat=mensajes_chat,
        pagina_mensajes=pagina_mensajes,
        puede_enviar=puede_enviar
    )
    
@never_cache
@login_required
@require_GET
def no_leidos(request):

    comprobar_usuario(request.user)

    cantidad = contar_mensajes_no_leidos(
        request.user
    )

    return JsonResponse({
        "cantidad": cantidad
    })
@never_cache
@login_required
@require_GET
def imagen_mensaje(request, mensaje_id):
    comprobar_usuario(request.user)
    imagen = ImagenMensaje.objects.filter(
        Q(mensaje__conversacion__interesado=request.user) |
        Q(mensaje__conversacion__publicacion__autor=request.user),
        mensaje_id=mensaje_id,
    ).first()
    if imagen is None:
        return error_404(request)
    return respuesta_imagen(imagen.contenido)
