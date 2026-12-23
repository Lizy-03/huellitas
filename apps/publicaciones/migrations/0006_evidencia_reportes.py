from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("publicaciones","0005_reportepublicacion")]
    operations = [
        migrations.AddField(model_name="reportepublicacion",name="version",field=models.CharField(max_length=64,blank=True,default="")),
        migrations.AddField(model_name="reportepublicacion",name="evidencia",field=models.JSONField(default=dict,blank=True)),
        migrations.AlterField(model_name="reportepublicacion",name="motivo",field=models.CharField(max_length=30,choices=[
            ("informacion_falsa","Información falsa o engañosa"),
            ("contenido_inapropiado","Contenido inapropiado"),
            ("posible_estafa","Posible estafa o cobro indebido"),
            ("duplicada","Publicación duplicada"),
            ("maltrato","Maltrato animal o situación de riesgo"),
            ("seguridad_encuentro","Incidente de seguridad durante la coordinación o el encuentro"),
            ("otro","Otro motivo"),
        ])),
        migrations.RemoveConstraint(model_name="reportepublicacion",name="reporte_publicacion_reportante_unico"),
        migrations.AddConstraint(model_name="reportepublicacion",constraint=models.UniqueConstraint(fields=("publicacion","reportante","version"),name="reporte_publicacion_version_unico")),
    ]
