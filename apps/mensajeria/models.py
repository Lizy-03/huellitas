from django.conf import settings
from django.db import models


class Conversacion(models.Model):

    publicacion = models.ForeignKey(
        "publicaciones.Publicacion",
        on_delete=models.PROTECT,
        related_name="conversaciones"
    )

    interesado = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="conversaciones_iniciadas"
    )

    cerrada = models.BooleanField(
        default=False
    )

    fecha_creacion = models.DateTimeField(
        auto_now_add=True
    )

    fecha_actualizacion = models.DateTimeField(
        auto_now=True
    )

    fecha_cierre = models.DateTimeField(
        null=True,
        blank=True
    )

    class Meta:
        db_table = "conversaciones"

        ordering = ["-fecha_actualizacion"]

        constraints = [
            models.UniqueConstraint(
                fields=["publicacion", "interesado"],
                name="conversacion_publicacion_interesado_unica"
            )
        ]

    def __str__(self):
        return f"Conversación {self.pk} - {self.publicacion}"


class Mensaje(models.Model):

    conversacion = models.ForeignKey(
        Conversacion,
        on_delete=models.PROTECT,
        related_name="mensajes"
    )

    remitente = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="mensajes_enviados"
    )

    texto = models.TextField(
        max_length=2000
    )

    fecha_envio = models.DateTimeField(
        auto_now_add=True
    )

    fecha_lectura = models.DateTimeField(
        null=True,
        blank=True
    )

    class Meta:
        db_table = "mensajes"

        ordering = ["fecha_envio", "id"]

        indexes = [
            models.Index(
                fields=["conversacion", "fecha_lectura"]
            )
        ]

    def __str__(self):
        return f"Mensaje {self.pk}"

class ImagenMensaje(models.Model):
    mensaje = models.OneToOneField(Mensaje, on_delete=models.PROTECT, related_name="imagen_privada")
    contenido = models.BinaryField(editable=False)

    class Meta:
        db_table = "imagenes_mensajes"
