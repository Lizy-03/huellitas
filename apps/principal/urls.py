from django.urls import path
from . import views

app_name = "principal"

urlpatterns = [
    path("terminos/", views.terminos, name="terminos"),
    path("privacidad/", views.privacidad, name="privacidad"),
    path("", views.inicio, name="inicio"),
    path("nosotros/", views.nosotros, name="nosotros"),
]
