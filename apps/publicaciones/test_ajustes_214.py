from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.principal.navegacion import destino_valido
from .models import Publicacion, PublicacionGuardada, SolicitudAdopcion


class Ajustes214PublicacionesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        U = get_user_model()
        cls.autor = U.objects.create_user(email="autor-p214@example.test", first_name="Autor",
                                          last_name="Prueba", correo_verificado=True)
        cls.lector = U.objects.create_user(email="lector-p214@example.test", first_name="Lector",
                                           last_name="Prueba", correo_verificado=True)
        cls.sin_verificar = U.objects.create_user(email="no-verificado-p214@example.test",
                                                 first_name="Lector", last_name="Prueba")
        campos = dict(autor=cls.autor, especie="perro", categoria="adopcion",
                      estado_moderacion="aprobada", ubicacion="La Joya")
        cls.activa = Publicacion.objects.create(nombre_mascota="Sasy", estado_caso="disponible", **campos)
        cls.resuelta = Publicacion.objects.create(nombre_mascota="Michi", estado_caso="adoptada", **campos)

    def test_filtrado_catalogo(self):
        ruta = reverse("principal:inicio")
        for estado, esperadas in (("", {self.activa.pk, self.resuelta.pk}),
                                   ("en_curso", {self.activa.pk}), ("resueltos", {self.resuelta.pk})):
            respuesta = self.client.get(ruta, {"categoria": "adopcion", "estado": estado})
            self.assertEqual(respuesta.status_code, 200)
            self.assertEqual({p.pk for p in respuesta.context["publicaciones"]}, esperadas)

    def test_guardar_sin_verificar_no_amplia_otros_permisos(self):
        self.client.force_login(self.sin_verificar)
        url = reverse("publicaciones:gestionar_guardada", args=[self.activa.pk])
        respuesta = self.client.post(url, {"accion": "guardar"}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(respuesta.json()["guardada"])
        self.assertTrue(PublicacionGuardada.objects.filter(publicacion=self.activa,
                                                         usuario=self.sin_verificar).exists())
        self.assertContains(self.client.get(reverse("publicaciones:guardadas")), "Sasy")
        self.assertEqual(self.client.get(reverse("publicaciones:solicitar_adopcion",
                                                args=[self.activa.pk])).status_code, 403)

    def test_navegacion_contextual_y_filtros_propios(self):
        self.client.force_login(self.autor)
        origen = reverse("cuentas:notificaciones") + "?pagina=2"
        ruta = reverse("publicaciones:mis_publicaciones")
        respuesta = self.client.get(ruta, {"q": "Sasy", "volver": origen})
        self.assertContains(respuesta, 'href="' + origen + '"')
        self.assertIn("volver=", respuesta.context["sufijo_gestion"])
        detalle = reverse("publicaciones:detalle", args=[self.activa.pk])
        perfil = reverse("cuentas:mi_perfil")
        self.assertContains(self.client.get(detalle, {"volver": perfil}), 'href="' + perfil + '"')
        for falso in ("https://ejemplo.test/", "//ejemplo.test", "/%2f%2fejemplo.test/",
                      "/\\ejemplo.test"):
            self.assertIsNone(destino_valido(falso))

    def test_solicitudes_separadas(self):
        datos = dict(publicacion=self.activa, solicitante=self.lector, motivo="Prueba",
                     tiene_mascotas=False, compromiso=True)
        SolicitudAdopcion.objects.create(estado="rechazada", **datos)
        SolicitudAdopcion.objects.create(estado="pendiente", **datos)
        self.client.force_login(self.autor)
        ruta = reverse("publicaciones:solicitudes")
        respuesta = self.client.get(ruta)
        grupo = list(respuesta.context["grupos"])[0]
        self.assertEqual(len(grupo.solicitudes_activas), 1)
        self.assertEqual(len(grupo.solicitudes_historicas), 1)
        self.assertContains(respuesta, "Historial de solicitudes (1)")
