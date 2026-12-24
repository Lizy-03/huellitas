"""Filtros de publicaciones propias y navegación de regreso al listado."""
from urllib.parse import urlencode

from django.db.models import Q
from django.urls import reverse

from .models import Publicacion
from apps.principal.navegacion import destino_valido


ESTADOS_FILTRO = (
    ("pendiente", "Pendientes de revisión"),
    ("aprobada", "Publicadas (en curso)"),
    ("rechazada", "Requieren corrección"),
    ("retirada", "Retiradas"),
    ("resuelta", "Resueltas"),
)

ESTADOS_RESUELTOS = (
    Publicacion.EstadoCaso.ADOPTADA,
    Publicacion.EstadoCaso.LOCALIZADA,
    Publicacion.EstadoCaso.REUNIDA,
)


def leer_filtros(parametros):
    categoria = parametros.get("categoria", "")
    estado = parametros.get("estado", "")
    pagina = parametros.get("pagina", "")
    retorno = destino_valido(parametros.get("volver", ""))
    return {
        "volver": retorno["url"] if retorno and retorno["nombre"] in (
            "cuentas:mi_perfil",
            "cuentas:notificaciones",
            "cuentas:perfil_publico"
        ) else "",
        "q": parametros.get("q", "").strip()[:100],
        "categoria": categoria if categoria in Publicacion.Categoria.values else "",
        "estado": estado if estado in dict(ESTADOS_FILTRO) else "",
        "pagina": int(pagina) if pagina.isascii() and pagina.isdecimal()
        and len(pagina) <= 7 and int(pagina) > 0 else 1,
    }


def aplicar_filtros(publicaciones, filtros):
    if filtros["q"]:
        publicaciones = publicaciones.filter(
            Q(nombre_mascota__icontains=filtros["q"])
            | Q(ubicacion__icontains=filtros["q"])
        )
    if filtros["categoria"]:
        publicaciones = publicaciones.filter(categoria=filtros["categoria"])
    estado = filtros["estado"]
    if estado == "resuelta":
        publicaciones = publicaciones.filter(
            estado_moderacion=Publicacion.Moderacion.APROBADA,
            estado_caso__in=ESTADOS_RESUELTOS,
        )
    elif estado == "aprobada":
        publicaciones = publicaciones.filter(
            estado_moderacion=Publicacion.Moderacion.APROBADA
        ).exclude(estado_caso__in=ESTADOS_RESUELTOS)
    elif estado:
        publicaciones = publicaciones.filter(estado_moderacion=estado)
    return publicaciones.order_by("-fecha_creacion", "-pk")


def sufijo_filtros(filtros, pagina=None):
    datos = {clave: filtros[clave] for clave in ("q", "categoria", "estado", "volver")
             if filtros.get(clave)}
    numero = filtros["pagina"] if pagina is None else pagina
    if numero > 1:
        datos["pagina"] = numero
    return "?" + urlencode(datos) if datos else ""


def url_con_filtros(nombre, filtros, *, pagina=None, **kwargs):
    return reverse(nombre, kwargs=kwargs or None) + sufijo_filtros(filtros, pagina)
