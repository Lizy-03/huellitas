from django.shortcuts import render
from django.db.models import Q
from django.core.paginator import Paginator

from apps.publicaciones.models import Publicacion
from apps.publicaciones.consultas import publicaciones_visibles
from apps.publicaciones.filtros_propios import ESTADOS_RESUELTOS


def inicio(request):

    publicaciones = publicaciones_visibles()

    busqueda = request.GET.get("q", "").strip()[:100]
    categoria = request.GET.get("categoria", "")
    especie = request.GET.get("especie", "")
    orden = request.GET.get("orden", "recientes")
    estado = request.GET.get("estado", "")
    if estado == "resueltos":
        publicaciones = publicaciones.filter(estado_caso__in=ESTADOS_RESUELTOS)
    elif estado == "en_curso":
        publicaciones = publicaciones.exclude(estado_caso__in=ESTADOS_RESUELTOS)
    else:
        estado = ""

    if busqueda:

        publicaciones = publicaciones.filter(
            Q(nombre_mascota__icontains=busqueda)
            | Q(ubicacion__icontains=busqueda)
            | Q(descripcion__icontains=busqueda)
        )

    if categoria in Publicacion.Categoria.values:

        publicaciones = publicaciones.filter(
            categoria=categoria
        )

    else:
        categoria = ""

    if especie in Publicacion.Especie.values:

        publicaciones = publicaciones.filter(
            especie=especie
        )

    else:
        especie = ""

    if orden == "antiguas":

        publicaciones = publicaciones.order_by(
            "fecha_aprobacion", "id"
        )

    else:

        orden = "recientes"

        publicaciones = publicaciones.order_by(
            "-fecha_aprobacion", "-id"
        )

    paginador = Paginator(publicaciones, 12)

    pagina = paginador.get_page(
        request.GET.get("pagina")
    )

    return render(
        request,
        "principal/inicio.html",
        {
            "publicaciones": pagina,
            "pagina": pagina,
            "busqueda": busqueda,
            "categoria": categoria,
            "especie": especie,
            "orden": orden,
            "estado": estado,
            "categorias": Publicacion.Categoria.choices,
            "especies": Publicacion.Especie.choices
        }
    )


def nosotros(request):

    return render(
        request,
        "principal/nosotros.html"
    )

def terminos(request):
    return render(request, "principal/terminos.html")

def privacidad(request):
    return render(request, "principal/privacidad.html")
