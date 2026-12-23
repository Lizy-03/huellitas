from .consultas import (
    contar_mensajes_no_leidos,
    publicaciones_con_contacto
)


def datos_mensajeria(request):

    usuario = request.user

    if (
        not usuario.is_authenticated
        or not usuario.is_active
        or not usuario.correo_verificado
        or usuario.rol != "usuario"
    ):

        return {
            "mensajes_no_leidos": 0,
            "ids_contacto_adopcion": set()
        }

    return {

        "mensajes_no_leidos":
            contar_mensajes_no_leidos(usuario),

        "ids_contacto_adopcion":
            publicaciones_con_contacto(usuario)

    }
