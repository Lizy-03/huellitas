from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Publicacion


class FiltrosPropiosTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.usuario = get_user_model().objects.create_user(
            email="propia@example.test", first_name="Ana", last_name="Prueba",
            password="Prueba!9247_Rio", correo_verificado=True,
        )
        otro = get_user_model().objects.create_user(
            email="ajena@example.test", first_name="Sara", last_name="Prueba",
            password="Prueba!9247_Rio", correo_verificado=True,
        )
        base = dict(categoria="adopcion", especie="perro", ubicacion="La Joya",
                    estado_caso="disponible", estado_moderacion="aprobada",
                    fecha_aprobacion=timezone.now())
        cls.activa = Publicacion.objects.create(autor=cls.usuario, nombre_mascota="Sashi", **base)
        cls.resuelta = Publicacion.objects.create(
            autor=cls.usuario, nombre_mascota="Chester",
            **dict(base, estado_caso="adoptada", fecha_resolucion=timezone.now())
        )
        cls.pendiente = Publicacion.objects.create(
            autor=cls.usuario, nombre_mascota="Sushi",
            **dict(base, categoria="perdida", especie="gato", estado_caso="buscando",
                   estado_moderacion="pendiente", fecha_aprobacion=None)
        )
        Publicacion.objects.create(autor=otro, nombre_mascota="Ajena", **base)
        Publicacion.objects.create(autor=cls.usuario, nombre_mascota="Eliminada",
                                   **dict(base, estado_moderacion="eliminada"))

    def setUp(self):
        self.client.force_login(self.usuario)
        self.ruta = reverse("publicaciones:mis_publicaciones")

    def resultados(self, **filtros):
        respuesta = self.client.get(self.ruta, filtros)
        self.assertEqual(respuesta.status_code, 200)
        return set(p.pk for p in respuesta.context["publicaciones"])

    def test_pertenencia_y_filtros_combinados(self):
        self.assertEqual(self.resultados(), {self.activa.pk, self.resuelta.pk, self.pendiente.pk})
        self.assertEqual(
            self.resultados(q="sushi", categoria="perdida", estado="pendiente"),
            {self.pendiente.pk}
        )
        self.assertEqual(self.resultados(q="la joya", estado="resuelta"), {self.resuelta.pk})
        self.assertEqual(self.resultados(estado="aprobada"), {self.activa.pk})
        self.assertEqual(self.resultados(estado="rechazada"), set())

    def test_regreso_desde_gestion(self):
        ruta = reverse("publicaciones:gestionar", args=[self.activa.pk])
        sufijo = "?q=Sashi&categoria=adopcion&estado=aprobada"
        r = self.client.get(ruta + sufijo)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context["retorno_listado"], self.ruta + sufijo)
        ruta = reverse("publicaciones:editar", args=[self.activa.pk])
        r = self.client.get(ruta + sufijo)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context["retorno_gestion"],
                         reverse("publicaciones:gestionar", args=[self.activa.pk]) + sufijo)

    def test_paginacion(self):
        for n in range(10):
            Publicacion.objects.create(
                autor=self.usuario, categoria="adopcion", especie="perro",
                nombre_mascota=f"Prueba {n}", ubicacion="La Joya",
                estado_caso="disponible", estado_moderacion="pendiente",
            )
        r = self.client.get(self.ruta, {"q": "Prueba", "estado": "pendiente"})
        self.assertEqual(len(r.context["publicaciones"]), 9)
        self.assertEqual(r.context["pagina"].paginator.count, 10)
        self.assertIn("estado=pendiente", r.context["url_siguiente"])
        self.assertIn("pagina=2", r.context["url_siguiente"])
        r2 = self.client.get(r.context["url_siguiente"])
        self.assertEqual(len(r2.context["publicaciones"]), 1)
