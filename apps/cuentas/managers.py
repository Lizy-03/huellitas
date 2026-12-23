
from django.contrib.auth.models import BaseUserManager


class UsuarioManager(BaseUserManager):
    use_in_migrations = True

    def _crear_usuario(self, email, password, **extra_fields):
        if not email:
            raise ValueError("El correo electrónico es obligatorio.")

        email = self.normalize_email(email.strip()).lower()

        usuario = self.model(email=email, **extra_fields)
        usuario.set_password(password)
        usuario.save(using=self._db)

        return usuario

    def create_user(self, email, password=None, **extra_fields):
        extra_fields["is_staff"] = False
        extra_fields["is_superuser"] = False
        extra_fields["rol"] = "usuario"

        return self._crear_usuario(
            email, password, **extra_fields
        )

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields["is_staff"] = True
        extra_fields["is_superuser"] = True
        extra_fields["is_active"] = True
        extra_fields["rol"] = "administrador"
        extra_fields["correo_verificado"] = True

        return self._crear_usuario(
            email, password, **extra_fields
        )

    def get_by_natural_key(self, email):
        return self.get(email__iexact=email.strip())
