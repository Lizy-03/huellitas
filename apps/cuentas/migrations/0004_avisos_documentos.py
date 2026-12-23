from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies=[("cuentas","0003_usuario_fecha_solicitud_eliminacion")]
    operations=[
        migrations.AddField(model_name="usuario",name="version_terminos",field=models.CharField(max_length=24,blank=True,default="")),
        migrations.AddField(model_name="usuario",name="version_privacidad",field=models.CharField(max_length=24,blank=True,default="")),
        migrations.AddField(model_name="usuario",name="fecha_lectura_privacidad",field=models.DateTimeField(null=True,blank=True)),
        migrations.CreateModel(name="AvisoCuenta",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("tipo",models.CharField(max_length=20,choices=[("solicitud","Solicitud"),("publicacion","Publicación"),("reporte","Reporte")])),
            ("objeto_id",models.PositiveBigIntegerField(null=True,blank=True)),
            ("titulo",models.CharField(max_length=120)),
            ("texto",models.CharField(max_length=250)),
            ("fecha",models.DateTimeField(auto_now_add=True)),
            ("leida",models.DateTimeField(null=True,blank=True)),
            ("usuario",models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,related_name="avisos_cuenta",to=settings.AUTH_USER_MODEL)),
        ],options={"db_table":"avisos_cuenta","ordering":["-fecha","-pk"],"indexes":[models.Index(fields=["usuario","leida"],name="aviso_usuario_leido_idx")]}),
    ]
