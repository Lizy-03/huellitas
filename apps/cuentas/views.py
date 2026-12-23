
from math import ceil
from datetime import timedelta
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.db import transaction, IntegrityError
from django.shortcuts import render, redirect
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from .forms import RegistroForm
from .models import Usuario, TokenCuenta
from .services import enviar_verificacion, generar_hash
from .documentos import documentos_confirmados, CLAVE_LECTURA, DOCUMENTOS


def registro(request):

    if request.user.is_authenticated:
        return redirect("principal:inicio")

    form = RegistroForm(request.POST or None)
    confirmados = documentos_confirmados(request)
    if request.method == "POST" and form.is_bound:
        form.is_valid()
        for documento in DOCUMENTOS:
            if documento not in confirmados:
                form.add_error(documento, "Abre el documento y confirma su lectura antes de continuar.")

    if request.method == "POST" and form.is_valid():

        try:
            with transaction.atomic():
                usuario = form.save()
        except IntegrityError:
            form.add_error(
                "email",
                "No se pudo registrar este correo."
            )
        else:
            request.session.pop(CLAVE_LECTURA, None)
            login(request, usuario)
            _solicitar_verificacion(request, usuario)

            return redirect("cuentas:verificacion_pendiente")

    return render(
        request,
        "cuentas/autenticacion.html",
        {"form": form, "es_registro": True, "documentos_confirmados": confirmados}
    )


def _solicitar_verificacion(request, usuario):
    resultado = enviar_verificacion(request, usuario)
    if resultado != "espera":
        request.session["resultado_verificacion"] = {"usuario": usuario.pk, "estado": resultado}
    return resultado


@never_cache
@login_required
def verificacion_pendiente(request):
    if request.user.correo_verificado:
        return redirect("principal:inicio")
    ultimo = TokenCuenta.objects.filter(
        usuario=request.user, proposito=TokenCuenta.Proposito.VERIFICACION
    ).order_by("-fecha_creacion").first()
    restante = max(
        0,
        ceil((ultimo.fecha_creacion + timedelta(minutes=1) - timezone.now()).total_seconds())
    ) if ultimo else 0
    resultado = request.session.get("resultado_verificacion", {})
    return render(request, "cuentas/verificacion.html", {
        "estado": "pendiente",
        "estado_envio": resultado.get("estado") if resultado.get("usuario") == request.user.pk else "",
        "correo_consola": bool(settings.DEBUG and settings.EMAIL_BACKEND == "django.core.mail.backends.console.EmailBackend"),
        "restante": restante,
    })


@login_required
@require_POST
def reenviar_verificacion(request):
    if request.user.correo_verificado:
        return redirect("principal:inicio")
    resultado = _solicitar_verificacion(request, request.user)
    if resultado == "enviado":
        messages.success(request, "Se generó un nuevo enlace de verificación.")
    elif resultado == "espera":
        messages.info(
            request,
            "Espera a que termine la cuenta regresiva antes de volver a solicitar el enlace."
        )
    else:
        messages.error(request, "No se pudo enviar el enlace. Vuelve a intentarlo cuando se habilite el botón.")
    return redirect("cuentas:verificacion_pendiente")


@never_cache
def verificar(request, token):

    hash_token = generar_hash(token)

    def buscar_token():
        return TokenCuenta.objects.filter(
            token_hash=hash_token,
            proposito=TokenCuenta.Proposito.VERIFICACION,
            fecha_uso__isnull=True,
            fecha_expiracion__gt=timezone.now()
        ).select_related("usuario").first()

    registro_token = buscar_token()

    estado = "invalido"

    if (
        registro_token
        and registro_token.usuario.is_active
        and not registro_token.usuario.correo_verificado
        and registro_token.correo_destino == registro_token.usuario.email
    ):
        estado = "confirmar"

        if request.method == "POST":

            with transaction.atomic():

                usuario = Usuario.objects.select_for_update().get(
                    pk=registro_token.usuario_id
                )

                registro_token = buscar_token()

                if (
                    registro_token
                    and usuario.is_active
                    and not usuario.correo_verificado
                    and registro_token.correo_destino == usuario.email
                ):
                    usuario.correo_verificado = True

                    usuario.save(
                        update_fields=["correo_verificado"]
                    )

                    registro_token.fecha_uso = timezone.now()

                    registro_token.save(
                        update_fields=["fecha_uso"]
                    )

                    estado = "exito"

                else:
                    estado = "invalido"

    respuesta = render(
        request,
        "cuentas/verificacion.html",
        {"estado": estado}
    )

    respuesta["Referrer-Policy"] = "same-origin"

    return respuesta
