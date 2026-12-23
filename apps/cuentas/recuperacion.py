import secrets

from datetime import timedelta

from django import forms
from django.conf import settings
from django.contrib.auth.forms import SetPasswordForm
from django.core.mail import send_mail
from django.db import transaction
from django.shortcuts import render, redirect
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .models import Usuario, TokenCuenta
from .services import generar_hash


class RecuperacionForm(forms.Form):

    email = forms.EmailField(
        label="Correo electrónico",
        max_length=254
    )


@require_http_methods(["GET", "POST"])
def solicitar_recuperacion(request):

    form = RecuperacionForm(
        request.POST if request.method == "POST" else None
    )

    if request.method == "POST" and form.is_valid():

        email = form.cleaned_data["email"].strip().lower()

        token = None

        with transaction.atomic():

            usuario = Usuario.objects.select_for_update().filter(
                email__iexact=email,
                is_active=True
            ).first()

            if usuario and usuario.has_usable_password():

                ahora = timezone.now()

                tokens = TokenCuenta.objects.filter(
                    usuario=usuario,
                    proposito=TokenCuenta.Proposito.RECUPERACION
                )

                reciente = tokens.filter(
                    fecha_creacion__gte=ahora - timedelta(minutes=1)
                ).exists()

                if not reciente:

                    tokens.filter(
                        fecha_uso__isnull=True,
                        fecha_expiracion__gt=ahora
                    ).update(fecha_expiracion=ahora)

                    token = secrets.token_urlsafe(32)

                    TokenCuenta.objects.create(
                        usuario=usuario,
                        token_hash=generar_hash(token),
                        proposito=TokenCuenta.Proposito.RECUPERACION,
                        correo_destino=usuario.email,
                        fecha_expiracion=ahora + timedelta(minutes=60)
                    )

        if token:

            enlace = request.build_absolute_uri(
                reverse(
                    "cuentas:restablecer",
                    args=[token]
                )
            )

            send_mail(
                subject="Recupera tu contraseña | Huellitas",
                message=(
                    f"Hola, {usuario.first_name}.\n\n"
                    "Puedes cambiar tu contraseña mediante "
                    "el siguiente enlace:\n\n"
                    f"{enlace}\n\n"
                    "El enlace es válido durante 60 minutos.\n\n"
                    "Si no solicitaste este cambio, "
                    "ignora este mensaje.\n\n"
                    "Huellitas - Camino a casa"
                ),
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[email],
                fail_silently=False
            )

        return redirect("cuentas:recuperacion_enviada")

    return render(
        request,
        "cuentas/recuperacion.html",
        {"estado": "solicitar", "form": form}
    )


def recuperacion_enviada(request):

    return render(
        request,
        "cuentas/recuperacion.html",
        {"estado": "enviado"}
    )


@never_cache
@require_http_methods(["GET", "POST"])
def restablecer(request, token):

    estado = "invalido"
    form = None

    with transaction.atomic():

        registro = TokenCuenta.objects.filter(
            token_hash=generar_hash(token),
            proposito=TokenCuenta.Proposito.RECUPERACION
        ).first()

        if registro:

            usuario = Usuario.objects.select_for_update().get(
                pk=registro.usuario_id
            )

            registro.refresh_from_db()

            if (
                registro.fecha_uso is None
                and registro.fecha_expiracion > timezone.now()
                and usuario.is_active
                and usuario.has_usable_password()
                and registro.correo_destino == usuario.email
            ):

                estado = "restablecer"

                form = SetPasswordForm(
                    usuario,
                    request.POST if request.method == "POST" else None
                )

                form.fields["new_password1"].label = "Nueva contraseña"
                form.fields["new_password2"].label = "Confirmar contraseña"

                form.fields["new_password1"].help_text = ""

                form.fields["new_password2"].help_text = ""

                if request.method == "POST" and form.is_valid():

                    form.save()

                    ahora = timezone.now()

                    registro.fecha_uso = ahora
                    registro.save(update_fields=["fecha_uso"])

                    TokenCuenta.objects.filter(
                        usuario=usuario,
                        proposito__in=[
                            TokenCuenta.Proposito.RECUPERACION,
                            TokenCuenta.Proposito.CAMBIO_CORREO,
                        ],
                        fecha_uso__isnull=True,
                        fecha_expiracion__gt=ahora
                    ).update(fecha_expiracion=ahora)

                    return redirect("cuentas:recuperacion_completa")

    respuesta = render(
        request,
        "cuentas/recuperacion.html",
        {"estado": estado, "form": form}
    )

    respuesta["Referrer-Policy"] = "same-origin"

    return respuesta


def recuperacion_completa(request):

    return render(
        request,
        "cuentas/recuperacion.html",
        {"estado": "completo"}
    )
