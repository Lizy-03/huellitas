
import unicodedata

from django.core.exceptions import ValidationError


class ComplejidadPasswordValidator:

    def validate(self, password, user=None):
        errores = []

        if len(password) > 128:
            errores.append(
                "La contraseña no puede superar los 128 caracteres."
            )

        if not any(c.isupper() for c in password):
            errores.append(
                "Debe contener al menos una letra mayúscula."
            )

        if not any(c.islower() for c in password):
            errores.append(
                "Debe contener al menos una letra minúscula."
            )

        if not any(c.isdecimal() for c in password):
            errores.append(
                "Debe contener al menos un número."
            )

        if not any(
            unicodedata.category(c)[0] in ("P", "S")
            for c in password
        ):
            errores.append(
                "Debe contener al menos un carácter especial."
            )

        if errores:
            raise ValidationError(errores)

    def get_help_text(self):
        return (
            "La contraseña debe contener entre 8 y 128 caracteres, "
            "incluyendo al menos una mayúscula, una minúscula, "
            "un número y un carácter especial."
        )
