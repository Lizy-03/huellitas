from datetime import timedelta
from calendar import monthrange

from django.db.models import Q
from django.utils import timezone

from .models import Infraccion, Sancion, ReporteMensaje, ReportePerfil


def restricciones_vigentes():
    ahora = timezone.now()
    return Sancion.objects.filter(
        nivel__gte=2, inicio__lte=ahora, levantada_en__isnull=True
    ).filter(Q(fin__isnull=True) | Q(fin__gt=ahora))


def cuenta_restringida(usuario_id):
    return bool(usuario_id and restricciones_vigentes().filter(usuario_id=usuario_id).exists())


MESES_COMPUTO = 6


def limite_infracciones(ahora=None):
    """Inicio de la ventana móvil de seis meses calendario, en hora local."""
    momento = ahora or timezone.now()
    if timezone.is_aware(momento):
        momento = timezone.localtime(momento)
    anio, mes = divmod(momento.year * 12 + momento.month - 1 - MESES_COMPUTO, 12)
    mes += 1
    return momento.replace(year=anio, month=mes,
                           day=min(momento.day, monthrange(anio, mes)[1]))


def infracciones_computables(usuario_id, ahora=None):
    ahora = ahora or timezone.now()
    return Infraccion.objects.filter(
        usuario_id=usuario_id,
        fecha_confirmacion__gt=limite_infracciones(ahora),
        fecha_confirmacion__lte=ahora,
    )


def aplicar_sancion(infraccion):
    # Se invoca en la misma transacción que confirma la infracción, con
    # bloqueo de la fila del usuario. No se sanciona dos veces el mismo hecho.
    inicio = timezone.now()
    cantidad = infracciones_computables(infraccion.usuario_id, inicio).count()
    nivel = min(max(cantidad, 1), 4)
    fin = inicio + timedelta(days=1 if nivel == 2 else 3) if nivel in (2, 3) else None
    sancion, _ = Sancion.objects.get_or_create(
        infraccion=infraccion,
        defaults={"usuario_id": infraccion.usuario_id, "nivel": nivel, "inicio": inicio, "fin": fin},
    )
    return sancion


def contar_revision():
    from apps.publicaciones.models import Publicacion, ReportePublicacion
    return {
        "moderacion": Publicacion.objects.filter(estado_moderacion="pendiente").count(),
        "reportes": sum(m.objects.filter(estado="pendiente").count() for m in (
            ReportePublicacion,
            ReporteMensaje,
            ReportePerfil
        ))
    }
