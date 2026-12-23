from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import F, Value, CharField
from django.db.models.functions import Coalesce
from django.http import JsonResponse
from django.shortcuts import render, redirect
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from apps.administracion.models import Sancion
from apps.administracion.resumen_sanciones import preparar_resumenes
from .models import AvisoCuenta


def avisar(usuario_id, tipo, objeto_id, titulo, texto):
    return AvisoCuenta.objects.create(
        usuario_id=usuario_id,
        tipo=tipo,
        objeto_id=objeto_id,
        titulo=titulo,
        texto=texto
    )


@never_cache
@login_required
@require_GET
def listado(request):
    generales = AvisoCuenta.objects.filter(usuario=request.user)
    sanciones = Sancion.objects.filter(usuario=request.user)
    # Una sola entrada por sanción, con su propio estado de lectura.
    # No se crean copias de las sanciones en AvisoCuenta.
    a = generales.order_by().annotate(
        clase_evento=Value("aviso", output_field=CharField()),
        id_evento=F("pk"), fecha_evento=F("fecha")
    ).values("clase_evento", "id_evento", "fecha_evento")
    b = sanciones.order_by().annotate(
        clase_evento=Value("sancion", output_field=CharField()),
        id_evento=F("pk"), fecha_evento=Coalesce("levantada_en", "inicio")
    ).values("clase_evento", "id_evento", "fecha_evento")
    pagina = Paginator(
        a.union(b, all=True).order_by("-fecha_evento", "clase_evento", "-id_evento"),
        20
    ).get_page(request.GET.get("pagina"))
    filas = list(pagina.object_list)
    avisos_pagina = generales.in_bulk([f["id_evento"] for f in filas if f["clase_evento"] == "aviso"])
    sanciones_pagina = sanciones.select_related("infraccion").in_bulk(
        [f["id_evento"] for f in filas if f["clase_evento"] == "sancion"]
    )
    preparar_resumenes([s.infraccion for s in sanciones_pagina.values()])
    for fila in filas:
        if fila["clase_evento"] == "aviso":
            fila["aviso"] = avisos_pagina.get(fila["id_evento"])
        else:
            fila["sancion"] = sanciones_pagina.get(fila["id_evento"])
    pagina.object_list = filas
    return render(request, "cuentas/notificaciones.html", {"pagina": pagina})


def contar_avisos(usuario):
    return (AvisoCuenta.objects.filter(usuario=usuario, leida__isnull=True).count()
            + Sancion.objects.filter(usuario=usuario, leida_en__isnull=True).count())


def ids_lectura(request, campo="aviso"):
    ids = request.POST.getlist(campo)[:20]
    return [int(valor) for valor in ids if valor.isascii() and valor.isdecimal() and len(valor) <= 18]


@never_cache
@login_required
@require_GET
def contador(request):
    return JsonResponse({"avisos": contar_avisos(request.user)})


@never_cache
@login_required
@require_POST
def marcar(request):
    ahora = timezone.now()
    AvisoCuenta.objects.filter(
        usuario=request.user,
        leida__isnull=True,
        pk__in=ids_lectura(request)
    ).update(leida=ahora)
    Sancion.objects.filter(
        usuario=request.user,
        leida_en__isnull=True,
        pk__in=ids_lectura(request, "sancion")
    ).update(leida_en=ahora)
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return JsonResponse({"ok": True, "avisos": contar_avisos(request.user)})
    return redirect("cuentas:notificaciones")
