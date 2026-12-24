from urllib.parse import urlencode
from django.urls import reverse
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import F, Value, CharField, Case, When, Q
from django.db.models.functions import Concat
from django.http import Http404
from apps.principal.errores import error_404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from apps.publicaciones.models import Publicacion, ReportePublicacion, SolicitudAdopcion
from apps.publicaciones.gestion import puede_editar_publicacion
from .evidencias import datos_publicacion

from .consultas_reportes import evidencia_perfil, huella_perfil
from .forms import DECISIONES_PUBLICACION, RevisionReporteForm
from .models import HistorialAdministrativo, Infraccion, ReporteMensaje, ReportePerfil, ImagenEvidencia, VinculoInfraccion
from .sanciones import aplicar_sancion
from apps.cuentas.avisos import avisar
from apps.principal.navegacion import conservar_origen
from .imagenes import respuesta_imagen
from apps.mensajeria.models import ImagenMensaje
from .views import comprobar_administrador


TIPOS = {
    "publicacion": (ReportePublicacion, "Publicación", "publicacion__autor"),
    "mensaje": (ReporteMensaje, "Mensaje", "mensaje__remitente"),
    "perfil": (ReportePerfil, "Perfil", "perfil"),
}

ESTADOS = dict(ReportePublicacion.Estado.choices)
ESTADOS["atendido"] = "Infracción confirmada"


def filas_reportes(tipo, estado="", ids=None, hecho=None):
    modelo, _, ruta = TIPOS[tipo]
    qs = modelo.objects.all()
    if estado:
        qs = qs.filter(estado=estado)

    objetivo = {
        "publicacion": "publicacion_id",
        "mensaje": "mensaje_id",
        "perfil": "perfil_id",
    }[tipo]

    if ids is not None:
        seleccion = Q(pk__in=ids)
        if hecho is not None:
            objeto, version = hecho
            misma_version = {
                "publicacion": Q(version=version),
                "perfil": Q(huella_perfil=version),
                "mensaje": Q() if version == "" else Q(pk__in=[]),
            }[tipo]
            seleccion |= Q(**{objetivo: objeto}) & misma_version
        qs = qs.filter(seleccion)

    version_hecho = {
        "publicacion": F("version"),
        "perfil": F("huella_perfil"),
        "mensaje": Value("", output_field=CharField(max_length=64)),
    }[tipo]

    if tipo == "perfil":
        referencia = F("nombre_evidencia")
    else:
        ruta_publicacion = "publicacion" if tipo == "publicacion" else "mensaje__conversacion__publicacion"
        referencia = Case(
            When(Q(**{f"{ruta_publicacion}__nombre_mascota": ""}), then=Value("Mascota sin nombre")),
            default = F(f"{ruta_publicacion}__nombre_mascota"),
            output_field = CharField(),
        )

    return qs.order_by().annotate(
        referencia=referencia,
        tipo_reporte=Value(tipo, output_field=CharField()),
        id_reporte=F("pk"),
        objeto=F(objetivo),
        version_hecho=version_hecho,
        nombre_reportante=Concat("reportante__first_name", Value(" "), "reportante__last_name"),
        nombre_reportado=Concat(f"{ruta}__first_name", Value(" "), f"{ruta}__last_name"),
    ).values(
        "tipo_reporte", "id_reporte", "objeto", "version_hecho", "nombre_reportante",
        "nombre_reportado", "referencia", "estado", "motivo", "fecha_creacion",
    )


