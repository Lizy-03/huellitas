"""Limpieza deliberada de la base local de Huellitas antes del despliegue."""

from pathlib import Path
from shutil import move
from tempfile import mkdtemp

from django.conf import settings
from django.apps import apps
from django.contrib.auth import get_user_model
from django.core.files.storage import FileSystemStorage
from django.core.management.base import BaseCommand, CommandError
from django.db import DEFAULT_DB_ALIAS, transaction


# Primero los registros dependientes, después los objetos protegidos.
MODELOS = (
    ("administracion.ImagenEvidencia", "Imágenes de evidencia"),
    ("administracion.VinculoInfraccion", "Vínculos de infracciones"),
    ("administracion.Sancion", "Sanciones"),
    ("administracion.Infraccion", "Infracciones"),
    ("administracion.HistorialAdministrativo", "Historial administrativo"),
    ("administracion.ReporteMensaje", "Reportes de mensajes"),
    ("administracion.ReportePerfil", "Reportes de perfiles"),
    ("publicaciones.ReportePublicacion", "Reportes de publicaciones"),
    ("publicaciones.SolicitudAdopcion", "Solicitudes de adopción"),
    ("publicaciones.PublicacionGuardada", "Publicaciones guardadas"),
    ("mensajeria.ImagenMensaje", "Imágenes de mensajes"),
    ("mensajeria.Mensaje", "Mensajes"),
    ("mensajeria.Conversacion", "Conversaciones"),
    ("publicaciones.Fotografia", "Fotografías de publicaciones"),
    ("publicaciones.Publicacion", "Publicaciones"),
    ("cuentas.AvisoCuenta", "Notificaciones"),
    ("cuentas.TokenCuenta", "Enlaces de verificación y recuperación"),
    ("admin.LogEntry", "Registros del administrador de Django"),
    ("sessions.Session", "Sesiones"),
)


def fotos_para_archivar(usuario, modelo_fotografia):
    """Recorre únicamente los dos directorios de cargas locales de Huellitas."""
    if not settings.MEDIA_ROOT:
        return None, [], "MEDIA_ROOT no está configurado."
    raiz = Path(settings.MEDIA_ROOT).resolve()
    if not raiz.is_dir():
        return raiz, [], None

    campo_perfil = usuario._meta.get_field("foto_perfil")
    campo_foto = modelo_fotografia._meta.get_field("imagen")
    if not all(
        isinstance(campo.storage, FileSystemStorage)
        and Path(campo.storage.location).resolve() == raiz
        for campo in (campo_perfil, campo_foto)
    ):
        return raiz, [], "El almacenamiento de imágenes no es el local esperado."

    conservar = (
        Path(usuario.foto_perfil.path).resolve()
        if usuario.foto_perfil and usuario.foto_perfil.name
        else None
    )
    candidatos = []
    for nombre in ("perfiles", "publicaciones"):
        carpeta = raiz / nombre
        # No seguir enlaces simbólicos ni redirecciones de directorios.
        if carpeta.is_symlink() or carpeta.resolve() != carpeta:
            continue
        if not carpeta.is_dir():
            continue
        # Huellitas guarda las imágenes directamente en cada directorio.
        # No recorrer subdirectorios ni tocar otras carpetas de MEDIA_ROOT.
        for archivo in sorted(carpeta.iterdir()):
            if archivo.is_symlink() or not archivo.is_file():
                continue
            if archivo.resolve() != archivo or archivo.resolve() == conservar:
                continue
            candidatos.append(archivo)
    return raiz, candidatos, None


