import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("administracion", "0002_reportemensaje_reporteperfil"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Infraccion",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("tipo", models.CharField(choices=[
                    ("publicacion", "Publicación"),
                    ("mensaje", "Mensaje"),
                    ("perfil", "Perfil"),
                ], max_length=20)),
                ("objeto_id", models.PositiveBigIntegerField()),
                ("version", models.CharField(blank=True, default="", max_length=64)),
                ("reporte_origen_id", models.PositiveBigIntegerField()),
                ("motivo", models.TextField(max_length=500)),
                ("fecha_confirmacion", models.DateTimeField(auto_now_add=True)),
                ("usuario", models.ForeignKey(
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name="infracciones_confirmadas",
                    to=settings.AUTH_USER_MODEL,
                )),
                ("administrador", models.ForeignKey(
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name="infracciones_revisadas",
                    to=settings.AUTH_USER_MODEL,
                )),
            ],
            options={
                "db_table": "infracciones",
                "ordering": ["-fecha_confirmacion", "-pk"],
                "indexes": [models.Index(fields=["usuario", "fecha_confirmacion"], name="infraccion_usuario_fecha_idx")],
                "constraints": [
                    models.UniqueConstraint(fields=("tipo", "objeto_id", "version"), name="infraccion_hecho_unico")
                ],
            },
        )
    ]