def completar_filas(filas):
    """Presentación administrativa: relaciona solo reportes confirmados."""
    confirmadas = [f for f in filas if f["estado"] == "atendido"]
    asociadas = {}
    por_origen = {}
    por_hecho = {}

    for tipo in TIPOS:
        ids = [f["id_reporte"] for f in confirmadas if f["tipo_reporte"] == tipo]
        if not ids:
            continue

        for reporte_id, infraccion_id in VinculoInfraccion.objects.filter(
            tipo=tipo, reporte_id__in=ids
        ).values_list("reporte_id", "infraccion_id"):
            asociadas[(tipo, reporte_id)] = infraccion_id

        # Las primeras infracciones del proyecto existían antes de la tabla
        # de vínculos. El reporte de origen permanece registrado en ellas.
        for reporte_id, infraccion_id in Infraccion.objects.filter(
            tipo=tipo, reporte_origen_id__in=ids
        ).values_list("reporte_origen_id", "pk"):
            por_origen[(tipo, reporte_id)] = infraccion_id

        antiguas = [
            f for f in confirmadas
            if f["tipo_reporte"] == tipo
            and (tipo, f["id_reporte"]) not in asociadas
            and (tipo, f["id_reporte"]) not in por_origen
        ]
        hechos = {(f["objeto"], f["version_hecho"]) for f in antiguas}
        if hechos:
            filtro = Q(pk__in=[])
            for objeto, version in hechos:
                filtro |= Q(objeto_id=objeto, version=version)
            for objeto, version, infraccion_id in Infraccion.objects.filter(
                filtro, tipo=tipo
            ).values_list("objeto_id", "version", "pk"):
                por_hecho[(tipo, objeto, version)] = infraccion_id

    # En el catálogo de reportes se prioriza el nombre registrado en la
    # evidencia, porque la publicación puede haber cambiado posteriormente.
    ids_publicaciones = [f["id_reporte"] for f in filas if f["tipo_reporte"] == "publicacion"]
    nombres_originales = {
        pk: evidencia.get("nombre")
        for pk, evidencia in ReportePublicacion.objects.filter(
            pk__in=ids_publicaciones
        ).values_list("pk", "evidencia")
        if isinstance(evidencia, dict)
    }

    for fila in filas:
        tipo = fila["tipo_reporte"]
        modelo, etiqueta, _ = TIPOS[tipo]
        fila["tipo_texto"] = etiqueta
        fila["motivo_texto"] = dict(modelo.Motivo.choices).get(fila["motivo"], fila["motivo"])
        fila["estado_texto"] = ESTADOS.get(fila["estado"], fila["estado"])
        if tipo == "publicacion":
            fila["referencia"] = nombres_originales.get(fila["id_reporte"]) or fila["referencia"]
        clave = (tipo, fila["id_reporte"])
        fila["infraccion_id"] = None
        if fila["estado"] == "atendido":
            fila["infraccion_id"] = (
                asociadas.get(clave)
                or por_origen.get(clave)
                or por_hecho.get((tipo, fila["objeto"], fila["version_hecho"]))
            )
    return filas


def reportes_de_infraccion(infraccion):
    """Incluye los vínculos existentes y los reportes históricos comprobables."""
    grupos = {tipo: set() for tipo in TIPOS}
    grupos[infraccion.tipo].add(infraccion.reporte_origen_id)
    for tipo, reporte_id in infraccion.reportes_vinculados.values_list("tipo", "reporte_id"):
        if tipo in grupos:
            grupos[tipo].add(reporte_id)

    filas = []
    for tipo, ids in grupos.items():
        if not ids:
            continue
        hecho = (infraccion.objeto_id, infraccion.version) if tipo == infraccion.tipo else None
        filas.extend(filas_reportes(tipo, "atendido", ids=ids, hecho=hecho))

    filas = [f for f in completar_filas(filas) if f["infraccion_id"] == infraccion.pk]
    for fila in filas:
        fila["es_origen"] = (
            fila["tipo_reporte"] == infraccion.tipo
            and fila["id_reporte"] == infraccion.reporte_origen_id
        )
    return sorted(filas, key=lambda f: (not f["es_origen"], f["fecha_creacion"], f["id_reporte"]))


@never_cache
@login_required
@require_safe
def gestion_reportes(request):
    comprobar_administrador(request.user)

    tipo = request.GET.get("tipo", "")
    estado = request.GET.get("estado", "pendiente")
    if tipo not in TIPOS:
        tipo = ""
    if estado not in ESTADOS:
        estado = ""

    seleccion = [tipo] if tipo else list(TIPOS)
    consultas = [filas_reportes(t, estado) for t in seleccion]
    consulta = consultas[0]
    if len(consultas) > 1:
        consulta = consulta.union(*consultas[1:])

    pagina = Paginator(
        consulta.order_by("-fecha_creacion", "tipo_reporte", "-id_reporte"),
        15
    ).get_page(request.GET.get("pagina"))

    filas = completar_filas(list(pagina.object_list))
    return render(request, "administracion/gestion_reportes.html", {
        "reportes": filas,
        "pagina": pagina,
        "tipo": tipo,
        "estado": estado,
        "tipos": [(clave, datos[1]) for clave, datos in TIPOS.items()],
        "estados": ESTADOS.items(),
    })