class Command(BaseCommand):
    help = (
        "Limpia los datos de prueba de Huellitas en la base de desarrollo, "
        "conservando una cuenta de superadministrador activa."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--administrador",
            help="Correo del superadministrador que se conservará, si existe más de uno.",
        )
        parser.add_argument(
            "--solo-ver",
            action="store_true",
            help="Muestra el inventario y termina sin modificar datos ni archivos.",
        )

    def handle(self, *args, **opciones):
        alias = DEFAULT_DB_ALIAS
        configuracion = settings.DATABASES[alias]
        host = str(configuracion.get("HOST") or "").strip().lower()
        if not settings.DEBUG or host not in ("", "localhost", "127.0.0.1", "::1"):
            raise CommandError(
                "Este comando está reservado para el entorno local de desarrollo "
                "(DEBUG=True y base de datos local). No se ejecutará en producción."
            )

        Usuario = get_user_model()
        usuarios = Usuario.objects.using(alias)
        administradores = usuarios.filter(is_superuser=True, is_active=True)
        correo = (opciones.get("administrador") or "").strip()
        if correo:
            administrador = administradores.filter(email__iexact=correo).first()
            if administrador is None:
                raise CommandError("El correo no corresponde a un superadministrador activo.")
        else:
            if administradores.count() != 1 or usuarios.filter(is_superuser=True).count() != 1:
                self.stdout.write("Superadministradores activos:")
                for email in administradores.values_list("email", flat=True):
                    self.stdout.write(f"  {email}")
                raise CommandError(
                    "No existe un único superadministrador. Indica el correo que "
                    'deseas conservar con --administrador "correo@example.com".'
                )
            administrador = administradores.get()

        if not administrador.is_staff:
            raise CommandError("El superadministrador seleccionado no tiene acceso administrativo.")

        tablas = [(apps.get_model(etiqueta), nombre) for etiqueta, nombre in MODELOS]
        # Si el proyecto incorporó otros modelos, detenerse antes de borrar.
        previstos = {modelo for modelo, _ in tablas} | {Usuario}
        nuevos = [
            modelo._meta.label
            for aplicacion in ("administracion", "cuentas", "mensajeria", "publicaciones", "principal")
            for modelo in apps.get_app_config(aplicacion).get_models()
            if modelo not in previstos
        ]
        if nuevos:
            raise CommandError("Hay modelos no contemplados: " + ", ".join(nuevos))

        fotografia = apps.get_model("publicaciones.Fotografia")
        raiz, archivos, aviso = fotos_para_archivar(administrador, fotografia)
        self.stdout.write(f"Base de datos: {configuracion.get('NAME')}")
        self.stdout.write(self.style.SUCCESS(f"Cuenta que se conservará: {administrador.email}"))
        self.stdout.write(f"Otras cuentas que se eliminarán: {usuarios.exclude(pk=administrador.pk).count()}")
        for modelo, nombre in tablas:
            self.stdout.write(f"  {nombre}: {modelo._default_manager.using(alias).count()}")
        self.stdout.write(f"Archivos de imágenes que se archivarán: {len(archivos)}")
        if aviso:
            self.stdout.write(self.style.WARNING(aviso))

        if opciones["solo_ver"]:
            self.stdout.write("Consulta terminada. No se modificó nada.")
            return

        self.stdout.write(self.style.WARNING(
            "\nSe eliminarán todos los registros indicados, incluidos los de prueba de "
            "la cuenta conservada. Sus credenciales, perfil y permisos no se modificarán. "
            "Se cerrarán las sesiones y se invalidarán los enlaces antiguos."
        ))
        try:
            decision = input("Si tienes una copia de seguridad y deseas continuar, escribe LIMPIAR: ")
        except (EOFError, KeyboardInterrupt):
            self.stdout.write("\nOperación cancelada. No se modificó nada.")
            return
        if decision.strip() != "LIMPIAR":
            self.stdout.write("Operación cancelada. No se modificó nada.")
            return

        # Se prepara el destino de las imágenes antes de tocar la base.
        # Es una carpeta hermana del proyecto, no parte del sitio desplegable.
        archivo_media = None
        if archivos:
            try:
                archivo_media = Path(mkdtemp(
                    prefix="Huellitas-fotos-prueba-",
                    dir=Path(settings.BASE_DIR).resolve().parent,
                ))
            except OSError as exc:
                raise CommandError(f"No se pudo preparar el respaldo de imágenes: {exc}") from exc

        try:
            with transaction.atomic(using=alias):
                preservado = usuarios.select_for_update().get(pk=administrador.pk)
                if not (preservado.is_active and preservado.is_superuser and preservado.is_staff):
                    raise CommandError("La cuenta seleccionada dejó de cumplir los requisitos.")
                if preservado.foto_perfil.name != administrador.foto_perfil.name:
                    raise CommandError("La foto del administrador cambió. Vuelve a ejecutar el comando.")
                for modelo, _ in tablas:
                    modelo._default_manager.using(alias).all().delete()
                usuarios.exclude(pk=preservado.pk).delete()

                if usuarios.count() != 1 or not usuarios.filter(pk=preservado.pk).exists():
                    raise CommandError("La comprobación final de cuentas no coincide.")
                for modelo, nombre in tablas:
                    if modelo._default_manager.using(alias).exists():
                        raise CommandError(f"Quedaron registros en {nombre}.")
        except Exception as exc:
            if archivo_media is not None:
                try:
                    archivo_media.rmdir()
                except OSError:
                    pass
            raise CommandError(
                "La limpieza de la base no se completó. La transacción se revirtió; "
                f"no se archivaron imágenes. Razón: {exc}"
            ) from exc

        # Solo después de confirmar la transacción se mueven archivos.
        # No se eliminan del disco: quedan fuera del proyecto por seguridad.
        movidos = 0
        fallos = 0
        if archivo_media is not None:
            for origen in archivos:
                destino = archivo_media / origen.relative_to(raiz)
                try:
                    destino.parent.mkdir(parents=True, exist_ok=True)
                    move(str(origen), str(destino))
                    movidos += 1
                except OSError as exc:
                    fallos += 1
                    self.stderr.write(self.style.WARNING(f"No se archivó {origen.name}: {exc}"))
            self.stdout.write(f"Imágenes archivadas: {movidos}. Respaldo: {archivo_media}")
            if fallos:
                self.stdout.write(self.style.WARNING(
                    f"Quedaron {fallos} archivos sin mover. "
                    "La base de datos sí se limpió; revisa esos archivos antes de desplegar."
                ))

        self.stdout.write(self.style.SUCCESS(
            "Limpieza terminada. Solo se conserva la cuenta seleccionada. "
            "Inicia sesión nuevamente con tus credenciales habituales."
        ))
