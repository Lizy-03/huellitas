from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import AvisoCuenta, TokenCuenta


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class AjustesPruebasTests(TestCase):
    def usuario(self, correo):
        return get_user_model().objects.create_user(
            email=correo, first_name="Ana", last_name="Prueba",
            password="Violeta!9247_Rio",
        )

    def test_registro_requiere_confirmacion_de_documentos(self):
        datos = {
            "first_name": "Ana", "last_name": "Pruebas",
            "email": "nueva@example.test",
            "password1": "Violeta!9247_Rio", "password2": "Violeta!9247_Rio",
            "terminos": "on", "privacidad": "on",
        }
        ruta = reverse("cuentas:registro")
        self.assertEqual(self.client.post(ruta, datos).status_code, 200)
        self.assertFalse(get_user_model().objects.filter(email=datos["email"]).exists())
        for doc in ("terminos", "privacidad"):
            r = self.client.post(reverse("cuentas:confirmar_lectura_documento"), {"documento": doc})
            self.assertEqual(r.status_code, 200)
        self.assertEqual(self.client.post(ruta, datos).status_code, 302)
        usuario = get_user_model().objects.get(email=datos["email"])
        self.assertEqual(usuario.version_terminos, usuario.version_privacidad)
        self.assertTrue(usuario.version_terminos)
        self.assertFalse(usuario.correo_verificado)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(TokenCuenta.objects.filter(usuario=usuario).count(), 1)

    def test_solo_se_marcan_los_avisos_propios_seleccionados(self):
        propio = self.usuario("propio@example.test")
        ajeno = self.usuario("ajeno@example.test")
        def crear(u):
            return AvisoCuenta.objects.create(usuario=u, tipo="reporte", titulo="Prueba", texto="Resultado")
        a, b, c = crear(propio), crear(propio), crear(ajeno)
        self.client.force_login(propio)
        r = self.client.post(reverse("cuentas:marcar_notificaciones"),
                             {"aviso": [a.pk, c.pk]}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["avisos"], 1)
        a.refresh_from_db()
        b.refresh_from_db()
        c.refresh_from_db()
        self.assertIsNotNone(a.leida)
        self.assertIsNone(b.leida)
        self.assertIsNone(c.leida)
        self.assertEqual(AvisoCuenta.objects.count(), 3)

    @patch("apps.cuentas.services.send_mail", return_value=0)
    def test_fallo_correo_no_se_presenta_como_envio_exitoso(self, enviar):
        usuario = self.usuario("correo@example.test")
        self.client.force_login(usuario)
        r = self.client.post(reverse("cuentas:reenviar_verificacion"))
        self.assertEqual(r.status_code, 302)
        self.assertEqual(self.client.session["resultado_verificacion"]["estado"], "error")
        token = TokenCuenta.objects.get(usuario=usuario)
        self.assertLessEqual(token.fecha_expiracion, timezone.now())
        self.assertEqual(enviar.call_count, 1)
        self.client.post(reverse("cuentas:reenviar_verificacion"))
        self.assertEqual(enviar.call_count, 1)
