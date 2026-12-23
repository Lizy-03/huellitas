"""Configuración opcional de producción; no sustituye settings.py local."""
from .settings import *
from pathlib import Path
from urllib.parse import urlsplit, unquote, parse_qs
import os
from django.core.exceptions import ImproperlyConfigured


def requerido(nombre):
    valor = os.environ.get(nombre,"").strip()
    if not valor:
        raise ImproperlyConfigured(f"Falta configurar {nombre}.")
    return valor

DEBUG = False
SECRET_KEY = requerido("DJANGO_SECRET_KEY")
if len(SECRET_KEY)<50:
    raise ImproperlyConfigured("DJANGO_SECRET_KEY debe ser una clave aleatoria de al menos 50 caracteres.")
ALLOWED_HOSTS = [v.strip() for v in requerido("DJANGO_ALLOWED_HOSTS").split(",") if v.strip()]
if "*" in ALLOWED_HOSTS or any("://" in h or "/" in h for h in ALLOWED_HOSTS):
    raise ImproperlyConfigured("Usa únicamente nombres de host explícitos.")
CSRF_TRUSTED_ORIGINS = ["https://"+h for h in ALLOWED_HOSTS]
url=urlsplit(requerido("DATABASE_URL"))
if url.scheme not in ("postgres","postgresql") or not url.hostname or not url.path.strip("/"):
    raise ImproperlyConfigured("DATABASE_URL debe corresponder a PostgreSQL.")
DATABASES={"default":{
    "ENGINE":"django.db.backends.postgresql",
    "NAME":unquote(url.path.lstrip("/")),
    "USER":unquote(url.username or ""),
    "PASSWORD":unquote(url.password or ""),
    "HOST":url.hostname,
    "PORT":url.port or 5432,
    "CONN_MAX_AGE":60,
    "OPTIONS":{"sslmode":parse_qs(url.query).get("sslmode",["require"])[0]},
}}
SECURE_SSL_REDIRECT=True
SESSION_COOKIE_SECURE=True
CSRF_COOKIE_SECURE=True
SECURE_HSTS_SECONDS=86400
SECURE_HSTS_INCLUDE_SUBDOMAINS=False
SECURE_HSTS_PRELOAD=False
SECURE_CONTENT_TYPE_NOSNIFF=True
SECURE_REFERRER_POLICY="same-origin"
X_FRAME_OPTIONS="DENY"
if os.environ.get("TRUST_PROXY_HTTPS")=="1":
    # Solo activar si el proveedor elimina y establece este encabezado.
    SECURE_PROXY_SSL_HEADER=("HTTP_X_FORWARDED_PROTO","https")
MIDDLEWARE=list(MIDDLEWARE)
restriccion="apps.administracion.middleware.RestriccionCuentaMiddleware"
if restriccion not in MIDDLEWARE:
    MIDDLEWARE.insert(MIDDLEWARE.index("django.contrib.auth.middleware.AuthenticationMiddleware")+1,restriccion)
whitenoise="whitenoise.middleware.WhiteNoiseMiddleware"
if whitenoise not in MIDDLEWARE:
    MIDDLEWARE.insert(MIDDLEWARE.index("django.middleware.security.SecurityMiddleware")+1,whitenoise)
STATIC_URL="/static/"
STATIC_ROOT=Path(BASE_DIR)/"staticfiles"
MEDIA_URL="/media/"
MEDIA_ROOT=Path(requerido("DJANGO_MEDIA_ROOT"))
ROOT_URLCONF="config.urls_produccion"
STORAGES={
    "default":{"BACKEND":"django.core.files.storage.FileSystemStorage"},
    "staticfiles":{"BACKEND":"whitenoise.storage.CompressedStaticFilesStorage"},
}
EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST=requerido("EMAIL_HOST")
EMAIL_PORT=int(os.environ.get("EMAIL_PORT","587"))
EMAIL_HOST_USER=requerido("EMAIL_HOST_USER")
EMAIL_HOST_PASSWORD=requerido("EMAIL_HOST_PASSWORD")
EMAIL_USE_SSL=os.environ.get("EMAIL_USE_SSL")=="1"
EMAIL_USE_TLS=not EMAIL_USE_SSL
DEFAULT_FROM_EMAIL=requerido("DEFAULT_FROM_EMAIL")
EMAIL_TIMEOUT=15
CSRF_FAILURE_VIEW="apps.principal.errores.error_csrf"
