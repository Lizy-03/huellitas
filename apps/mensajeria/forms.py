from django import forms
from apps.administracion.imagenes import ImagenPrivadaField


class MensajeForm(forms.Form):

    imagen = ImagenPrivadaField(label="Adjuntar imagen")

    texto = forms.CharField(
        label="Mensaje",
        required=False,
        max_length=2000,
        strip=True,
        widget=forms.Textarea(attrs={
            "rows": 3,
            "maxlength": 2000,
            "placeholder": "Escribe un mensaje...",
            "aria-label": "Escribe un mensaje"
        }),
        error_messages={
            "required": "Escribe un mensaje antes de enviarlo.",
            "max_length": "El mensaje no puede superar los 2000 caracteres."
        }
    )

    def clean(self):
        datos = super().clean()
        if not datos.get("texto") and not datos.get("imagen") and not self.errors:
            self.add_error("texto", "Escribe un mensaje o adjunta una imagen.")
        return datos
