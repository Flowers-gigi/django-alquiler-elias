from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("tienda", "0012_categoria_is_active_pelicula_is_active"),
    ]

    operations = [
        migrations.AddConstraint(
            model_name="alquiler",
            constraint=models.UniqueConstraint(
                fields=("cliente", "pelicula", "fecha_alquiler"),
                name="unique_alquiler_cliente_pelicula_fecha",
            ),
        ),
    ]
