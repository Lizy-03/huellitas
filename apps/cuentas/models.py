from django.db import models
from django.db.models.functions import Lower
from django.contrib.auth.models import AbstractUser

from .managers import UsuarioManager


class Usuario(AbstractUser):

    class Rol(models.TextChoices):
        USUARIO = "usuario", "Usuario"
        ADMINISTRADOR = "administrador", "Administrador"

    class Tema(models.TextChoices):
        CLARO = "claro", "Claro"
        OSCURO = "oscuro", "Oscuro"

    username = None

    email = models.EmailField(
        "Correo electrónico",
        unique=True
    )

    first_name = models.CharField(
        "Nombres",
        max_length=150
    )

    last_name = models.CharField(
        "Apellidos",
        max_length=150
    )

    rol = models.CharField(
        max_length=20,
        choices=Rol.choices,
        default=Rol.USUARIO
    )

    correo_verificado = models.BooleanField(
        default=False
    )

    foto_perfil = models.ImageField(
        upload_to="perfiles/",
        blank=True
    )

    ubicacion = models.CharField(
        max_length=150,
        blank=True
    )

    sobre_mi = models.TextField(
        max_length=500,
        blank=True
    )

    tema = models.CharField(
        max_length=10,
        choices=Tema.choices,
        default=Tema.CLARO
    )

    fecha_aceptacion_terminos = models.DateTimeField(
        null=True,
        blank=True
    )

    version_terminos = models.CharField(max_length=24, blank=True, default="")
    version_privacidad = models.CharField(max_length=24, blank=True, default="")
    fecha_lectura_privacidad = models.DateTimeField(null=True, blank=True)

    fecha_solicitud_eliminacion = models.DateTimeField(
        null=True,
        blank=True
    )

    USERNAME_FIELD = "email"

    REQUIRED_FIELDS = ["first_name", "last_name"]

    objects = UsuarioManager()

    class Meta:
        db_table = "usuarios"
        verbose_name = "Usuario"
        verbose_name_plural = "Usuarios"

        constraints = [
            models.UniqueConstraint(
                Lower("email"),
                name="usuarios_correo_unico_ci"
            )
        ]

    def save(self, *args, **kwargs):
        self.email = self.email.strip().lower()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.email

class TokenCuenta(models.Model):

    class Proposito(models.TextChoices):
        VERIFICACION = "verificacion", "Verificar correo"
        CAMBIO_CORREO = "cambio_correo", "Cambiar correo"
        RECUPERACION = "recuperacion", "Recuperar contraseña"

    usuario = models.ForeignKey(
        Usuario,
        on_delete=models.CASCADE,
        related_name="tokens_cuenta"
    )

    token_hash = models.CharField(
        max_length=64,
        unique=True
    )

    proposito = models.CharField(
        max_length=20,
        choices=Proposito.choices
    )

    correo_destino = models.EmailField()

    fecha_creacion = models.DateTimeField(
        auto_now_add=True
    )

    fecha_expiracion = models.DateTimeField()

    fecha_uso = models.DateTimeField(
        null=True,
        blank=True
    )

    class Meta:
        db_table = "tokens_cuenta"
        verbose_name = "Token de cuenta"
        verbose_name_plural = "Tokens de cuenta"

    def __str__(self):
        return f"{self.usuario.email} - {self.proposito}"


class AvisoCuenta(models.Model):
    usuario = models.ForeignKey(Usuario, on_delete=models.CASCADE, related_name="avisos_cuenta")
    tipo = models.CharField(
        max_length=20,
        choices=[("solicitud", "Solicitud"), ("publicacion", "Publicación"), ("reporte", "Reporte")]
    )
    objeto_id = models.PositiveBigIntegerField(null=True, blank=True)
    titulo = models.CharField(max_length=120)
    texto = models.CharField(max_length=250)
    fecha = models.DateTimeField(auto_now_add=True)
    leida = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "avisos_cuenta"
        ordering = ["-fecha", "-pk"]
        indexes = [models.Index(fields=["usuario", "leida"], name="aviso_usuario_leido_idx")]
