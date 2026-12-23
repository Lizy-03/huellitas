from datetime import timedelta
from io import BytesIO
from PIL import Image
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from apps.publicaciones.models import Publicacion, ReportePublicacion
from apps.publicaciones.consultas import publicaciones_visibles
from apps.mensajeria.models import Conversacion, Mensaje, ImagenMensaje
from .models import Infraccion, Sancion, ImagenEvidencia
from .evidencias import datos_publicacion
from .imagenes import normalizar_imagen
from .sanciones import cuenta_restringida


class SancionesEvidenciasTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        U = get_user_model()
        def u(nombre):
            return U.objects.create_user(
                email=nombre+"@example.test",
                password="Prueba123!",
                first_name=nombre,
                last_name="Prueba",
                correo_verificado=True
            )
        cls.autor = u("autor")
        cls.lector = u("lector")
        cls.otro = u("otro")
        cls.admin = U.objects.create_superuser(
            email="admin@example.test",
            password="Prueba123!",
            first_name="Admin",
            last_name="Prueba"
        )
        cls.publicacion = Publicacion.objects.create(
            autor=cls.autor,
            nombre_mascota="Michi",
            categoria="encontrada",
            especie="gato",
            ubicacion="La Joya",
            estado_caso="buscando_dueno",
            estado_moderacion="aprobada"
        )

    def resolver(self, reporte):
        return self.client.post(
            reverse("administracion:revisar_reporte", args=["publicacion", reporte.pk]),
            {"accion": "confirmar", "motivo": "Infracción de prueba"}
        )

    def test_sanciones_y_duplicados(self):
        self.client.force_login(self.admin)
        a = ReportePublicacion.objects.create(
            publicacion=self.publicacion,
            reportante=self.lector,
            motivo="otro",
            version="a"
        )
        b = ReportePublicacion.objects.create(
            publicacion=self.publicacion,
            reportante=self.otro,
            motivo="maltrato",
            version="a"
        )
        self.assertEqual(self.resolver(a).status_code, 302)
        self.assertEqual(self.resolver(b).status_code, 302)
        self.assertEqual(Sancion.objects.count(), 1)
        self.assertFalse(cuenta_restringida(self.autor.pk))
        for i, version in enumerate(["b", "c", "d"], 2):
            reporte = ReportePublicacion.objects.create(
                publicacion=self.publicacion,
                reportante=self.lector,
                motivo="otro",
                version=version
            )
            self.assertEqual(self.resolver(reporte).status_code, 302)
            sancion = Sancion.objects.latest("pk")
            self.assertEqual(sancion.nivel, i)
            self.assertTrue(cuenta_restringida(self.autor.pk))
        self.assertFalse(publicaciones_visibles().filter(pk=self.publicacion.pk).exists())
        self.client.force_login(self.autor)
        self.assertRedirects(
            self.client.get(reverse("principal:inicio")),
            reverse("cuentas:mis_sanciones"),
            fetch_redirect_response=False
        )
        self.assertEqual(self.client.get(reverse("cuentas:mis_sanciones")).status_code, 200)
        self.assertEqual(
            self.client.post(
                reverse("publicaciones:gestionar_guardada", args=[self.publicacion.pk]),
                {"accion": "guardar"}
            ).status_code,
            403
        )
        Sancion.objects.filter(nivel__gte=2).update(levantada_en=timezone.now())
        self.assertFalse(cuenta_restringida(self.autor.pk))
        self.assertTrue(publicaciones_visibles().filter(pk=self.publicacion.pk).exists())

    def test_copia_privada_y_permisos(self):
        buffer = BytesIO()
        Image.new("RGB", (20, 20), "red").save(buffer, "PNG")
        contenido = normalizar_imagen(SimpleUploadedFile(
            "prueba.png",
            buffer.getvalue(),
            content_type="image/png"
        ))
        self.assertTrue(contenido.startswith(b"\xff\xd8"))
        evidencia, version, _ = datos_publicacion(self.publicacion)
        reporte = ReportePublicacion.objects.create(
            publicacion=self.publicacion,
            reportante=self.lector,
            motivo="otro",
            version=version,
            evidencia=evidencia
        )
        imagen = ImagenEvidencia.objects.create(
            tipo="publicacion",
            reporte_id=reporte.pk,
            clase="adjunta",
            orden=1,
            contenido=contenido
        )
        Publicacion.objects.filter(pk=self.publicacion.pk).update(nombre_mascota="Nombre nuevo")
        reporte.refresh_from_db()
        self.assertEqual(reporte.evidencia["nombre"], "Michi")
        ruta = reverse("administracion:imagen_evidencia", args=[imagen.pk])
        self.client.force_login(self.lector)
        self.assertEqual(self.client.get(ruta).status_code, 403)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(ruta).content, contenido)
        chat = Conversacion.objects.create(publicacion=self.publicacion, interesado=self.lector)
        mensaje = Mensaje.objects.create(conversacion=chat, remitente=self.lector, texto="")
        ImagenMensaje.objects.create(mensaje=mensaje, contenido=contenido)
        ruta = reverse("mensajeria:imagen", args=[mensaje.pk])
        self.client.force_login(self.otro)
        self.assertEqual(self.client.get(ruta).status_code, 404)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(ruta).status_code, 403)
        self.client.force_login(self.lector)
        self.assertEqual(self.client.get(ruta).content, contenido)
