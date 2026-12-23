from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.cuentas.avisos import contar_avisos
from apps.cuentas.models import AvisoCuenta
from apps.publicaciones.models import Publicacion, ReportePublicacion
from apps.mensajeria.models import Conversacion, Mensaje, ImagenMensaje

from .models import Infraccion, Sancion
from .sanciones import aplicar_sancion, cuenta_restringida, infracciones_computables, limite_infracciones


class Ajustes214AdministracionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        U = get_user_model()
        cls.autor = U.objects.create_user(email="autor214@example.test", first_name="Autor",
                                        last_name="Prueba", correo_verificado=True)
        cls.lector = U.objects.create_user(email="secreto214@example.test", first_name="REPORTANTE_PRIVADO",
                                         last_name="Prueba", correo_verificado=True)
        cls.otro = U.objects.create_user(email="otro214@example.test", first_name="Otro",
                                       last_name="Prueba", correo_verificado=True)
        cls.admin = U.objects.create_superuser(email="admin214@example.test", first_name="Admin",
                                               last_name="Prueba", password="Prueba123!")
        cls.publicacion = Publicacion.objects.create(
            autor=cls.autor, nombre_mascota="Koky", especie="perro", categoria="adopcion",
            estado_caso="disponible", estado_moderacion="aprobada", ubicacion="La Joya",
        )
        cls.reporte = ReportePublicacion.objects.create(
            publicacion=cls.publicacion, reportante=cls.lector, motivo="contenido_inapropiado",
            evidencia={"nombre": "Koky"}, version="a",
        )

    def infraccion(self, version):
        return Infraccion.objects.create(
            usuario=self.autor, administrador=self.admin, tipo="publicacion",
            objeto_id=self.publicacion.pk, reporte_origen_id=self.reporte.pk,
            version=version, motivo="Fotografía inadecuada de prueba.",
        )

    def test_vigencia_seis_meses_y_nuevo_nivel(self):
        ahora = timezone.now()
        limite = limite_infracciones(ahora)
        anterior = self.infraccion("antigua")
        limite_exactamente = self.infraccion("limite")
        reciente = self.infraccion("reciente")
        nueva = self.infraccion("nueva")
        Infraccion.objects.filter(pk=anterior.pk).update(fecha_confirmacion=limite-timedelta(days=1))
        Infraccion.objects.filter(pk=limite_exactamente.pk).update(fecha_confirmacion=limite)
        Infraccion.objects.filter(pk=reciente.pk).update(fecha_confirmacion=limite+timedelta(days=1))
        Infraccion.objects.filter(pk=nueva.pk).update(fecha_confirmacion=ahora)
        self.assertEqual(set(infracciones_computables(self.autor.pk, ahora).values_list("pk", flat=True)),
                         {reciente.pk, nueva.pk})
        with patch("apps.administracion.sanciones.timezone.now", return_value=ahora):
            self.assertEqual(aplicar_sancion(nueva).nivel, 2)
        self.assertEqual(Infraccion.objects.filter(usuario=self.autor).count(), 4)

    def test_inhabilitacion_antigua_se_mantiene(self):
        antigua = self.infraccion("antigua")
        inicio = timezone.now()-timedelta(days=400)
        Infraccion.objects.filter(pk=antigua.pk).update(fecha_confirmacion=inicio)
        Sancion.objects.create(infraccion=antigua, usuario=self.autor, nivel=4, inicio=inicio)
        self.assertFalse(infracciones_computables(self.autor.pk).exists())
        self.assertTrue(cuenta_restringida(self.autor.pk))

    def test_avisos_y_sanciones_comparten_lectura(self):
        sancion = aplicar_sancion(self.infraccion("nueva"))
        aviso = AvisoCuenta.objects.create(usuario=self.autor, tipo="publicacion",
                                           titulo="Prueba de revisión", texto="Publicada.")
        ajeno = AvisoCuenta.objects.create(usuario=self.lector, tipo="reporte",
                                          titulo="Ajeno", texto="Privado.")
        self.client.force_login(self.autor)
        url = reverse("cuentas:notificaciones")
        respuesta = self.client.get(url)
        self.assertContains(respuesta, "Prueba de revisión")
        self.assertContains(respuesta, "Advertencia")
        self.assertContains(respuesta, "Koky")
        self.assertNotContains(respuesta, "REPORTANTE_PRIVADO")
        self.assertEqual(respuesta.context["pagina"].paginator.count, 2)
        self.assertEqual(contar_avisos(self.autor), 2)
        resultado = self.client.post(reverse("cuentas:marcar_notificaciones"),
                                     {"aviso": [aviso.pk, ajeno.pk], "sancion": [sancion.pk]},
                                     HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(resultado.json()["avisos"], 0)
        sancion.refresh_from_db()
        ajeno.refresh_from_db()
        self.assertIsNotNone(sancion.leida_en)
        self.assertIsNone(ajeno.leida)
        self.assertEqual(self.client.get(url).context["pagina"].paginator.count, 2)
        estado = self.client.get(reverse("cuentas:mis_sanciones"))
        self.assertContains(estado, "Fotografía inadecuada de prueba.")
        self.assertContains(estado, "Contenido inapropiado")
        self.assertNotContains(estado, "REPORTANTE_PRIVADO")

    def test_reporte_regresa_al_historial(self):
        infraccion = self.infraccion("a")
        self.client.force_login(self.admin)
        historial = reverse("administracion:detalle_usuario", args=[self.autor.pk])
        url = reverse("administracion:revisar_reporte", args=["publicacion", self.reporte.pk])
        respuesta = self.client.get(url, {"volver": historial})
        self.assertContains(respuesta, 'href="' + historial + '"')
        self.assertContains(respuesta, f"INF-{infraccion.pk:04d}")

    def test_404_imagen_privada_sin_detalles_tecnicos(self):
        chat = Conversacion.objects.create(publicacion=self.publicacion, interesado=self.lector)
        mensaje = Mensaje.objects.create(conversacion=chat, remitente=self.lector, texto="")
        ImagenMensaje.objects.create(mensaje=mensaje, contenido=b"prueba")
        url = reverse("mensajeria:imagen", args=[mensaje.pk])
        self.client.force_login(self.otro)
        respuesta = self.client.get(url)
        self.assertContains(respuesta, "Página no encontrada", status_code=404)
        self.assertContains(respuesta, "Volver al inicio", status_code=404)
        self.client.force_login(self.lector)
        self.assertEqual(self.client.get(url).content, b"prueba")