def datos_hecho(tipo, reporte):
    if tipo == "publicacion":
        return reporte.publicacion.autor_id, reporte.publicacion_id, reporte.version
    if tipo == "mensaje":
        return reporte.mensaje.remitente_id, reporte.mensaje_id, ""
    return reporte.perfil_id, reporte.perfil_id, reporte.huella_perfil


def consulta_detalle(tipo):
    modelo = TIPOS[tipo][0]
    rutas = {
        "publicacion": ("publicacion__autor",),
        "mensaje": ("mensaje__remitente", "mensaje__conversacion__publicacion"),
        "perfil": ("perfil",),
    }
    qs = modelo.objects.select_related("reportante", "revisado_por", *rutas[tipo])
    if tipo == "publicacion":
        qs = qs.prefetch_related("publicacion__fotografias")
    return qs


def validar_cambio_publicacion(publicacion, version, accion):
    """No cambiar una publicación basándose en una versión antigua o desconocida."""
    if not version or datos_publicacion(publicacion)[1] != version:
        return (
            "La publicación cambió desde el reporte o no tiene una versión comprobable. "
            "Puedes confirmar sin retirar o desestimar el reporte."
        )
    if accion == "confirmar_corregir":
        if (publicacion.estado_moderacion != Publicacion.Moderacion.APROBADA
                or not puede_editar_publicacion(publicacion)):
            return (
                "No se puede pedir una corrección en el estado actual. "
                "Elige otra decisión según la evidencia."
            )
    elif publicacion.estado_moderacion not in (
        Publicacion.Moderacion.APROBADA, Publicacion.Moderacion.RECHAZADA
    ):
        return "La publicación ya no está disponible para esta decisión."
    return ""


def aplicar_cambio_publicacion(publicacion, accion, motivo):
    """Se ejecuta dentro de la transacción, con la publicación bloqueada."""
    corregir = accion == "confirmar_corregir"
    publicacion.estado_moderacion = (
        Publicacion.Moderacion.RECHAZADA if corregir else Publicacion.Moderacion.RETIRADA
    )
    publicacion.motivo_moderacion = motivo
    publicacion.fecha_aprobacion = None
    campos = ["estado_moderacion", "motivo_moderacion", "fecha_aprobacion", "fecha_actualizacion"]

    # Una publicación oculta no puede continuar recibiendo ni tramitando
    # solicitudes activas. No se eliminan solicitudes ni conversaciones.
    estados = [SolicitudAdopcion.Estado.PENDIENTE]
    if not corregir:
        estados.append(SolicitudAdopcion.Estado.APROBADA)
        if publicacion.estado_caso == Publicacion.EstadoCaso.EN_PROCESO:
            publicacion.estado_caso = Publicacion.EstadoCaso.DISPONIBLE
            campos.append("estado_caso")
    publicacion.save(update_fields=campos)

    solicitudes = publicacion.solicitudes_adopcion.filter(estado__in=estados)
    afectadas = list(solicitudes.values_list("pk", "solicitante_id"))
    razon = (
        "La publicación requiere corrección y volverá a revisión."
        if corregir else "La publicación fue retirada por moderación."
    )
    ahora = timezone.now()
    solicitudes.update(
        estado=SolicitudAdopcion.Estado.CANCELADA,
        motivo_respuesta=razon,
        fecha_respuesta=ahora,
        fecha_actualizacion=ahora,
    )
    for solicitud_id, solicitante_id in afectadas:
        avisar(solicitante_id, "solicitud", solicitud_id, "Solicitud cancelada", razon)

    titulo = "Corrección requerida" if corregir else "Publicación retirada"
    texto = (
        "Tu publicación está oculta. Revisa el motivo en Mis publicaciones, "
        "corrige la información y envíala nuevamente a revisión."
        if corregir else
        "Tu publicación ya no es visible para los demás usuarios y no puede volver a publicarse. "
        "Consulta el motivo en Mis publicaciones."
    )
    avisar(publicacion.autor_id, "publicacion", publicacion.pk, titulo, texto)


