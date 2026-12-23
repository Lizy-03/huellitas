from django import forms
from io import BytesIO
from uuid import uuid4
from PIL import Image, ImageOps

from django.contrib.auth.forms import (
    BaseUserCreationForm,
    AuthenticationForm,
)

from django.core.files.base import ContentFile
from django.core.files.uploadedfile import UploadedFile

from django.utils import timezone

from .models import Usuario



class RegistroForm(BaseUserCreationForm):

    terminos = forms.BooleanField(
    label="Acepto los términos y condiciones.",
    required=True
    )

    privacidad = forms.BooleanField(label="He leído la política de privacidad.", required=True)

    class Meta:
        model = Usuario
        fields = (
            "first_name",
            "last_name",
            "email",
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["password1"].label = "Contraseña"
        self.fields["password2"].label = "Confirmar contraseña"

        self.fields["first_name"].widget.attrs.update({
            "autocomplete": "given-name"
        })

        self.fields["last_name"].widget.attrs.update({
            "autocomplete": "family-name"
        })

        self.fields["email"].widget.attrs.update({
            "autocomplete": "email"
        })

        self.fields["password1"].help_text = ""
        self.fields["password2"].help_text = ""

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()

        if Usuario.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                "Ya existe una cuenta con este correo."
            )

        return email

    def save(self, commit=True):
        usuario = super().save(commit=False)

        usuario.rol = Usuario.Rol.USUARIO
        usuario.correo_verificado = False
        from .documentos import VERSION_DOCUMENTOS
        usuario.fecha_aceptacion_terminos = timezone.now()
        usuario.fecha_lectura_privacidad = usuario.fecha_aceptacion_terminos
        usuario.version_terminos = VERSION_DOCUMENTOS
        usuario.version_privacidad = VERSION_DOCUMENTOS

        if commit:
            usuario.save()

        return usuario


class InicioSesionForm(AuthenticationForm):

    username = forms.EmailField(
        label="Correo electrónico",
        max_length=254,
        widget=forms.EmailInput(attrs={
            "autocomplete": "username",
            "autofocus": True,
        })
    )

    password = forms.CharField(
        label="Contraseña",
        strip=False,
        widget=forms.PasswordInput(attrs={
            "autocomplete": "current-password"
        })
    )

class PerfilForm(forms.ModelForm):

    class Meta:
        model = Usuario

        fields = (
            "foto_perfil",
            "first_name",
            "last_name",
            "ubicacion",
            "sobre_mi",
        )

        labels = {
            "foto_perfil": "Fotografía de perfil",
            "first_name": "Nombres",
            "last_name": "Apellidos",
            "ubicacion": "Ubicación",
            "sobre_mi": "Sobre mí",
        }

        widgets = {
            "foto_perfil": forms.ClearableFileInput(attrs={
                "accept": "image/jpeg,image/png,image/webp"
            }),

            "ubicacion": forms.TextInput(attrs={
                "placeholder": "Ej. Puerto Maldonado"
            }),

            "sobre_mi": forms.Textarea(attrs={
                "rows": 4,
                "placeholder": "Cuéntanos un poco sobre ti...",
                "maxlength": 500
            }),
        }

        help_texts = {
            "foto_perfil": "JPG, PNG o WEBP. Máximo 5 MB.",
            "ubicacion": "Indica una ubicación general, no tu dirección exacta.",
            "sobre_mi": "Máximo 500 caracteres.",
        }

    def clean_foto_perfil(self):

        foto = self.cleaned_data.get("foto_perfil")

        if not isinstance(foto, UploadedFile):
            return foto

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

                imagen.thumbnail((600, 600))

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
                "No se pudo procesar la imagen."
            )

        return ContentFile(
            archivo.getvalue(),
            name=f"{uuid4().hex}.jpg"
        )

class CambioCorreoForm(forms.Form):

    nuevo_correo = forms.EmailField(
        label="Nuevo correo electrónico",
        max_length=254
    )

    password = forms.CharField(
        label="Contraseña actual",
        strip=False,
        widget=forms.PasswordInput(attrs={
            "autocomplete": "current-password"
        })
    )

    def __init__(self, usuario, *args, **kwargs):
        self.usuario = usuario
        super().__init__(*args, **kwargs)

    def clean_nuevo_correo(self):

        correo = self.cleaned_data["nuevo_correo"].strip().lower()

        if correo == self.usuario.email.lower():
            raise forms.ValidationError(
                "Introduce un correo diferente al actual."
            )

        if Usuario.objects.filter(email__iexact=correo).exists():
            raise forms.ValidationError(
                "No se puede utilizar este correo electrónico."
            )

        return correo

    def clean_password(self):

        password = self.cleaned_data["password"]

        if not self.usuario.check_password(password):
            raise forms.ValidationError(
                "La contraseña actual es incorrecta."
            )

        return password

class EliminacionCuentaForm(forms.Form):

    password = forms.CharField(
        label="Contraseña actual",
        strip=False,
        widget=forms.PasswordInput(attrs={
            "autocomplete": "current-password"
        })
    )

    confirmar = forms.BooleanField(
        label="Confirmo que deseo solicitar la eliminación de mi cuenta.",
        required=True
    )

    def __init__(self, usuario, *args, **kwargs):
        self.usuario = usuario
        super().__init__(*args, **kwargs)

    def clean_password(self):

        password = self.cleaned_data["password"]

        if not self.usuario.check_password(password):
            raise forms.ValidationError(
                "La contraseña actual es incorrecta."
            )

        return password
