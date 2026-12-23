from urllib.parse import urlsplit
from django.conf import settings
from django.http import JsonResponse, HttpResponseForbidden, Http404
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.cache import add_never_cache_headers

from .sanciones import cuenta_restringida


class RestriccionCuentaMiddleware:
    """Debe instalarse después de AuthenticationMiddleware."""
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        usuario = getattr(request, "user", None)
        request.cuenta_restringida = bool(
            usuario and usuario.is_authenticated and cuenta_restringida(usuario.pk)
        )
        respuesta = self.get_response(request)
        if request.cuenta_restringida:
            add_never_cache_headers(respuesta)
        return respuesta

    def process_view(self, request, view_func, view_args, view_kwargs):
        # DEBUG puede tener una ruta estática de MEDIA_URL. Las fotos de
        # publicaciones solo se sirven mediante publicaciones:foto.
        media = urlsplit(settings.MEDIA_URL).path.rstrip("/") + "/"
        if view_func.__module__ == "django.views.static" and request.path_info.startswith(media):
            ruta = str(view_kwargs.get("path", "")).replace(chr(92), "/")
            if not ruta.startswith("perfiles/") or ".." in ruta.split("/"):
                raise Http404
        if not request.cuenta_restringida:
            return None
        nombre = request.resolver_match.view_name if request.resolver_match else ""
        # Solo lectura de sanciones, reconocimiento de notificaciones y cierre de sesión.
        permitidos = {"cuentas:mis_sanciones", "cuentas:marcar_sanciones_leidas", "cuentas:logout",
                     "principal:terminos", "principal:privacidad"}
        if nombre in permitidos:
            return None
        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return JsonResponse(
                {"error": "Tu cuenta está restringida.", "url": reverse("cuentas:mis_sanciones")},
                status=403
            )
        if request.method not in ("GET", "HEAD"):
            return HttpResponseForbidden("Tu cuenta está restringida. Consulta el estado de tu cuenta.")
        return redirect("cuentas:mis_sanciones")
