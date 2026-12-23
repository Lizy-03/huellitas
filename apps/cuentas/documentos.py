from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import render, redirect
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

VERSION_DOCUMENTOS = "2026-12-v1"
DOCUMENTOS = ("terminos", "privacidad")
CLAVE_LECTURA = "confirmacion_documentos"


def ambito_lectura(request):
    return f"cuenta:{request.user.pk}" if request.user.is_authenticated else "registro"


def documentos_confirmados(request):
    datos = request.session.get(CLAVE_LECTURA, {})
    if datos.get("version") != VERSION_DOCUMENTOS or datos.get("ambito") != ambito_lectura(request):
        return []
    return [doc for doc in DOCUMENTOS if doc in datos.get("leidos", [])]


@never_cache
@require_POST
def confirmar_lectura(request):
    documento = request.POST.get("documento")
    if documento not in DOCUMENTOS:
        return JsonResponse({"ok": False}, status=400)
    leidos = documentos_confirmados(request)
    if documento not in leidos:
        leidos.append(documento)
    request.session[CLAVE_LECTURA] = {
        "version": VERSION_DOCUMENTOS, "ambito": ambito_lectura(request), "leidos": leidos,
    }
    return JsonResponse({"ok": True})


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def aceptar(request):
    confirmados = documentos_confirmados(request)
    if request.method == "POST":
        if any(request.POST.get(doc) != "on" or doc not in confirmados for doc in DOCUMENTOS):
            messages.error(request, "Abre los dos documentos y confirma su lectura antes de continuar.")
        else:
            usuario = request.user
            usuario.version_terminos = VERSION_DOCUMENTOS
            usuario.version_privacidad = VERSION_DOCUMENTOS
            usuario.fecha_aceptacion_terminos = timezone.now()
            usuario.fecha_lectura_privacidad = usuario.fecha_aceptacion_terminos
            usuario.save(update_fields=[
                "version_terminos",
                "version_privacidad",
                "fecha_aceptacion_terminos",
                "fecha_lectura_privacidad"
            ])
            request.session.pop(CLAVE_LECTURA, None)
            messages.success(request, "Se registró tu aceptación de los documentos.")
            return redirect("cuentas:configuracion")
    return render(
        request,
        "cuentas/documentos.html",
        {"version": VERSION_DOCUMENTOS, "documentos_confirmados": confirmados}
    )
