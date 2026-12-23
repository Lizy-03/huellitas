from io import BytesIO
from PIL import Image, ImageOps, UnidentifiedImageError
from django import forms
from django.core.exceptions import ValidationError
from django.http import HttpResponse

MAX_BYTES = 5 * 1024 * 1024
MAX_PIXELES = 24000000


def normalizar_imagen(archivo):
    if not archivo:
        return None
    try:
        if getattr(archivo, "size", 0) > MAX_BYTES:
            raise ValidationError("La imagen no puede superar 5 MB.")
        archivo.seek(0)
        contenido = archivo.read(MAX_BYTES + 1)
        if len(contenido) > MAX_BYTES:
            raise ValidationError("La imagen no puede superar 5 MB.")
        with Image.open(BytesIO(contenido)) as imagen:
            if imagen.format not in ("JPEG", "PNG", "WEBP"):
                raise ValidationError("Usa una imagen JPG, PNG o WEBP.")
            if imagen.width * imagen.height > MAX_PIXELES:
                raise ValidationError("La resolución de la imagen es demasiado grande.")
            imagen = ImageOps.exif_transpose(imagen)
            imagen.thumbnail((1800, 1800))
            if imagen.mode in ("RGBA", "LA") or "transparency" in imagen.info:
                rgba = imagen.convert("RGBA")
                fondo = Image.new("RGB", rgba.size, "white")
                fondo.paste(rgba, mask=rgba.getchannel("A"))
                imagen = fondo
            else:
                imagen = imagen.convert("RGB")
            salida = BytesIO()
            imagen.save(salida, "JPEG", quality=88, optimize=True)
            return salida.getvalue()
    except (OSError, ValueError, UnidentifiedImageError, Image.DecompressionBombError):
        raise ValidationError("No se pudo leer la imagen. Selecciona una imagen válida.")


class ImagenPrivadaField(forms.FileField):
    def __init__(self, **kwargs):
        kwargs.setdefault("required", False)
        kwargs.setdefault(
            "widget",
            forms.ClearableFileInput(attrs={"accept": "image/jpeg,image/png,image/webp"})
        )
        super().__init__(**kwargs)

    def clean(self, data, initial=None):
        archivo = super().clean(data, initial)
        return normalizar_imagen(archivo) if archivo else None


def respuesta_imagen(contenido):
    respuesta = HttpResponse(bytes(contenido), content_type="image/jpeg")
    respuesta["Cache-Control"] = "private, no-store"
    respuesta["X-Content-Type-Options"] = "nosniff"
    respuesta["Content-Disposition"] = 'inline; filename="imagen.jpg"'
    return respuesta
