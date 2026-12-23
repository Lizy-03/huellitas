import hashlib
import json

from .models import ReportePerfil


def evidencia_perfil(usuario):
    return {
        "nombre_evidencia": usuario.get_full_name(),
        "descripcion_evidencia": usuario.sobre_mi,
        "ubicacion_evidencia": usuario.ubicacion,
        "foto_evidencia": usuario.foto_perfil.name or ""
    }


def huella_perfil(evidencia):
    contenido = json.dumps(evidencia, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(contenido).hexdigest()


def contexto_reporte_perfil(usuario, perfil):

    puede_reportar = (
        usuario.is_authenticated
        and usuario.is_active
        and usuario.correo_verificado
        and usuario.rol == "usuario"
        and perfil.rol == "usuario"
        and perfil.is_active
        and perfil.correo_verificado
        and usuario.pk != perfil.pk
    )

    reporte_enviado = False

    if puede_reportar:
        reporte_enviado = ReportePerfil.objects.filter(
            perfil=perfil,
            reportante=usuario,
            huella_perfil=huella_perfil(evidencia_perfil(perfil))
        ).exists()

    return {
        "puede_reportar_perfil": puede_reportar,
        "reporte_perfil_enviado": reporte_enviado
    }
