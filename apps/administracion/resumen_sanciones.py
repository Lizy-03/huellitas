"""Contexto permitido para el titular de la cuenta, sin identidad del reportante."""
from apps.publicaciones.models import ReportePublicacion
from .models import ReporteMensaje, ReportePerfil


def preparar_resumenes(infracciones):
    grupos = {"publicacion": [], "mensaje": [], "perfil": []}
    for infraccion in infracciones:
        if infraccion.tipo in grupos:
            grupos[infraccion.tipo].append(infraccion.reporte_origen_id)

    reportes = {
        "publicacion": ReportePublicacion.objects.filter(pk__in=grupos["publicacion"]).only(
            "id", "publicacion_id", "motivo", "evidencia"
        ).in_bulk(),
        "mensaje": ReporteMensaje.objects.filter(pk__in=grupos["mensaje"]).select_related(
            "mensaje"
        ).only("id", "motivo", "mensaje__fecha_envio", "mensaje__id").in_bulk(),
        "perfil": ReportePerfil.objects.filter(pk__in=grupos["perfil"]).only(
            "id", "motivo"
        ).in_bulk(),
    }
    for infraccion in infracciones:
        reporte = reportes.get(infraccion.tipo, {}).get(infraccion.reporte_origen_id)
        resumen = {
            "referencia": f"{infraccion.get_tipo_display()} #{infraccion.objeto_id}",
            "categoria": "",
            "fecha_mensaje": None,
        }
        if reporte:
            resumen["categoria"] = reporte.get_motivo_display()
            if infraccion.tipo == "publicacion":
                evidencia = reporte.evidencia or {}
                nombre = evidencia.get("nombre")
                if nombre:
                    resumen["referencia"] = f"Publicación de {nombre}"
            elif infraccion.tipo == "perfil":
                resumen["referencia"] = "Tu perfil"
            elif infraccion.tipo == "mensaje":
                resumen["referencia"] = "Un mensaje enviado por ti"
                resumen["fecha_mensaje"] = reporte.mensaje.fecha_envio
        infraccion.resumen_publico = resumen
    return infracciones