def accion_historial_publicacion(accion, reporte_id):
    # Identifica la decisión exacta del reporte sin cambiar la estructura de la BD.
    return f"reporte_{accion}:{reporte_id}"


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def revisar_reporte(request, tipo, reporte_id):
    comprobar_administrador(request.user)
    if tipo not in TIPOS:
        raise Http404

    filtros = {
        "tipo": request.GET.get("tipo_lista", tipo),
        "estado": request.GET.get("estado_lista", "pendiente"),
        "pagina": request.GET.get("pagina_lista", "1")[:12],
    }
    if filtros["tipo"] not in (*TIPOS, ""):
        filtros["tipo"] = tipo
    if filtros["estado"] not in (*ESTADOS, ""):
        filtros["estado"] = "pendiente"
    retorno_listado = reverse("administracion:reportes") + "?" + urlencode(filtros)
    def volver_revision():
        ruta = reverse("administracion:revisar_reporte", args=[tipo, reporte_id]) + "?" + urlencode({
            "tipo_lista": filtros["tipo"], "estado_lista": filtros["estado"], "pagina_lista": filtros["pagina"]
        })
        return redirect(conservar_origen(request, ruta))
    reporte = get_object_or_404(consulta_detalle(tipo), pk=reporte_id)
    usuario_id, objeto_id, version = datos_hecho(tipo, reporte)
    clave = {"tipo": tipo, "objeto_id": objeto_id, "version": version}

    form = RevisionReporteForm(
        request.POST if request.method == "POST" else None,
        usuario_id=usuario_id, tipo=tipo,
    )

    if request.method == "POST":
        if reporte.estado != "pendiente":
            messages.info(request, "Este reporte ya fue revisado.")
            return volver_revision()

        if form.is_valid():
            with transaction.atomic():
                # Serializa las decisiones sobre la misma cuenta y evita duplicar infracciones.
                get_user_model().objects.select_for_update().get(pk=usuario_id)
                reporte = get_object_or_404(
                    TIPOS[tipo][0].objects.select_for_update(), pk=reporte_id
                )
                if reporte.estado != "pendiente":
                    messages.info(request, "Este reporte ya fue revisado.")
                    return volver_revision()

                motivo = form.cleaned_data["motivo"]
                accion = form.cleaned_data["accion"]
                confirmar = accion != "desestimar"
                cambiar_publicacion = tipo == "publicacion" and accion in (
                    "confirmar_corregir", "confirmar_retirar"
                )
                if cambiar_publicacion:
                    publicacion = get_object_or_404(
                        Publicacion.objects.select_for_update(), pk=objeto_id
                    )
                    error = validar_cambio_publicacion(publicacion, reporte.version, accion)
                    if error:
                        messages.error(request, error)
                        return volver_revision()
                creada = False
                if confirmar:
                    vinculada = VinculoInfraccion.objects.filter(**clave).select_related("infraccion").first()
                    infraccion = Infraccion.objects.filter(**clave).first()
                    if infraccion is None and vinculada:
                        infraccion = vinculada.infraccion
                    if infraccion is None:
                        infraccion = form.cleaned_data.get("anterior")
                    if infraccion is None:
                        infraccion, creada = Infraccion.objects.get_or_create(
                            **clave, defaults={"usuario_id": usuario_id, "administrador": request.user,
                            "reporte_origen_id": reporte.pk, "motivo": motivo}
                        )
                    VinculoInfraccion.objects.get_or_create(
                        tipo=tipo, reporte_id=reporte.pk,
                        defaults={"objeto_id": objeto_id, "version": version, "infraccion": infraccion},
                    )
                    if creada:
                        aplicar_sancion(infraccion)
                    if cambiar_publicacion:
                        aplicar_cambio_publicacion(publicacion, accion, motivo)

                reporte.estado = "atendido" if confirmar else "desestimado"
                reporte.revisado_por = request.user
                reporte.motivo_resolucion = motivo
                reporte.fecha_revision = timezone.now()
                reporte.save(update_fields=[
                    "estado", "revisado_por", "motivo_resolucion", "fecha_revision"
                ])
                # El reportante conoce el resultado, no la sanción ni el motivo privado.
                titulo = f"Reporte de {TIPOS[tipo][1].lower()} #{reporte.pk}: {'confirmado' if confirmar else 'desestimado'}"
                texto = ("Se confirmó una infracción de las normas de Huellitas."
                         if confirmar else "No se confirmó una infracción con la información revisada.")
                avisar(reporte.reportante_id, "reporte", None, titulo, texto)
                HistorialAdministrativo.objects.create(
                    administrador=request.user,
                    publicacion_id=objeto_id if tipo == "publicacion" else None,
                    accion=(
                        accion_historial_publicacion(accion, reporte.pk)
                        if tipo == "publicacion" and confirmar
                        else "reporte_atendido" if confirmar else "reporte_desestimado"
                    ),
                    motivo=motivo,
                )

            if confirmar and creada:
                messages.success(
                    request,
                    "Reporte atendido. Se registró la infracción y la sanción correspondiente."
                )
            elif confirmar:
                messages.success(request, "Reporte atendido. El mismo hecho ya estaba registrado.")
            else:
                messages.success(request, "Reporte desestimado.")
            if cambiar_publicacion:
                messages.success(
                    request,
                    "Publicación oculta hasta que se corrija y se apruebe nuevamente."
                    if accion == "confirmar_corregir" else "Publicación retirada."
                )
            return volver_revision()

    vinculo = VinculoInfraccion.objects.filter(tipo=tipo, reporte_id=reporte.pk).select_related("infraccion").first()
    infraccion = vinculo.infraccion if vinculo else None
    if infraccion is None and reporte.estado != "desestimado":
        vinculo_hecho = VinculoInfraccion.objects.filter(**clave).select_related("infraccion").first()
        infraccion = Infraccion.objects.filter(**clave).first() or (vinculo_hecho.infraccion if vinculo_hecho else None)
    imagenes = ImagenEvidencia.objects.filter(tipo=tipo, reporte_id=reporte.pk).defer("contenido")
    contexto = {
        "tipo": tipo,
        "tipo_texto": TIPOS[tipo][1],
        "retorno_listado": retorno_listado,
        "reporte": reporte,
        "form": form,
        "infraccion": infraccion,
        "originales": list(imagenes.filter(clase="original")),
        "adjuntas": imagenes.filter(clase="adjunta"),
    }
    if tipo == "publicacion":
        contexto["publicacion"] = reporte.publicacion
        contexto["version_publicacion_vigente"] = bool(
            reporte.version and datos_publicacion(reporte.publicacion)[1] == reporte.version
        )
        if reporte.estado == "atendido":
            acciones = {
                accion_historial_publicacion(accion, reporte.pk): etiqueta
                for accion, etiqueta in DECISIONES_PUBLICACION.items()
            }
            registro = HistorialAdministrativo.objects.filter(
                publicacion_id=objeto_id, accion__in=acciones
            ).first()
            if registro:
                contexto["decision_publicacion"] = acciones[registro.accion]
        contexto["evidencia"] = reporte.evidencia
        contexto["faltan_originales"] = bool(reporte.evidencia and reporte.evidencia.get("cantidad_fotos", 0) > len(contexto["originales"]))
    elif tipo == "perfil":
        actual = evidencia_perfil(reporte.perfil)
        contexto["perfil_modificado"] = huella_perfil(actual) != reporte.huella_perfil
        contexto["faltan_originales"] = bool(reporte.foto_evidencia and not contexto["originales"])
    elif tipo == "mensaje":
        contexto["faltan_originales"] = ImagenMensaje.objects.filter(mensaje_id=reporte.mensaje_id).exists() and not contexto["originales"]
    return render(request, "administracion/revisar_reporte.html", contexto)

@never_cache
@login_required
@require_safe
def imagen_evidencia(request, imagen_id):
    comprobar_administrador(request.user)
    imagen = ImagenEvidencia.objects.filter(pk=imagen_id).first()
    if imagen is None:
        return error_404(request)
    return respuesta_imagen(imagen.contenido)
