from django import template
from django.urls import reverse

from apps.principal.navegacion import enlace_desde_actual, conservar_origen, origen

register = template.Library()


@register.simple_tag(takes_context=True)
def enlace_desde(context, nombre, *args, **kwargs):
    ruta = reverse(nombre, args=args or None, kwargs=kwargs or None)
    return enlace_desde_actual(context["request"], ruta)


@register.simple_tag(takes_context=True)
def ruta_desde(context, ruta):
    return enlace_desde_actual(context["request"], ruta)


@register.simple_tag(takes_context=True)
def mantener_origen(context, ruta):
    return conservar_origen(context["request"], ruta)


@register.simple_tag(takes_context=True)
def retorno_contextual(context, destino, texto, fijo=False):
    datos = None if fijo else origen(context["request"])
    return datos or {"url": destino, "texto": texto}
