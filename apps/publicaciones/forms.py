from io import BytesIO
from uuid import uuid4

from PIL import Image, ImageOps

from django import forms
from django.core.files.base import ContentFile
from django.utils import timezone

from .models import Publicacion, SolicitudAdopcion, ReportePublicacion


class PublicacionForm(forms.ModelForm):

    foto1 = forms.ImageField(
        label="Fotografía 1",
        required=True
    )

    foto2 = forms.ImageField(
        label="Fotografía 2",
        required=False
    )

    foto3 = forms.ImageField(
        label="Fotografía 3",
        required=False
    )

    foto_principal = forms.ChoiceField(
        label="Fotografía principal",
        choices=[
            ("1", "Fotografía 1"),
            ("2", "Fotografía 2"),
            ("3", "Fotografía 3"),
        ],
        initial="1"
    )

    class Meta:
        model = Publicacion

        fields = [
            "categoria",
            "nombre_mascota",
            "especie",
            "sexo",
            "edad_meses",
            "tamano",
            "ubicacion",
            "descripcion",
            "vacunada",
            "esterilizada",
            "desparasitada",
            "fecha_evento",
            "caracteristicas",
        ]

        labels = {
            "categoria": "Tipo de publicación",
            "nombre_mascota": "Nombre de la mascota",
            "especie": "Especie",
            "sexo": "Sexo",
            "edad_meses": "Edad aproximada en meses",
            "tamano": "Tamaño",
            "ubicacion": "Barrio, sector o referencia",
            "descripcion": "Descripción (opcional)",
            "vacunada": "¿Está vacunada?",
            "esterilizada": "¿Está esterilizada?",
            "desparasitada": "¿Está desparasitada?",
            "fecha_evento": "Fecha de pérdida o hallazgo",
            "caracteristicas": "Características distintivas (opcional)",
        }

        widgets = {
            "categoria": forms.RadioSelect(),

            "descripcion": forms.Textarea(attrs={
                "rows": 4,
                "maxlength": 1500
            }),

            "caracteristicas": forms.Textarea(attrs={
                "rows": 3,
                "maxlength": 500
            }),

            "fecha_evento": forms.DateInput(
                format="%Y-%m-%d",
                attrs={"type": "date"}
            ),

            "ubicacion": forms.TextInput(attrs={
                "placeholder": "Ej. Barrio La Joya"
            }),

            "edad_meses": forms.NumberInput(attrs={
                "min": 0,
                "placeholder": "Opcional"
            })
        }

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)
        
        self.fields["descripcion"].required = False
        self.fields["caracteristicas"].required = False

        self.fields["categoria"].initial = "adopcion"
        self.fields["categoria"].choices = Publicacion.Categoria.choices

        self.fields["especie"].choices = [
            ("", "Selecciona una especie"),
            *Publicacion.Especie.choices
        ]

        self.fields["fecha_evento"].widget.attrs["max"] = (
            timezone.localdate().isoformat()
        )

        for nombre in (
            "vacunada",
            "esterilizada",
            "desparasitada",
        ):
            self.fields[nombre].required = False

        for nombre in ("foto1", "foto2", "foto3"):
            self.fields[nombre].widget.attrs.update({
                "accept": "image/jpeg,image/png,image/webp"
            })

    def procesar_foto(self, foto):

        if not foto:
            return None

        if foto.size > 5 * 1024 * 1024:

            raise forms.ValidationError(
                "La fotografía no puede superar los 5 MB."
            )

        try:

            foto.seek(0)

            with Image.open(foto) as imagen:

                if imagen.format not in ("JPEG", "PNG", "WEBP"):

                    raise forms.ValidationError(
                        "Selecciona una imagen JPG, PNG o WEBP."
                    )

                if imagen.width * imagen.height > 24000000:

                    raise forms.ValidationError(
                        "La resolución de la imagen es demasiado grande."
                    )

                imagen = ImageOps.exif_transpose(imagen)

                imagen.thumbnail((1600, 1600))

                imagen = imagen.convert("RGB")

                archivo = BytesIO()

                imagen.save(
                    archivo,
                    format="JPEG",
                    quality=88,
                    optimize=True
                )

        except (OSError, ValueError, Image.DecompressionBombError):

            raise forms.ValidationError(
                "No se pudo procesar la fotografía."
            )

        return ContentFile(
            archivo.getvalue(),
            name=f"{uuid4().hex}.jpg"
        )

    def clean_foto1(self):
        return self.procesar_foto(
            self.cleaned_data.get("foto1")
        )

    def clean_foto2(self):
        return self.procesar_foto(
            self.cleaned_data.get("foto2")
        )

    def clean_foto3(self):
        return self.procesar_foto(
            self.cleaned_data.get("foto3")
        )

    def clean(self):

        datos = super().clean()

        categoria = datos.get("categoria")

        salud = [
            "vacunada",
            "esterilizada",
            "desparasitada"
        ]

        if categoria == Publicacion.Categoria.ADOPCION:

            datos["fecha_evento"] = None
            datos["caracteristicas"] = ""

            for campo in salud:

                if not datos.get(campo):

                    datos[campo] = "desconocido"

        elif categoria in (
            Publicacion.Categoria.PERDIDA,
            Publicacion.Categoria.ENCONTRADA
        ):

            for campo in salud:

                datos[campo] = "desconocido"

            fecha = datos.get("fecha_evento")

            if not fecha:

                self.add_error(
                    "fecha_evento",
                    "Indica la fecha de pérdida o hallazgo."
                )

            elif fecha > timezone.localdate():

                self.add_error(
                    "fecha_evento",
                    "La fecha no puede ser futura."
                )

        principal = datos.get("foto_principal")

        if principal and not self.foto_disponible(datos, principal):

            self.add_error(
                "foto_principal",
                "Selecciona una fotografía disponible."
            )

        return datos

    def foto_disponible(self, datos, numero):

        return bool(datos.get(f"foto{numero}"))

