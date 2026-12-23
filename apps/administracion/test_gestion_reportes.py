from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from apps.mensajeria.models import Conversacion, Mensaje
from apps.publicaciones.models import Publicacion, ReportePublicacion
from .consultas_reportes import evidencia_perfil, huella_perfil
from .models import Infraccion, ReporteMensaje, ReportePerfil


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
