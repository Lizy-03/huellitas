from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Exists, OuterRef, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from apps.principal.navegacion import conservar_origen, volver_a
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from .models import Sancion, Infraccion, HistorialAdministrativo
from .sanciones import restricciones_vigentes, contar_revision, limite_infracciones, infracciones_computables
from .resumen_sanciones import preparar_resumenes
from .views import comprobar_administrador
from .gestion_reportes import reportes_de_infraccion


@never_cache
@login_required
@require_GET
def usuarios(request):
    comprobar_administrador(request.user)
    consulta = request.GET.get("q", "").strip()[:150]
    qs = get_user_model().objects.filter(rol="usuario").annotate(
        cantidad_infracciones=Count("infracciones_confirmadas"),
        cantidad_computables=Count("infracciones_confirmadas", filter=Q(
            infracciones_confirmadas__fecha_confirmacion__gt=limite_infracciones(),
            infracciones_confirmadas__fecha_confirmacion__lte=timezone.now()
        )),
        restringida=Exists(restricciones_vigentes().filter(usuario_id=OuterRef("pk"))),
    )
    if consulta:
        qs = qs.filter(Q(first_name__icontains=consulta) | Q(last_name__icontains=consulta) | Q(email__icontains=consulta))
    pagina = Paginator(
        qs.order_by("-restringida", "-cantidad_computables", "first_name", "pk"),
        20
    ).get_page(request.GET.get("pagina"))
    return render(request, "administracion/usuarios.html", {"pagina": pagina, "q": consulta})


@never_cache
@login_required
@require_GET
def detalle_usuario(request, usuario_id):
    comprobar_administrador(request.user)
    usuario = get_object_or_404(get_user_model(), pk=usuario_id, rol="usuario")
    sanciones = Sancion.objects.filter(usuario=usuario).select_related("infraccion", "levantada_por")
    pagina = Paginator(
        Infraccion.objects.filter(usuario=usuario).select_related("sancion", "administrador"),
        20
    ).get_page(request.GET.get("pagina"))
    vigentes = set(restricciones_vigentes().filter(usuario=usuario).values_list("pk", flat=True))
    return render(request, "administracion/detalle_usuario.html", {
        "cuenta": usuario, "pagina": pagina, "sanciones": sanciones, "vigentes": vigentes,
        "computables": infracciones_computables(usuario.pk).count(),
        "limite_computo": limite_infracciones(), "ahora_computo": timezone.now(),
    })


@never_cache
@login_required
@require_POST
def levantar(request, sancion_id):
    comprobar_administrador(request.user)
    motivo = request.POST.get("motivo", "").strip()
    referencia = get_object_or_404(Sancion, pk=sancion_id)
    destino = volver_a(
        request,
        reverse("administracion:detalle_usuario", args=[referencia.usuario_id]),
        "administracion:detalle_usuario",
        "administracion:detalle_infraccion"
    )
    if not motivo or len(motivo)>500:
        messages.error(request, "Indica un motivo de hasta 500 caracteres.")
        return redirect(destino)
    with transaction.atomic():
        get_user_model().objects.select_for_update().get(pk=referencia.usuario_id)
        sancion = get_object_or_404(Sancion.objects.select_for_update(), pk=sancion_id)
        if restricciones_vigentes().filter(pk=sancion.pk).exists():
            sancion.levantada_en = timezone.now()
            sancion.levantada_por = request.user
            sancion.motivo_levantamiento = motivo
            sancion.leida_en = None
            sancion.save(update_fields=["levantada_en", "levantada_por", "motivo_levantamiento", "leida_en"])
            HistorialAdministrativo.objects.create(
                administrador=request.user,
                accion="sancion_levantada",
                motivo=motivo
            )
            messages.success(request, "Sanción levantada. Se conservó el historial.")
        else:
            messages.info(request, "La sanción ya no está vigente.")
    return redirect(destino)


@never_cache
@login_required
@require_GET
def contadores(request):
    comprobar_administrador(request.user)
    return JsonResponse(contar_revision())


@never_cache
@login_required
@require_GET
def detalle_infraccion(request, infraccion_id):
    comprobar_administrador(request.user)
    infraccion = get_object_or_404(
        Infraccion.objects.select_related("usuario", "administrador", "sancion"),
        pk=infraccion_id
    )
    sancion = getattr(infraccion, "sancion", None)
    sancion_vigente = bool(sancion and restricciones_vigentes().filter(pk=sancion.pk).exists())
    return render(request, "administracion/detalle_infraccion.html", {
        "infraccion": infraccion,
        "reportes_asociados": reportes_de_infraccion(infraccion),
        "sancion_vigente": sancion_vigente,
        "computa": infracciones_computables(infraccion.usuario_id).filter(pk=infraccion.pk).exists(),
        "retorno_historial": reverse("administracion:detalle_usuario", args=[infraccion.usuario_id]),
    })


@never_cache
@login_required
@require_GET
def mis_sanciones(request):
    qs = Sancion.objects.filter(usuario=request.user).select_related("infraccion")
    vigentes = set(restricciones_vigentes().filter(usuario=request.user).values_list("pk", flat=True))
    computables = infracciones_computables(request.user.pk)
    actuales = list(qs.filter(Q(pk__in=vigentes) | Q(nivel=1, infraccion_id__in=computables.values("pk"))))
    historial = qs.exclude(pk__in=[s.pk for s in actuales])
    paginador = Paginator(historial, 20)
    numero = request.GET.get("pagina")
    objetivo = request.GET.get("sancion", "")
    historial_abierto = bool(numero)
    if objetivo.isascii() and objetivo.isdecimal() and len(objetivo) <= 18:
        sancion = historial.filter(pk=int(objetivo)).first()
        if sancion:
            anteriores = historial.filter(Q(inicio__gt=sancion.inicio) |
                                          Q(inicio=sancion.inicio, pk__gt=sancion.pk)).count()
            numero = anteriores // paginador.per_page + 1
            historial_abierto = True
    pagina = paginador.get_page(numero)
    pagina.object_list = list(pagina.object_list)
    preparar_resumenes([s.infraccion for s in actuales + pagina.object_list])
    return render(request, "cuentas/sanciones.html", {
        "actuales": actuales, "pagina": pagina, "vigentes": vigentes,
        "computables": computables.count(), "limite_computo": limite_infracciones(), "ahora_computo": timezone.now(),
        "historial_abierto": historial_abierto,
    })


@never_cache
@login_required
@require_POST
def marcar_leidas(request):
    from apps.cuentas.avisos import ids_lectura, contar_avisos
    ids = ids_lectura(request, "sancion") + ids_lectura(request, "aviso")
    Sancion.objects.filter(
        usuario=request.user,
        leida_en__isnull=True,
        pk__in=ids
    ).update(leida_en=timezone.now())
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return JsonResponse({"ok": True, "avisos": contar_avisos(request.user)})
    return redirect("cuentas:mis_sanciones")
