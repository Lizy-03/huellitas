from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("mensajeria","0001_initial")]
    operations = [
        migrations.CreateModel(name="ImagenMensaje",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("contenido",models.BinaryField(editable=False)),
            ("mensaje",models.OneToOneField(on_delete=django.db.models.deletion.PROTECT,related_name="imagen_privada",to="mensajeria.mensaje")),
        ],options={"db_table":"imagenes_mensajes"}),
    ]
