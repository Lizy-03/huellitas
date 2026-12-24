from django import forms


class ModeracionForm(forms.Form):

    accion = forms.ChoiceField(
        choices=[
            ("aprobar", "Aprobar"),
            ("rechazar", "Rechazar"),
        ]
    )

    motivo = forms.CharField(
        label="Motivo del rechazo",
        max_length=500,
        required=False,
        widget=forms.Textarea(attrs={
            "rows": 4
        })
    )

    def clean(self):

        datos = super().clean()

        if (
            datos.get("accion") == "rechazar"
            and not datos.get("motivo")
        ):

            self.add_error(
                "motivo",
                "Debes indicar el motivo del rechazo."
            )

        return datos

from .models import ReporteMensaje, ReportePerfil, Infraccion


from .imagenes import ImagenPrivadaField


class ReporteElementoForm(forms.Form):
    evidencia1 = ImagenPrivadaField(label="Evidencia adicional 1 (opcional)")
    evidencia2 = ImagenPrivadaField(label="Evidencia adicional 2 (opcional)")

    motivo = forms.ChoiceField(label="Motivo del reporte", choices=())
    detalle = forms.CharField(
        label="Información adicional (opcional)",
        required=False,
        max_length=500,
        widget=forms.Textarea(attrs={
            "rows": 4,
            "maxlength": 500,
            "placeholder": "Describe lo ocurrido sin incluir datos personales innecesarios."
        })
    )

    def __init__(self, *args, motivos, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["motivo"].choices = [
            ("", "Selecciona un motivo"), *motivos
        ]

    def clean(self):
        datos = super().clean()
        if datos.get("motivo") == "otro" and not datos.get("detalle"):
            self.add_error("detalle", "Describe el motivo de tu reporte.")
        return datos


class ReporteMensajeForm(ReporteElementoForm):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, motivos=ReporteMensaje.Motivo.choices, **kwargs)


class ReportePerfilForm(ReporteElementoForm):

    version = forms.CharField(widget=forms.HiddenInput(), max_length=64)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, motivos=ReportePerfil.Motivo.choices, **kwargs)


DECISIONES_PUBLICACION = {
    "confirmar": "Confirmar sin retirar",
    "confirmar_corregir": "Confirmar y solicitar corrección",
    "confirmar_retirar": "Confirmar y retirar",
}


class RevisionReporteForm(forms.Form):

    anterior = forms.ModelChoiceField(
        queryset=Infraccion.objects.none(),
        required=False,
        label="Vincular a una infracción existente del mismo hecho (opcional)",
        empty_label="No vincular: evaluar como hecho nuevo"
    )

    def __init__(self, *args, usuario_id=None, tipo=None, **kwargs):
        super().__init__(*args, **kwargs)
        if tipo == "publicacion":
            self.fields["accion"].choices = [
                ("", "Selecciona una decisión"),
                *DECISIONES_PUBLICACION.items(),
                ("desestimar", "Desestimar reporte"),
            ]
        self.fields["anterior"].queryset = Infraccion.objects.filter(usuario_id=usuario_id) if usuario_id else Infraccion.objects.none()
        self.fields["anterior"].label_from_instance = lambda i: (
            f"INF-{i.pk:04d} · Reporte de {i.get_tipo_display().lower()} #{i.reporte_origen_id} · {i.motivo[:60]}"
        )

    accion = forms.ChoiceField(
        label="Decisión",
        choices=[
            ("", "Selecciona una decisión"),
            ("confirmar", "Confirmar infracción"),
            ("desestimar", "Desestimar reporte"),
        ]
    )

    motivo = forms.CharField(
        label="Motivo de la decisión",
        max_length=500,
        widget=forms.Textarea(attrs={
            "rows": 4,
            "maxlength": 500,
            "placeholder": "Explica qué conducta se comprobó y qué norma incumple. No incluyas datos del reportante."
        })
    )
