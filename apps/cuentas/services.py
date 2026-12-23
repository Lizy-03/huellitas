import hashlib
import secrets
import logging

from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from .models import Usuario, TokenCuenta

logger = logging.getLogger(__name__)


def generar_hash(token):
    return hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()


def enviar_verificacion(request, usuario):

    with transaction.atomic():

        usuario = Usuario.objects.select_for_update().get(
            pk=usuario.pk
        )

        if usuario.correo_verificado or not usuario.is_active:
            return "inactivo"

        ahora = timezone.now()

        reciente = TokenCuenta.objects.filter(
            usuario=usuario,
            proposito=TokenCuenta.Proposito.VERIFICACION,
            fecha_creacion__gte=ahora - timedelta(minutes=1)
        ).exists()

        if reciente:
            return "espera"

        TokenCuenta.objects.filter(
            usuario=usuario,
            proposito=TokenCuenta.Proposito.VERIFICACION,
            fecha_uso__isnull=True,
            fecha_expiracion__gt=ahora
        ).update(fecha_expiracion=ahora)

        token = secrets.token_urlsafe(32)

        registro = TokenCuenta.objects.create(
            usuario=usuario,
            token_hash=generar_hash(token),
            proposito=TokenCuenta.Proposito.VERIFICACION,
            correo_destino=usuario.email,
            fecha_expiracion=ahora + timedelta(hours=24)
        )

    enlace = request.build_absolute_uri(
        reverse("cuentas:verificar", args=[token])
    )

    mensaje = (
        f"Hola, {usuario.first_name}.\n\n"
        "Gracias por formar parte de Huellitas.\n\n"
        "Confirma tu correo mediante el siguiente enlace:\n"
        f"{enlace}\n\n"
        "El enlace estará disponible durante 24 horas.\n\n"
        "Huellitas - Camino a casa"
    )

    try:
        cantidad = send_mail(
            subject="Verifica tu correo | Huellitas",
            message=mensaje,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[usuario.email],
            fail_silently=False,
        )
        if cantidad:
            return "enviado"
    except Exception as error:
        # No registrar la dirección ni el enlace de verificación.
        logger.warning("Falló el envío del correo de verificación (%s).", type(error).__name__)

    # La espera evita reintentos masivos incluso si el proveedor no responde.
    TokenCuenta.objects.filter(pk=registro.pk, fecha_uso__isnull=True).update(
        fecha_expiracion=timezone.now()
    )
    return "error"
