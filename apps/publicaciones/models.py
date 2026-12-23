
from django.conf import settings
from django.db import models
from django.db.models import Q


class Publicacion(models.Model):

    class Categoria(models.TextChoices):
        ADOPCION = "adopcion", "En adopción"
        PERDIDA = "perdida", "Perdida"
        ENCONTRADA = "encontrada", "Encontrada"

    class Especie(models.TextChoices):
        PERRO = "perro", "Perro"
        GATO = "gato", "Gato"
        CONEJO = "conejo", "Conejo"
        HAMSTER = "hamster", "Hámster"
        AVE = "ave", "Ave doméstica"
        OTRO = "otro", "Otra mascota doméstica"

    class Sexo(models.TextChoices):
        MACHO = "macho", "Macho"
        HEMBRA = "hembra", "Hembra"
        DESCONOCIDO = "desconocido", "Desconocido"

    class Tamano(models.TextChoices):
        PEQUENO = "pequeno", "Pequeño"
        MEDIANO = "mediano", "Mediano"
        GRANDE = "grande", "Grande"
        DESCONOCIDO = "desconocido", "Desconocido"

    class Salud(models.TextChoices):
        SI = "si", "Sí"
        NO = "no", "No"
        DESCONOCIDO = "desconocido", "No se sabe"

    class Moderacion(models.TextChoices):
        PENDIENTE = "pendiente", "Pendiente de revisión"
        APROBADA = "aprobada", "Aprobada"
        RECHAZADA = "rechazada", "Rechazada"
        RETIRADA = "retirada", "Retirada"
        ELIMINADA = "eliminada", "Eliminada"

    class EstadoCaso(models.TextChoices):
        DISPONIBLE = "disponible", "Disponible"
        EN_PROCESO = "en_proceso", "En proceso"
        ADOPTADA = "adoptada", "Adoptada"

        BUSCANDO = "buscando", "Buscando"
        LOCALIZADA = "localizada", "Localizada"

        BUSCANDO_DUENO = "buscando_dueno", "Buscando dueño"
        REUNIDA = "reunida", "Reunida con su familia"

    autor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="publicaciones"
    )

    categoria = models.CharField(
        max_length=20,
        choices=Categoria.choices
    )

    nombre_mascota = models.CharField(
        max_length=80,
        blank=True
    )

    especie = models.CharField(
        max_length=20,
        choices=Especie.choices
    )

    sexo = models.CharField(
        max_length=15,
        choices=Sexo.choices,
        default=Sexo.DESCONOCIDO
    )

    edad_meses = models.PositiveSmallIntegerField(
        null=True,
        blank=True
    )

    tamano = models.CharField(
        max_length=15,
        choices=Tamano.choices,
        default=Tamano.DESCONOCIDO
    )

    ubicacion = models.CharField(max_length=150)

    descripcion = models.TextField(
        max_length=1500,
        blank=True
    )

    vacunada = models.CharField(
        max_length=15,
        choices=Salud.choices,
        default=Salud.DESCONOCIDO
    )

    esterilizada = models.CharField(
        max_length=15,
        choices=Salud.choices,
        default=Salud.DESCONOCIDO
    )

    desparasitada = models.CharField(
        max_length=15,
        choices=Salud.choices,
        default=Salud.DESCONOCIDO
    )

    fecha_evento = models.DateField(
        null=True,
        blank=True
    )

    caracteristicas = models.TextField(
        max_length=500,
        blank=True
    )

    estado_moderacion = models.CharField(
        max_length=20,
        choices=Moderacion.choices,
        default=Moderacion.PENDIENTE
    )

    estado_caso = models.CharField(
        max_length=20,
        choices=EstadoCaso.choices
    )

    motivo_moderacion = models.TextField(
        max_length=500,
        blank=True
    )

    fecha_creacion = models.DateTimeField(
        auto_now_add=True
    )

    fecha_actualizacion = models.DateTimeField(
        auto_now=True
    )

    fecha_aprobacion = models.DateTimeField(
        null=True,
        blank=True
    )

    fecha_resolucion = models.DateTimeField(
        null=True,
        blank=True
    )

    class Meta:
        db_table = "publicaciones"

        ordering = ["-fecha_creacion"]

        indexes = [
            models.Index(
                fields=["estado_moderacion", "categoria"]
            )
        ]

        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(
                        categoria="adopcion",
                        estado_caso__in=[
                            "disponible",
                            "en_proceso",
                            "adoptada"
                        ]
                    )
                    | Q(
                        categoria="perdida",
                        estado_caso__in=[
                            "buscando",
                            "localizada"
                        ]
                    )
                    | Q(
                        categoria="encontrada",
                        estado_caso__in=[
                            "buscando_dueno",
                            "reunida"
                        ]
                    )
                ),
                name="publicacion_estado_caso_valido"
            )
        ]

    def __str__(self):
        return self.nombre_mascota or self.get_especie_display()

    @property
    def edad_legible(self):

        if self.edad_meses is None:
            return "Edad desconocida"

        if self.edad_meses == 0:
            return "Menos de un mes"

        anos, meses = divmod(self.edad_meses, 12)

        partes = []

        if anos:
            partes.append(
                f"{anos} año" if anos == 1 else f"{anos} años"
            )

        if meses:
            partes.append(
                f"{meses} mes" if meses == 1 else f"{meses} meses"
            )

        return " y ".join(partes)

