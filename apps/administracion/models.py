from django.conf import settings
from django.db import models


class HistorialAdministrativo(models.Model):

    administrador = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="acciones_administrativas"
    )

    publicacion = models.ForeignKey(
        "publicaciones.Publicacion",
        on_delete=models.PROTECT,
        null=True,
        blank=True
    )

    accion = models.CharField(max_length=50)

    motivo = models.TextField(
        max_length=500,
        blank=True
    )

    fecha = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "historial_administrativo"
        ordering = ["-fecha"]

    def __str__(self):
        return f"{self.accion} - {self.fecha}"

class ReportePrivadoBase(models.Model):

    class Estado(models.TextChoices):
        PENDIENTE = "pendiente", "Pendiente"
        ATENDIDO = "atendido", "Atendido"
        DESESTIMADO = "desestimado", "Desestimado"

    reportante = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="%(class)s_enviados"
    )
    motivo = models.CharField(max_length=30)
    detalle = models.TextField(max_length=500, blank=True)
    estado = models.CharField(
        max_length=20, choices=Estado.choices, default=Estado.PENDIENTE
    )
    revisado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="%(class)s_revisados"
    )
    motivo_resolucion = models.TextField(max_length=500, blank=True)
    fecha_creacion = models.DateTimeField(auto_now_add=True)
    fecha_revision = models.DateTimeField(null=True, blank=True)

    class Meta:
        abstract = True
        ordering = ["-fecha_creacion", "-pk"]


class ReporteMensaje(ReportePrivadoBase):

    class Motivo(models.TextChoices):
        ACOSO = "acoso", "Acoso o insultos"
        AMENAZAS = "amenazas", "Amenazas"
        ESTAFA = "estafa", "Posible estafa"
        INAPROPIADO = "inapropiado", "Contenido inapropiado"
        SPAM = "spam", "Mensajes no deseados"
        OTRO = "otro", "Otro motivo"

    motivo = models.CharField(max_length=30, choices=Motivo.choices)
    mensaje = models.ForeignKey(
        "mensajeria.Mensaje",
        on_delete=models.PROTECT,
        related_name="reportes"
    )

    class Meta:
        db_table = "reportes_mensajes"
        ordering = ["-fecha_creacion", "-pk"]
        indexes = [models.Index(fields=["estado", "fecha_creacion"])]
        constraints = [
            models.UniqueConstraint(
                fields=["mensaje", "reportante"],
                name="reporte_mensaje_reportante_unico"
            )
        ]

    def __str__(self):
        return f"Reporte de mensaje {self.pk}"


class ReportePerfil(ReportePrivadoBase):

    class Motivo(models.TextChoices):
        SUPLANTACION = "suplantacion", "Suplantación de identidad"
        FOTO = "foto", "Fotografía inapropiada"
        INFORMACION = "informacion", "Información falsa o engañosa"
        OFENSIVO = "ofensivo", "Contenido ofensivo"
        ESTAFA = "estafa", "Posible cuenta fraudulenta"
        OTRO = "otro", "Otro motivo"

    motivo = models.CharField(max_length=30, choices=Motivo.choices)
    perfil = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="reportes_perfil_recibidos"
    )
    huella_perfil = models.CharField(max_length=64)
    nombre_evidencia = models.CharField(max_length=301)
    descripcion_evidencia = models.TextField(max_length=500, blank=True)
    ubicacion_evidencia = models.CharField(max_length=150, blank=True)
    foto_evidencia = models.CharField(max_length=255, blank=True)

    class Meta:
        db_table = "reportes_perfiles"
        ordering = ["-fecha_creacion", "-pk"]
        indexes = [models.Index(fields=["estado", "fecha_creacion"])]
        constraints = [
            models.UniqueConstraint(
                fields=["perfil", "reportante", "huella_perfil"],
                name="reporte_perfil_version_unico"
            )
        ]

    def __str__(self):
        return f"Reporte de perfil {self.pk}"


class Infraccion(models.Model):

    class Tipo(models.TextChoices):
        PUBLICACION = "publicacion", "Publicación"
        MENSAJE = "mensaje", "Mensaje"
        PERFIL = "perfil", "Perfil"

    tipo = models.CharField(max_length=20, choices=Tipo.choices)
    objeto_id = models.PositiveBigIntegerField()
    version = models.CharField(max_length=64, blank=True, default="")
    reporte_origen_id = models.PositiveBigIntegerField()

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="infracciones_confirmadas"
    )
    administrador = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="infracciones_revisadas"
    )

    motivo = models.TextField(max_length=500)
    fecha_confirmacion = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "infracciones"
        ordering = ["-fecha_confirmacion", "-pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["tipo", "objeto_id", "version"],
                name="infraccion_hecho_unico"
            )
        ]
        indexes = [
            models.Index(fields=["usuario", "fecha_confirmacion"], name="infraccion_usuario_fecha_idx")
        ]

    def __str__(self):
        return f"Infracción {self.pk} - {self.get_tipo_display()}"


class ImagenEvidencia(models.Model):
    # Los bytes no se exponen mediante MEDIA_URL.
    tipo = models.CharField(max_length=20, choices=Infraccion.Tipo.choices)
    reporte_id = models.PositiveBigIntegerField()
    clase = models.CharField(max_length=12, choices=[("original", "Original"), ("adjunta", "Adjunta")])
    orden = models.PositiveSmallIntegerField()
    contenido = models.BinaryField(editable=False)

    class Meta:
        db_table = "imagenes_evidencia"
        ordering = ["clase", "orden"]
        constraints = [models.UniqueConstraint(
            fields=["tipo", "reporte_id", "clase", "orden"],
            name="imagen_evidencia_unica"
        )]


class VinculoInfraccion(models.Model):
    tipo = models.CharField(max_length=20, choices=Infraccion.Tipo.choices)
    reporte_id = models.PositiveBigIntegerField()
    objeto_id = models.PositiveBigIntegerField()
    version = models.CharField(max_length=64, blank=True, default="")
    infraccion = models.ForeignKey(Infraccion, on_delete=models.PROTECT, related_name="reportes_vinculados")

    class Meta:
        db_table = "vinculos_infraccion"
        indexes = [models.Index(fields=["tipo", "objeto_id", "version"], name="vinculo_hecho_idx")]
        constraints = [models.UniqueConstraint(fields=["tipo", "reporte_id"], name="vinculo_reporte_unico")]


class Sancion(models.Model):
    class Nivel(models.IntegerChoices):
        ADVERTENCIA = 1, "Advertencia"
        DIA = 2, "Suspensión de 24 horas"
        TRES_DIAS = 3, "Suspensión de 3 días"
        INDEFINIDA = 4, "Inhabilitación indefinida"

    infraccion = models.OneToOneField(Infraccion, on_delete=models.PROTECT, related_name="sancion")
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="sanciones")
    nivel = models.PositiveSmallIntegerField(choices=Nivel.choices)
    inicio = models.DateTimeField()
    fin = models.DateTimeField(null=True, blank=True)
    levantada_en = models.DateTimeField(null=True, blank=True)
    levantada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="sanciones_levantadas"
    )
    motivo_levantamiento = models.TextField(max_length=500, blank=True)
    leida_en = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "sanciones"
        ordering = ["-inicio", "-id"]
        indexes = [models.Index(fields=["usuario", "levantada_en", "fin"], name="sancion_usuario_vigencia_idx")]
