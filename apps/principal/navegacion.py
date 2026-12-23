"""Navegación contextual: solo destinos internos de lectura conocidos."""
from urllib.parse import urlencode, urlsplit, unquote, parse_qsl, urlunsplit

from django.urls import resolve, Resolver404, reverse


DESTINOS = {
    "principal:inicio": "Volver al catálogo",
    "cuentas:mi_perfil": "Volver a Mi perfil",
    "cuentas:perfil_publico": "Volver al perfil",
    "cuentas:notificaciones": "Volver a notificaciones",
    "cuentas:mis_sanciones": "Volver a Estado de mi cuenta",
    "cuentas:configuracion": "Volver a configuración",
    "publicaciones:mis_publicaciones": "Volver a Mis publicaciones",
    "publicaciones:guardadas": "Volver a guardadas",
    "publicaciones:detalle": "Volver a la publicación",
    "publicaciones:gestionar": "Volver a gestionar",
    "publicaciones:solicitudes": "Volver a solicitudes",
    "publicaciones:detalle_solicitud": "Volver a la solicitud",
    "mensajeria:bandeja": "Volver a conversaciones",
    "mensajeria:detalle": "Volver a la conversación",
    "mensajeria:contactar_publicacion": "Volver a la conversación",
    "mensajeria:contactar_solicitud": "Volver a la conversación",
    "administracion:revisar_publicacion": "Volver a revisar la publicación",
    "administracion:moderacion": "Volver a moderación",
    "administracion:reportes": "Volver a reportes",
    "administracion:revisar_reporte": "Volver al reporte",
    "administracion:usuarios": "Volver a Usuarios y sanciones",
    "administracion:detalle_usuario": "Volver al historial",
    "administracion:detalle_infraccion": "Volver a la infracción",
}


def destino_valido(valor):
    if not isinstance(valor, str) or not valor.startswith("/") or len(valor) > 3000:
        return None
    if valor.startswith("//") or "\\" in valor or any(ord(c) < 32 for c in valor):
        return None
    try:
        partes = urlsplit(valor)
        ruta = unquote(partes.path)
        if (partes.scheme or partes.netloc or ruta.startswith("//")
                or "\\" in ruta or any(ord(c) < 32 for c in ruta)):
            return None
        coincidencia = resolve(ruta)
    except (ValueError, Resolver404):
        return None
    if coincidencia.view_name not in DESTINOS:
        return None
    return {"url": valor, "texto": DESTINOS[coincidencia.view_name],
            "nombre": coincidencia.view_name, "kwargs": coincidencia.kwargs}


def origen(request):
    datos = destino_valido(request.GET.get("volver", ""))
    if datos and urlsplit(datos["url"]).path != request.path:
        return datos
    return None


def agregar_parametro(url, clave, valor):
    if not valor:
        return url
    partes = urlsplit(url)
    pares = [(k, v) for k, v in parse_qsl(partes.query, keep_blank_values=True) if k != clave]
    pares.append((clave, valor))
    return urlunsplit(("", "", partes.path, urlencode(pares), partes.fragment))


def conservar_origen(request, url):
    datos = origen(request)
    return agregar_parametro(url, "volver", datos["url"]) if datos else url


def volver_a(request, predeterminado, *nombres):
    datos = origen(request)
    if datos and (not nombres or datos["nombre"] in nombres):
        return datos["url"]
    return predeterminado


def enlace_desde_actual(request, url):
    actual = destino_valido(request.get_full_path())
    if not actual or urlsplit(url).path == request.path:
        return url
    return agregar_parametro(url, "volver", actual["url"])
