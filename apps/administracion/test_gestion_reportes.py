from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from apps.mensajeria.models import Conversacion, Mensaje
from apps.publicaciones.models import Fotografia, Publicacion, ReportePublicacion, SolicitudAdopcion
from apps.publicaciones.consultas import publicaciones_visibles
from apps.publicaciones.gestion import puede_editar_publicacion
from apps.cuentas.models import AvisoCuenta
from .evidencias import datos_publicacion
from .consultas_reportes import evidencia_perfil, huella_perfil
from .models import Infraccion, ReporteMensaje, ReportePerfil, Sancion


class GestionReportesTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        Usuario = get_user_model()

        def usuario(nombre):
            return Usuario.objects.create_user(
                email=f"{nombre.lower()}@example.test",
                password="Prueba123!",
                first_name=nombre,
                last_name="Prueba",
                correo_verificado=True,
            )

        cls.autor = usuario("Autor")
        cls.sara = usuario("Sara")
        cls.pedro = usuario("Pedro")
        cls.admin = Usuario.objects.create_superuser(
            email="admin@example.test", password="Prueba123!",
            first_name="Admin", last_name="Prueba",
        )
        cls.publicacion = Publicacion.objects.create(
            autor=cls.autor, nombre_mascota="Chester",
            especie="perro", categoria="adopcion",
            estado_caso="disponible", estado_moderacion="aprobada",
            ubicacion="La Joya",
        )
        cls.r1 = ReportePublicacion.objects.create(
            publicacion=cls.publicacion, reportante=cls.sara, motivo="informacion_falsa"
        )
        cls.r2 = ReportePublicacion.objects.create(
            publicacion=cls.publicacion, reportante=cls.pedro, motivo="informacion_falsa"
        )
        conversacion = Conversacion.objects.create(
            publicacion=cls.publicacion, interesado=cls.sara
        )
        cls.mensaje = Mensaje.objects.create(
            conversacion=conversacion, remitente=cls.autor, texto="Mensaje reportado de prueba"
        )
        Mensaje.objects.create(
            conversacion=conversacion, remitente=cls.sara, texto="CONTENIDO_PRIVADO_NO_REPORTADO"
        )
        cls.rm = ReporteMensaje.objects.create(
            mensaje=cls.mensaje, reportante=cls.sara, motivo="otro", detalle="Prueba"
        )
        evidencia = evidencia_perfil(cls.autor)
        cls.rp = ReportePerfil.objects.create(
            perfil=cls.autor, reportante=cls.sara, motivo="informacion",
            huella_perfil=huella_perfil(evidencia), **evidencia
        )
        cls.rp2 = ReportePerfil.objects.create(
            perfil=cls.autor, reportante=cls.pedro, motivo="informacion",
            huella_perfil=huella_perfil(evidencia), **evidencia
        )

    def url(self, tipo, pk):
        return reverse("administracion:revisar_reporte", args=[tipo, pk])

    def resolver(self, tipo, reporte, accion="confirmar"):
        return self.client.post(self.url(tipo, reporte.pk), {
            "accion": accion, "motivo": "Motivo documentado de prueba"
        })

    def test_permiso_y_csrf(self):
        listado = reverse("administracion:reportes")
        url = self.url("publicacion", self.r1.pk)
        self.assertEqual(self.client.get(listado).status_code, 302)
        self.client.force_login(self.sara)
        self.assertEqual(self.client.get(listado).status_code, 403)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.resolver("publicacion", self.r1).status_code, 403)
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.admin)
        self.assertEqual(csrf_client.post(url, {"accion": "confirmar", "motivo": "Prueba"}).status_code, 403)
        self.assertEqual(Infraccion.objects.count(), 0)

    def test_listado_y_filtros(self):
        self.client.force_login(self.admin)
        url = reverse("administracion:reportes")
        respuesta = self.client.get(url)
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.context["pagina"].paginator.count, 5)
        respuesta = self.client.get(url, {"tipo": "perfil", "estado": "pendiente"})
        self.assertEqual(respuesta.context["pagina"].paginator.count, 2)
        self.assertTrue(all(r["tipo_reporte"] == "perfil" for r in respuesta.context["reportes"]))
        respuesta = self.client.get(url, {"estado": "desestimado"})
        self.assertEqual(respuesta.context["pagina"].paginator.count, 0)

    def test_decisiones_y_deduplicacion(self):
        self.client.force_login(self.admin)
        respuesta = self.client.post(self.url("publicacion", self.r1.pk), {
            "accion": "confirmar", "motivo": "   "
        })
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(Infraccion.objects.count(), 0)
        self.assertEqual(self.resolver("publicacion", self.r1).status_code, 302)
        self.assertEqual(self.resolver("publicacion", self.r2).status_code, 302)
        self.assertEqual(self.resolver("publicacion", self.r1).status_code, 302)
        self.assertEqual(Infraccion.objects.count(), 1)
        self.assertEqual(self.resolver("mensaje", self.rm, "desestimar").status_code, 302)
        self.assertEqual(Infraccion.objects.count(), 1)
        self.assertEqual(self.resolver("perfil", self.rp).status_code, 302)
        self.assertEqual(self.resolver("perfil", self.rp2).status_code, 302)
        self.assertEqual(Infraccion.objects.count(), 2)
        self.autor.refresh_from_db()
        self.assertTrue(self.autor.is_active)
        self.publicacion.refresh_from_db()
        self.assertEqual(self.publicacion.estado_moderacion, "aprobada")
        self.r1.refresh_from_db()
        self.rm.refresh_from_db()
        self.assertEqual(self.r1.estado, "atendido")
        self.assertEqual(self.rm.estado, "desestimado")
        self.assertEqual(self.r1.revisado_por, self.admin)

    def test_privacidad_y_evidencia(self):
        self.client.force_login(self.admin)
        respuesta = self.client.get(self.url("mensaje", self.rm.pk))
        self.assertContains(respuesta, self.mensaje.texto)
        self.assertNotContains(respuesta, "CONTENIDO_PRIVADO_NO_REPORTADO")
        self.autor.sobre_mi = "Descripción nueva"
        self.autor.save(update_fields=["sobre_mi"])
        respuesta = self.client.get(self.url("perfil", self.rp.pk))
        self.assertContains(respuesta, "El perfil fue modificado.")
        self.assertNotContains(respuesta, "Descripción nueva")


    def version_actual(self):
        evidencia, version, _ = datos_publicacion(self.publicacion)
        ReportePublicacion.objects.filter(pk__in=[self.r1.pk, self.r2.pk]).update(
            version=version, evidencia=evidencia
        )

    def test_desestimar_no_oculta_ni_sanciona(self):
        self.version_actual()
        self.client.force_login(self.admin)
        self.assertEqual(self.resolver("publicacion", self.r1, "desestimar").status_code, 302)
        self.r1.refresh_from_db()
        self.assertEqual(self.r1.estado, "desestimado")
        self.assertTrue(publicaciones_visibles().filter(pk=self.publicacion.pk).exists())
        self.assertFalse(Infraccion.objects.exists())
        self.assertFalse(Sancion.objects.exists())

    def test_confirmar_sin_retirar_mantiene_publicacion(self):
        self.version_actual()
        self.client.force_login(self.admin)
        self.assertEqual(self.resolver("publicacion", self.r1).status_code, 302)
        self.assertTrue(publicaciones_visibles().filter(pk=self.publicacion.pk).exists())
        self.assertEqual(Sancion.objects.get().nivel, 1)
        self.assertContains(self.client.get(self.url("publicacion", self.r1.pk)),
                            "Confirmar sin retirar")

    def test_correccion_oculta_y_exige_nueva_aprobacion(self):
        Fotografia.objects.create(publicacion=self.publicacion, orden=1,
                                  imagen="publicaciones/prueba.jpg")
        self.version_actual()
        self.client.force_login(self.admin)
        r = self.resolver("publicacion", self.r1, "confirmar_corregir")
        self.assertEqual(r.status_code, 302)
        self.publicacion.refresh_from_db()
        self.assertEqual(self.publicacion.estado_moderacion, "rechazada")
        self.assertTrue(puede_editar_publicacion(self.publicacion))
        self.assertEqual(Sancion.objects.get().nivel, 1)
        self.assertFalse(publicaciones_visibles().filter(pk=self.publicacion.pk).exists())
        self.assertTrue(AvisoCuenta.objects.filter(
            usuario=self.autor, tipo="publicacion", objeto_id=self.publicacion.pk,
            titulo="Corrección requerida"
        ).exists())

        self.client.force_login(self.sara)
        self.assertEqual(self.client.get(
            reverse("publicaciones:detalle", args=[self.publicacion.pk])
        ).status_code, 404)
        self.client.force_login(self.autor)
        gestion = reverse("publicaciones:gestionar", args=[self.publicacion.pk])
        self.assertContains(self.client.get(gestion), "Requiere corrección")
        self.assertContains(self.client.get(gestion), self.publicacion.motivo_moderacion)
        r = self.client.post(reverse("publicaciones:editar", args=[self.publicacion.pk]), {
            "version": self.publicacion.fecha_actualizacion.isoformat(),
            "nombre_mascota": "Chester", "especie": "gato", "sexo": "desconocido",
            "tamano": "desconocido", "ubicacion": "La Joya", "descripcion": "Corregido",
            "foto_principal": "1", "vacunada": "desconocido",
            "esterilizada": "desconocido", "desparasitada": "desconocido",
        })
        self.assertEqual(r.status_code, 302)
        self.publicacion.refresh_from_db()
        self.assertEqual(self.publicacion.estado_moderacion, "pendiente")
        self.assertEqual(self.publicacion.especie, "gato")
        self.assertFalse(publicaciones_visibles().filter(pk=self.publicacion.pk).exists())
        self.assertEqual(self.publicacion.motivo_moderacion, "Motivo documentado de prueba")
        self.client.force_login(self.admin)
        revision = reverse("administracion:revisar_publicacion", args=[self.publicacion.pk])
        self.assertContains(self.client.get(revision), "Motivo documentado de prueba")
        self.assertEqual(self.client.post(revision, {"accion": "aprobar"}).status_code, 302)
        self.publicacion.refresh_from_db()
        self.assertEqual(self.publicacion.motivo_moderacion, "")
        self.assertTrue(publicaciones_visibles().filter(pk=self.publicacion.pk).exists())
        self.assertEqual(Sancion.objects.count(), 1)

    def test_retirada_impide_editar_y_conserva_historial(self):
        self.version_actual()
        self.client.force_login(self.admin)
        self.assertEqual(self.resolver("publicacion", self.r1, "confirmar_retirar").status_code, 302)
        self.publicacion.refresh_from_db()
        self.assertEqual(self.publicacion.estado_moderacion, "retirada")
        self.assertFalse(puede_editar_publicacion(self.publicacion))
        self.assertFalse(publicaciones_visibles().filter(pk=self.publicacion.pk).exists())
        self.assertContains(self.client.get(self.url("publicacion", self.r1.pk)),
                            "Confirmar y retirar")
        self.assertEqual(Sancion.objects.get().nivel, 1)
        self.client.force_login(self.autor)
        self.assertContains(self.client.get(reverse("publicaciones:mis_publicaciones")),
                            "Motivo documentado de prueba")
        self.assertEqual(self.client.get(reverse("publicaciones:editar", args=[self.publicacion.pk])).status_code, 403)

    def test_no_se_retira_version_modificada_ni_se_registra_sancion(self):
        self.version_actual()
        self.publicacion.descripcion = "Modificación posterior al reporte"
        self.publicacion.save()
        self.client.force_login(self.admin)
        self.assertEqual(self.resolver("publicacion", self.r1, "confirmar_retirar").status_code, 302)
        self.r1.refresh_from_db()
        self.assertEqual(self.r1.estado, "pendiente")
        self.assertFalse(Infraccion.objects.exists())
        self.publicacion.refresh_from_db()
        self.assertEqual(self.publicacion.estado_moderacion, "aprobada")

    def test_no_se_puede_retirar_desde_un_reporte_de_mensaje(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.resolver("mensaje", self.rm, "confirmar_retirar").status_code, 200)
        self.assertFalse(Infraccion.objects.exists())
        self.rm.refresh_from_db()
        self.assertEqual(self.rm.estado, "pendiente")

    def test_retirar_reporte_duplicado_no_duplica_sancion(self):
        self.version_actual()
        self.client.force_login(self.admin)
        self.resolver("publicacion", self.r1, "confirmar")
        self.resolver("publicacion", self.r2, "confirmar_retirar")
        self.publicacion.refresh_from_db()
        self.assertEqual(self.publicacion.estado_moderacion, "retirada")
        self.assertEqual(Infraccion.objects.count(), 1)
        self.assertEqual(Sancion.objects.count(), 1)

    def test_retirar_cancela_solicitudes_activas_sin_borrarlas(self):
        solicitud = SolicitudAdopcion.objects.create(
            publicacion=self.publicacion, solicitante=self.sara,
            motivo="Prueba", tiene_mascotas=False, estado="aprobada"
        )
        pendiente = SolicitudAdopcion.objects.create(
            publicacion=self.publicacion, solicitante=self.pedro,
            motivo="Prueba", tiene_mascotas=False, estado="pendiente"
        )
        self.publicacion.estado_caso = "en_proceso"
        self.publicacion.save(update_fields=["estado_caso"])
        self.version_actual()
        self.client.force_login(self.admin)
        self.resolver("publicacion", self.r1, "confirmar_corregir")
        self.assertFalse(Infraccion.objects.exists())
        self.resolver("publicacion", self.r1, "confirmar_retirar")
        solicitud.refresh_from_db()
        pendiente.refresh_from_db()
        self.publicacion.refresh_from_db()
        self.assertEqual(solicitud.estado, "cancelada")
        self.assertEqual(pendiente.estado, "cancelada")
        self.assertEqual(self.publicacion.estado_caso, "disponible")
        self.assertEqual(self.publicacion.estado_moderacion, "retirada")
        self.assertTrue(AvisoCuenta.objects.filter(
            usuario=self.sara, tipo="solicitud", objeto_id=solicitud.pk
        ).exists())
