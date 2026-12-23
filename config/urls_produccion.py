from django.urls import path
from config.urls import urlpatterns as rutas
from apps.principal import errores
from apps.cuentas.perfil import foto_publica_produccion

urlpatterns = [
    path("media/perfiles/<str:nombre>", foto_publica_produccion, name="foto_publica_produccion"),
    *rutas,
]
handler400 = errores.error_400
handler403 = errores.error_403
handler404 = errores.error_404
handler500 = errores.error_500
