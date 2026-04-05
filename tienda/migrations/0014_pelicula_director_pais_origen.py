from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("tienda", "0013_alquiler_unique_constraint"),
    ]

    operations = [
        migrations.AddField(
            model_name="pelicula",
            name="director",
            field=models.CharField(blank=True, max_length=120),
        ),
        migrations.AddField(
            model_name="pelicula",
            name="pais_origen",
            field=models.CharField(blank=True, max_length=80, verbose_name="País de origen"),
        ),
    ]
