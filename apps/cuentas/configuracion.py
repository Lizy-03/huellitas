from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import render, redirect
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import (
    require_http_methods,
    require_POST,
)

from .models import Usuario, TokenCuenta


def preparar_formulario_password(usuario, datos=None):

    form = PasswordChangeForm(usuario, datos)

    form.fields["old_password"].label = "Contraseña actual"
    form.fields["new_password1"].label = "Nueva contraseña"
    form.fields["new_password2"].label = "Confirmar nueva contraseña"

    for campo in form.fields.values():
        campo.help_text = ""

    form.fields["old_password"].widget.attrs.pop(
        "autofocus", None
    )

    return form


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def configuracion(request):

    if request.method == "POST":

        with transaction.atomic():

            usuario = Usuario.objects.select_for_update().get(
                pk=request.user.pk
            )

            form = preparar_formulario_password(
                usuario,
                request.POST
            )

            if form.is_valid():

                usuario = form.save(commit=False)

                usuario.save(update_fields=["password"])

                ahora = timezone.now()

                TokenCuenta.objects.filter(
                    usuario=usuario,
                    proposito__in=[
                        TokenCuenta.Proposito.RECUPERACION,
                        TokenCuenta.Proposito.CAMBIO_CORREO,
                    ],
                    fecha_uso__isnull=True,
                    fecha_expiracion__gt=ahora
                ).update(fecha_expiracion=ahora)

                update_session_auth_hash(request, usuario)

                messages.success(
                    request,
                    "Tu contraseña se actualizó correctamente."
                )

                return redirect("cuentas:configuracion")

    else:

        form = preparar_formulario_password(
            request.user
        )

    return render(
        request,
        "cuentas/configuracion.html",
        {"form_password": form}
    )


@login_required
@require_POST
def guardar_tema(request):

    tema = request.POST.get("tema")

    es_json = (
        request.headers.get("Accept") == "application/json"
    )

    if tema not in Usuario.Tema.values:

        if es_json:
            return JsonResponse(
                {"error": "Tema no válido."},
                status=400
            )

        messages.error(request, "Tema no válido.")

        return redirect("cuentas:configuracion")

    Usuario.objects.filter(
        pk=request.user.pk
    ).update(tema=tema)

    if es_json:

        return JsonResponse({
            "correcto": True,
            "tema": tema
        })

    messages.success(
        request,
        "Tu preferencia de tema se guardó correctamente."
    )

    return redirect("cuentas:configuracion")
