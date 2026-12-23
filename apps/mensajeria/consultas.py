from django.db.models import Q

from apps.publicaciones.models import SolicitudAdopcion

from .models import Mensaje, Conversacion


def contar_mensajes_no_leidos(usuario):

    return Mensaje.objects.filter(

        Q(conversacion__interesado=usuario) |
        Q(conversacion__publicacion__autor=usuario),

        fecha_lectura__isnull=True

    ).exclude(

        remitente=usuario

    ).count()


def publicaciones_con_contacto(usuario):

    return set(

        SolicitudAdopcion.objects.filter(

            solicitante=usuario,

            estado__in=[
                "pendiente",
                "aprobada"
            ],

            publicacion__categoria="adopcion",

            publicacion__estado_moderacion="aprobada",

            publicacion__estado_caso__in=[
                "disponible",
                "en_proceso"
            ],

            publicacion__autor__is_active=True,

            publicacion__autor__correo_verificado=True

        ).values_list(
            "publicacion_id",
            flat=True
        )

    )

def solicitud_actual_conversacion(publicacion, interesado):

    solicitudes = SolicitudAdopcion.objects.filter(
        publicacion=publicacion,
        solicitante=interesado
    ).order_by("-fecha_creacion", "-pk")

    activa = solicitudes.filter(
        estado__in=["pendiente", "aprobada"]
    ).first()

    return activa or solicitudes.first()


def conversacion_de_origen(request, *, publicacion_id=None, perfil_id=None):
    """Aceptar únicamente una conversación propia y relacionada con el destino."""

    usuario = request.user

    if not (
        usuario.is_authenticated
        and usuario.is_active
        and usuario.correo_verificado
        and usuario.rol == "usuario"
    ):
        return None

    origen = request.GET.get("desde_chat", "")

    if not origen.isascii() or not origen.isdecimal() or len(origen) > 19:
        return None

    identificador = int(origen)

    if not 0 < identificador <= 9223372036854775807:
        return None

    conversaciones = Conversacion.objects.filter(
        Q(interesado=usuario) | Q(publicacion__autor=usuario),
        pk=identificador
    )

    if publicacion_id is not None:
        conversaciones = conversaciones.filter(publicacion_id=publicacion_id)

    elif perfil_id is not None:
        conversaciones = conversaciones.filter(
            Q(interesado=usuario, publicacion__autor_id=perfil_id)
            | Q(publicacion__autor=usuario, interesado_id=perfil_id)
        )

    else:
        return None

    return conversaciones.values_list("pk", flat=True).first()
