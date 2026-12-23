import secrets

from datetime import timedelta
from smtplib import SMTPException

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.mail import send_mail
from django.db import transaction, IntegrityError
from django.shortcuts import render, redirect
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import (
    require_http_methods,
    require_POST,
)

from .models import Usuario, TokenCuenta
from .forms import CambioCorreoForm, EliminacionCuentaForm
from .services import generar_hash


# CAMBIO DE CORREO

@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def cambiar_correo(request):

    form = CambioCorreoForm(request.user)
    token = None

    if request.method == "POST":

        with transaction.atomic():

            usuario = Usuario.objects.select_for_update().get(
                pk=request.user.pk
            )

            form = CambioCorreoForm(
                usuario,
                request.POST
            )

            if form.is_valid():

                ahora = timezone.now()

                tokens = TokenCuenta.objects.filter(
                    usuario=usuario,
                    proposito=TokenCuenta.Proposito.CAMBIO_CORREO
                )

                reciente = tokens.filter(
                    fecha_creacion__gte=ahora - timedelta(minutes=1)
                ).exists()

                if reciente:

                    form.add_error(
                        None,
                        "Espera un minuto antes de solicitar otro enlace."
                    )

                else:

                    tokens.filter(
                        fecha_uso__isnull=True,
                        fecha_expiracion__gt=ahora
                    ).update(fecha_expiracion=ahora)

                    nuevo_correo = form.cleaned_data["nuevo_correo"]

                    token = secrets.token_urlsafe(32)

                    registro = TokenCuenta.objects.create(
                        usuario=usuario,
                        token_hash=generar_hash(token),
                        proposito=TokenCuenta.Proposito.CAMBIO_CORREO,
                        correo_destino=nuevo_correo,
                        fecha_expiracion=ahora + timedelta(minutes=60)
                    )

        if token:

            enlace = request.build_absolute_uri(
                reverse(
                    "cuentas:confirmar_correo",
                    args=[token]
                )
            )

            try:

                enviados = send_mail(
                    subject="Confirma tu nuevo correo | Huellitas",
                    message=(
                        f"Hola, {usuario.first_name}.\n\n"
                        "Solicitaste cambiar tu correo electrónico.\n\n"
                        f"Confirma el cambio aquí:\n{enlace}\n\n"
                        "El enlace es válido durante 60 minutos.\n\n"
                        "Si no solicitaste este cambio, ignora el mensaje.\n\n"
                        "Huellitas - Camino a casa"
                    ),
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[nuevo_correo],
                    fail_silently=False
                )

                if not enviados:
                    raise OSError("No se envió el correo.")

            except (SMTPException, OSError):

                TokenCuenta.objects.filter(
                    pk=registro.pk,
                    fecha_uso__isnull=True
                ).update(fecha_expiracion=timezone.now())

                form.add_error(
                    None,
                    "No se pudo enviar el correo. Inténtalo nuevamente."
                )

            else:

                return render(
                    request,
                    "cuentas/gestion_cuenta.html",
                    {
                        "estado": "correo_enviado",
                        "nuevo_correo": nuevo_correo
                    }
                )

    return render(
        request,
        "cuentas/gestion_cuenta.html",
        {
            "estado": "cambiar_correo",
            "form": form
        }
    )


# CONFIRMAR EL NUEVO CORREO

@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def confirmar_correo(request, token):

    estado = "correo_invalido"
    nuevo_correo = None

    try:

        with transaction.atomic():

            usuario = Usuario.objects.select_for_update().get(
                pk=request.user.pk
            )

            registro = TokenCuenta.objects.filter(
                usuario=usuario,
                token_hash=generar_hash(token),
                proposito=TokenCuenta.Proposito.CAMBIO_CORREO,
                fecha_uso__isnull=True,
                fecha_expiracion__gt=timezone.now()
            ).first()

            if registro and usuario.is_active:

                nuevo_correo = registro.correo_destino

                ocupado = Usuario.objects.filter(
                    email__iexact=nuevo_correo
                ).exclude(pk=usuario.pk).exists()

                if not ocupado:

                    estado = "confirmar_correo"

                    if request.method == "POST":

                        usuario.email = nuevo_correo
                        usuario.correo_verificado = True

                        usuario.save(update_fields=[
                            "email",
                            "correo_verificado"
                        ])

                        ahora = timezone.now()

                        registro.fecha_uso = ahora
                        registro.save(update_fields=["fecha_uso"])

                        TokenCuenta.objects.filter(
                            usuario=usuario,
                            fecha_uso__isnull=True,
                            fecha_expiracion__gt=ahora
                        ).update(fecha_expiracion=ahora)

                        messages.success(
                            request,
                            "Tu correo electrónico se actualizó correctamente."
                        )

                        return redirect("cuentas:configuracion")

    except IntegrityError:

        estado = "correo_invalido"

    respuesta = render(
        request,
        "cuentas/gestion_cuenta.html",
        {
            "estado": estado,
            "nuevo_correo": nuevo_correo
        }
    )

    respuesta["Referrer-Policy"] = "same-origin"

    return respuesta


# SOLICITAR ELIMINACIÓN DE CUENTA

@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def solicitar_eliminacion(request):

    if (
        request.user.rol == Usuario.Rol.ADMINISTRADOR
        or request.user.is_superuser
    ):

        messages.error(
            request,
            "Las cuentas administrativas no pueden solicitar su eliminación."
        )

        return redirect("cuentas:configuracion")

    if request.user.fecha_solicitud_eliminacion:

        return redirect("cuentas:configuracion")

    form = EliminacionCuentaForm(request.user)

    if request.method == "POST":

        with transaction.atomic():

            usuario = Usuario.objects.select_for_update().get(
                pk=request.user.pk
            )

            form = EliminacionCuentaForm(
                usuario,
                request.POST
            )

            if form.is_valid():

                if not usuario.fecha_solicitud_eliminacion:

                    usuario.fecha_solicitud_eliminacion = timezone.now()

                    usuario.save(update_fields=[
                        "fecha_solicitud_eliminacion"
                    ])

                messages.success(
                    request,
                    "Tu solicitud de eliminación se registró correctamente."
                )

                return redirect("cuentas:configuracion")

    return render(
        request,
        "cuentas/gestion_cuenta.html",
        {
            "estado": "solicitar_eliminacion",
            "form": form
        }
    )


# CANCELAR SOLICITUD DE ELIMINACIÓN

@login_required
@require_POST
def cancelar_eliminacion(request):

    Usuario.objects.filter(
        pk=request.user.pk
    ).update(fecha_solicitud_eliminacion=None)

    messages.success(
        request,
        "Cancelaste la solicitud de eliminación de tu cuenta."
    )

    return redirect("cuentas:configuracion")
