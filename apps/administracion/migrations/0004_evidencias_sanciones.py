from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("administracion", "0003_infraccion"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.CreateModel(
            name="ImagenEvidencia",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("tipo", models.CharField(max_length=20, choices=[("publicacion","Publicación"),("mensaje","Mensaje"),("perfil","Perfil")])),
                ("reporte_id", models.PositiveBigIntegerField()),
                ("clase", models.CharField(max_length=12, choices=[("original","Original"),("adjunta","Adjunta")])),
                ("orden", models.PositiveSmallIntegerField()),
                ("contenido", models.BinaryField(editable=False)),
            ],
            options={"db_table":"imagenes_evidencia", "ordering":["clase","orden"], "constraints":[models.UniqueConstraint(fields=("tipo","reporte_id","clase","orden"),name="imagen_evidencia_unica")]},
        ),
        migrations.CreateModel(
            name="VinculoInfraccion",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("tipo", models.CharField(max_length=20, choices=[("publicacion","Publicación"),("mensaje","Mensaje"),("perfil","Perfil")])),
                ("reporte_id", models.PositiveBigIntegerField()),
                ("objeto_id",models.PositiveBigIntegerField()),
                ("version",models.CharField(max_length=64,blank=True,default="")),
                ("infraccion", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="reportes_vinculados", to="administracion.infraccion")),
            ],
            options={"db_table":"vinculos_infraccion","indexes":[models.Index(fields=["tipo","objeto_id","version"],name="vinculo_hecho_idx")],"constraints":[models.UniqueConstraint(fields=("tipo","reporte_id"),name="vinculo_reporte_unico")]},
        ),
        migrations.CreateModel(
            name="Sancion",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("nivel", models.PositiveSmallIntegerField(choices=[(1,"Advertencia"),(2,"Suspensión de 24 horas"),(3,"Suspensión de 3 días"),(4,"Inhabilitación indefinida")])),
                ("inicio", models.DateTimeField()),
                ("fin", models.DateTimeField(blank=True,null=True)),
                ("levantada_en", models.DateTimeField(blank=True,null=True)),
                ("motivo_levantamiento", models.TextField(max_length=500,blank=True)),
                ("leida_en", models.DateTimeField(blank=True,null=True)),
                ("infraccion", models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, related_name="sancion",to="administracion.infraccion")),
                ("usuario", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="sanciones",to=settings.AUTH_USER_MODEL)),
                ("levantada_por", models.ForeignKey(blank=True,null=True,on_delete=django.db.models.deletion.PROTECT,related_name="sanciones_levantadas",to=settings.AUTH_USER_MODEL)),
            ],
            options={"db_table":"sanciones","ordering":["-inicio","-id"],"indexes":[models.Index(fields=["usuario","levantada_en","fin"],name="sancion_usuario_vigencia_idx")]},
        )
    ]
