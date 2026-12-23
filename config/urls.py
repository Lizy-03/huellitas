from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

from apps.cuentas.perfil import foto_publica_produccion

urlpatterns = [
    path("admin/", admin.site.urls),
    path("cuentas/", include("apps.cuentas.urls")),
    path("", include("apps.principal.urls")),
    path("publicaciones/",include("apps.publicaciones.urls")),
    path("administracion/",include("apps.administracion.urls")),
    path("mensajes/", include("apps.mensajeria.urls")),
]

if settings.DEBUG:
    urlpatterns += static(
        settings.MEDIA_URL + "perfiles/",
        document_root=settings.MEDIA_ROOT / "perfiles"
    )

if settings.DEBUG:

    urlpatterns = [
        path(
            "media/perfiles/<str:nombre>",
            foto_publica_produccion,
            name="foto_perfil_local"
        ),
        *urlpatterns
    ]

# Huellitas: páginas de error
handler400 = "apps.principal.errores.error_400"
handler403 = "apps.principal.errores.error_403"
handler404 = "apps.principal.errores.error_404"
handler500 = "apps.principal.errores.error_500"
