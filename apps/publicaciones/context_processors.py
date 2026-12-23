from .models import PublicacionGuardada
from .consultas import contar_solicitudes_pendientes
from apps.administracion.models import Sancion


def publicaciones_guardadas(request):
    usuario = request.user
    ids_guardadas = set()
    solicitudes_pendientes = 0
    tiene_sanciones = False
    if usuario.is_authenticated and usuario.is_active and usuario.rol == "usuario":
        if not usuario.correo_verificado:
            tiene_sanciones = Sancion.objects.filter(usuario=usuario).exists()
        if not getattr(request, "cuenta_restringida", False):
            ids_guardadas = set(PublicacionGuardada.objects.filter(
                usuario=usuario
            ).values_list("publicacion_id", flat=True))
            if usuario.correo_verificado:
                solicitudes_pendientes = contar_solicitudes_pendientes(usuario)
    return {
        "ids_guardadas": ids_guardadas,
        "solicitudes_pendientes": solicitudes_pendientes,
        "tiene_sanciones": tiene_sanciones,
    }
