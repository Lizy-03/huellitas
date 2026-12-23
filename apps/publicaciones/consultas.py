from .models import Publicacion, SolicitudAdopcion
from apps.administracion.sanciones import restricciones_vigentes


def publicaciones_visibles():

    return Publicacion.objects.filter(
        estado_moderacion=Publicacion.Moderacion.APROBADA,
        autor__is_active=True,
        autor__correo_verificado=True
    ).exclude(autor_id__in=restricciones_vigentes().values("usuario_id")).select_related("autor").prefetch_related("fotografias")

def contar_solicitudes_pendientes(usuario):

    return SolicitudAdopcion.objects.filter(
        publicacion__autor=usuario,
        estado=SolicitudAdopcion.Estado.PENDIENTE
    ).count()
