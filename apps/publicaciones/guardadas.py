from apps.administracion.sanciones import cuenta_restringida
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.http import HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from .models import PublicacionGuardada
from .consultas import publicaciones_visibles


def comprobar_usuario_guardadas(usuario):

    if (
        not usuario.is_active
        or usuario.rol != "usuario"
        or cuenta_restringida(usuario.pk)
    ):

        raise PermissionDenied


@never_cache
@login_required
def publicaciones_guardadas(request):

    comprobar_usuario_guardadas(request.user)

    publicaciones = publicaciones_visibles().filter(
        guardados__usuario=request.user
    ).order_by(
        "-guardados__fecha_guardado",
        "-id"
    )

    paginador = Paginator(publicaciones, 12)

    pagina = paginador.get_page(
        request.GET.get("pagina")
    )

    contexto = {
        "publicaciones": pagina,
        "pagina": pagina
    }

    return render(
        request,
        "publicaciones/guardadas.html",
        contexto
    )


@never_cache
@login_required
@require_POST
def gestionar_guardada(request, publicacion_id):

    comprobar_usuario_guardadas(request.user)

    accion = request.POST.get("accion")

    if accion == "guardar":

        with transaction.atomic():

            publicacion = get_object_or_404(
                publicaciones_visibles().select_for_update(
                    of=("self",)
                ),
                pk=publicacion_id
            )

            PublicacionGuardada.objects.get_or_create(
                usuario=request.user,
                publicacion=publicacion
            )

    elif accion == "quitar":

        PublicacionGuardada.objects.filter(
            usuario=request.user,
            publicacion_id=publicacion_id
        ).delete()

    else:

        return HttpResponseBadRequest(
            "La acción solicitada no es válida."
        )

    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        guardada = PublicacionGuardada.objects.filter(
            usuario=request.user,
            publicacion_id=publicacion_id
        ).exists()
        return JsonResponse({"ok": True, "guardada": guardada})

    siguiente = request.POST.get("siguiente", "")

    if (
        siguiente.startswith("/")
        and not siguiente.startswith("//")
        and url_has_allowed_host_and_scheme(
            url=siguiente,
            allowed_hosts={request.get_host()},
            require_https=request.is_secure()
        )
    ):

        return redirect(siguiente)

    return redirect("principal:inicio")