class EditarPublicacionForm(PublicacionForm):

    quitar1 = forms.ChoiceField(
        choices=[("0", "Conservar"), ("1", "Quitar")],
        required=False,
        widget=forms.HiddenInput(),
        initial="0"
    )

    quitar2 = forms.ChoiceField(
        choices=[("0", "Conservar"), ("1", "Quitar")],
        required=False,
        widget=forms.HiddenInput(),
        initial="0"
    )

    quitar3 = forms.ChoiceField(
        choices=[("0", "Conservar"), ("1", "Quitar")],
        required=False,
        widget=forms.HiddenInput(),
        initial="0"
    )

    version = forms.CharField(
        widget=forms.HiddenInput()
    )

    def __init__(self, *args, fotografias=None, **kwargs):

        super().__init__(*args, **kwargs)

        self.fotos_actuales = {
            str(foto.orden): foto
            for foto in (fotografias or [])
        }

        self.fields["foto1"].required = False

        self.fields["categoria"].disabled = True

        self.initial["categoria"] = self.instance.categoria

        self.initial["foto_principal"] = "1"

        self.initial["version"] = (
            self.instance.fecha_actualizacion.isoformat()
        )

    def foto_disponible(self, datos, numero):

        if datos.get(f"foto{numero}"):
            return True

        return (
            numero in self.fotos_actuales
            and datos.get(f"quitar{numero}") != "1"
        )

    def clean(self):

        datos = super().clean()

        if not any(
            self.foto_disponible(datos, numero)
            for numero in ("1", "2", "3")
        ):

            self.add_error(
                None,
                "La publicación debe conservar al menos una fotografía."
            )

        return datos

    def fotos_resultantes(self):

        fotos = []

        for numero in ("1", "2", "3"):

            nueva = self.cleaned_data.get(f"foto{numero}")

            existente = self.fotos_actuales.get(numero)

            quitar = (
                self.cleaned_data.get(f"quitar{numero}") == "1"
            )

            if nueva:

                fotos.append((numero, None, nueva))

            elif existente and not quitar:

                fotos.append((numero, existente, None))

        principal = self.cleaned_data["foto_principal"]

        fotos.sort(
            key=lambda elemento: elemento[0] != principal
        )

        return fotos


def preparar_campos_fotos(form):

    campos = []

    fotos_actuales = getattr(
        form,
        "fotos_actuales",
        {}
    )

    for numero in ("1", "2", "3"):

        nombre_quitar = f"quitar{numero}"

        quitar = (
            form[nombre_quitar]
            if nombre_quitar in form.fields
            else None
        )

        retirada = (
            quitar is not None and quitar.value() == "1"
        )

        campos.append({
            "campo": form[f"foto{numero}"],
            "existente": fotos_actuales.get(numero),
            "quitar": quitar,
            "retirada": retirada
        })

    return campos

class SolicitudAdopcionForm(forms.ModelForm):

    tiene_mascotas = forms.TypedChoiceField(
        label="¿Tienes otras mascotas actualmente?",
        choices=[
            ("si", "Sí"),
            ("no", "No")
        ],
        coerce=lambda valor: valor == "si",
        widget=forms.RadioSelect(),
        required=True
    )

    compromiso = forms.BooleanField(
        label=(
            "Me comprometo a proporcionar a la mascota "
            "los cuidados y la atención que necesita."
        ),
        required=True
    )

    class Meta:

        model = SolicitudAdopcion

        fields = [
            "motivo",
            "tiene_mascotas",
            "compromiso"
        ]

        labels = {
            "motivo": "¿Por qué deseas adoptar a esta mascota?"
        }

        widgets = {
            "motivo": forms.Textarea(attrs={
                "rows": 5,
                "maxlength": 1000
            })
        }

from apps.administracion.imagenes import ImagenPrivadaField


class ReportePublicacionForm(forms.ModelForm):

    version = forms.CharField(widget=forms.HiddenInput, max_length=64)
    evidencia1 = ImagenPrivadaField(label="Evidencia adicional 1 (opcional)")
    evidencia2 = ImagenPrivadaField(label="Evidencia adicional 2 (opcional)")

    motivo = forms.ChoiceField(
        label="Motivo del reporte",
        choices=[("", "Selecciona un motivo"), *ReportePublicacion.Motivo.choices]
    )

    class Meta:
        model = ReportePublicacion
        fields = ["motivo", "detalle"]
        labels = {"detalle": "Información adicional (opcional)"}
        widgets = {
            "detalle": forms.Textarea(attrs={
                "rows": 4,
                "maxlength": 500,
                "placeholder": "Describe lo ocurrido sin incluir datos personales."
            })
        }

    def clean(self):
        datos = super().clean()

        if datos.get("motivo") in (
            ReportePublicacion.Motivo.OTRO,
            ReportePublicacion.Motivo.SEGURIDAD
        ) and not datos.get("detalle"):
            self.add_error("detalle", "Describe el motivo de tu reporte.")

        return datos
