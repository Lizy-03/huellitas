import hashlib
import json

from django.core.exceptions import ValidationError
from .imagenes import normalizar_imagen
from .models import ImagenEvidencia


def datos_publicacion(publicacion):
    # No se usa la fecha de edición como identidad: un guardado sin cambios
    # no debe convertir el mismo contenido en otro hecho.
    fotos = list(publicacion.fotografias.all())
    datos = {
        "nombre": str(publicacion),
        "autor": publicacion.autor.get_full_name(),
        "categoria": publicacion.get_categoria_display(),
        "especie": publicacion.get_especie_display(),
        "sexo": publicacion.get_sexo_display(),
        "edad": publicacion.edad_legible,
        "tamano": publicacion.get_tamano_display(),
        "ubicacion": publicacion.ubicacion,
        "descripcion": publicacion.descripcion,
        "caracteristicas": publicacion.caracteristicas,
        "estado_caso": publicacion.get_estado_caso_display(),
        "estado_moderacion": publicacion.get_estado_moderacion_display(),
        "fecha_evento": publicacion.fecha_evento.isoformat() if publicacion.fecha_evento else "",
        "vacunada": publicacion.get_vacunada_display(),
        "esterilizada": publicacion.get_esterilizada_display(),
        "desparasitada": publicacion.get_desparasitada_display(),
    }
    identidad = {k: v for k, v in datos.items() if k not in ("autor", "estado_moderacion", "estado_caso")}
    identidad["fotos"] = [f.imagen.name for f in fotos]
    version = hashlib.sha256(json.dumps(identidad, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
    datos["cantidad_fotos"] = len(fotos)
    return datos, version, fotos


def guardar_originales(tipo, reporte_id, archivos):
    for orden, archivo in enumerate(archivos, 1):
        if not archivo or not archivo.name:
            continue
        try:
            with archivo.open("rb") as origen:
                contenido = normalizar_imagen(origen)
        except (OSError, ValidationError):
            # La falta queda visible en revisión; nunca se inventa una imagen.
            continue
        if contenido:
            ImagenEvidencia.objects.create(
                tipo=tipo,
                reporte_id=reporte_id,
                clase="original",
                orden=orden,
                contenido=contenido
            )


def guardar_adjuntas(tipo, reporte_id, datos):
    for orden in (1, 2):
        contenido = datos.get(f"evidencia{orden}")
        if contenido:
            ImagenEvidencia.objects.create(
                tipo=tipo,
                reporte_id=reporte_id,
                clase="adjunta",
                orden=orden,
                contenido=contenido
            )
