from django.shortcuts import render

def error_400(request, exception=None):
    return render(
        request,
        "principal/error.html",
        {
            "codigo": 400,
            "titulo_error": "Solicitud no válida",
            "mensaje_error": "Revisa la información e inténtalo de nuevo."
        },
        status=400
    )

def error_403(request, exception=None):
    return render(
        request,
        "principal/error.html",
        {
            "codigo": 403,
            "titulo_error": "No tienes acceso",
            "mensaje_error": "Esta acción no está disponible para tu cuenta."
        },
        status=403
    )

def error_404(request, exception=None):
    return render(
        request,
        "principal/error.html",
        {
            "codigo": 404,
            "titulo_error": "Página no encontrada",
            "mensaje_error": "La página no existe o ya no está disponible."
        },
        status=404
    )

def error_500(request):
    return render(
        request,
        "principal/error.html",
        {"codigo": 500, "titulo_error": "Algo salió mal", "mensaje_error": "Inténtalo nuevamente más tarde."},
        status=500
    )

def error_csrf(request, reason=""):
    return render(
        request,
        "principal/error.html",
        {
            "codigo": 403,
            "titulo_error": "No pudimos validar la solicitud",
            "mensaje_error": "Vuelve a abrir la página antes de enviar el formulario."
        },
        status=403
    )