class Fotografia(models.Model):

    publicacion = models.ForeignKey(
        Publicacion,
        on_delete=models.CASCADE,
        related_name="fotografias"
    )

    imagen = models.ImageField(
        upload_to="publicaciones/"
    )

    orden = models.PositiveSmallIntegerField()

    class Meta:
        db_table = "fotografias"
        ordering = ["orden"]

        constraints = [
            models.UniqueConstraint(
                fields=["publicacion", "orden"],
                name="fotografia_orden_unico"
            ),

            models.CheckConstraint(
                condition=Q(
                    orden__gte=1,
                    orden__lte=3
                ),
                name="fotografia_orden_valido"
            )
        ]

    def __str__(self):
        return f"Fotografía {self.orden} de {self.publicacion}"

class PublicacionGuardada(models.Model):

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="publicaciones_guardadas"
    )

    publicacion = models.ForeignKey(
        Publicacion,
        on_delete=models.CASCADE,
        related_name="guardados"
    )

    fecha_guardado = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:

        db_table = "publicaciones_guardadas"

        ordering = ["-fecha_guardado"]

        constraints = [
            models.UniqueConstraint(
                fields=["usuario", "publicacion"],
                name="publicacion_guardada_unica"
            )
        ]

    def __str__(self):
        return f"{self.usuario} - {self.publicacion}"
    
class SolicitudAdopcion(models.Model):

    class Estado(models.TextChoices):

        PENDIENTE = "pendiente", "Pendiente"
        APROBADA = "aprobada", "Aprobada"
        RECHAZADA = "rechazada", "Rechazada"
        CANCELADA = "cancelada", "Cancelada"
        COMPLETADA = "completada", "Completada"

    publicacion = models.ForeignKey(
        Publicacion,
        on_delete=models.PROTECT,
        related_name="solicitudes_adopcion"
    )

    solicitante = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="solicitudes_enviadas"
    )

    motivo = models.TextField(max_length=1000)

    tiene_mascotas = models.BooleanField()

    compromiso = models.BooleanField(default=False)

    estado = models.CharField(
        max_length=20,
        choices=Estado.choices,
        default=Estado.PENDIENTE
    )

    motivo_respuesta = models.TextField(
        max_length=500,
        blank=True
    )

    fecha_creacion = models.DateTimeField(
        auto_now_add=True
    )

    fecha_actualizacion = models.DateTimeField(
        auto_now=True
    )

    fecha_respuesta = models.DateTimeField(
        null=True,
        blank=True
    )

    class Meta:

        db_table = "solicitudes_adopcion"

        ordering = ["-fecha_creacion"]

        constraints = [

            models.UniqueConstraint(
                fields=["publicacion", "solicitante"],
                condition=Q(
                    estado__in=["pendiente", "aprobada"]
                ),
                name="solicitud_adopcion_activa_unica"
            ),

            models.UniqueConstraint(
                fields=["publicacion"],
                condition=Q(estado="aprobada"),
                name="solicitud_aprobada_unica"
            )

        ]

    def __str__(self):

        return f"{self.solicitante} - {self.publicacion}"

class ReportePublicacion(models.Model):

    class Motivo(models.TextChoices):
        INFORMACION_FALSA = "informacion_falsa", "Información falsa o engañosa"
        CONTENIDO_INAPROPIADO = "contenido_inapropiado", "Contenido inapropiado"
        POSIBLE_ESTAFA = "posible_estafa", "Posible estafa o cobro indebido"
        DUPLICADA = "duplicada", "Publicación duplicada"
        MALTRATO = "maltrato", "Maltrato animal o situación de riesgo"
        SEGURIDAD = "seguridad_encuentro", "Incidente de seguridad durante la coordinación o el encuentro"
        OTRO = "otro", "Otro motivo"

    class Estado(models.TextChoices):
        PENDIENTE = "pendiente", "Pendiente"
        ATENDIDO = "atendido", "Atendido"
        DESESTIMADO = "desestimado", "Desestimado"

    publicacion = models.ForeignKey(
        Publicacion,
        on_delete=models.PROTECT,
        related_name="reportes"
    )

    reportante = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="reportes_enviados"
    )

    motivo = models.CharField(
        max_length=30,
        choices=Motivo.choices
    )

    detalle = models.TextField(max_length=500, blank=True)
    version = models.CharField(max_length=64, blank=True, default="")
    evidencia = models.JSONField(default=dict, blank=True)

    estado = models.CharField(
        max_length=20,
        choices=Estado.choices,
        default=Estado.PENDIENTE
    )

    revisado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="reportes_revisados",
        null=True,
        blank=True
    )

    motivo_resolucion = models.TextField(max_length=500, blank=True)

    fecha_creacion = models.DateTimeField(auto_now_add=True)

    fecha_revision = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "reportes_publicaciones"
        ordering = ["-fecha_creacion", "-pk"]
        indexes = [models.Index(fields=["estado", "fecha_creacion"])]
        constraints = [
            models.UniqueConstraint(
                fields=["publicacion", "reportante", "version"],
                name="reporte_publicacion_version_unico"
            )
        ]

    def __str__(self):
        return f"Reporte {self.pk} - {self.publicacion}"
