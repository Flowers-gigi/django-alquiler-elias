from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("tienda", "0015_metodopago_alquiler_metodo_pago"),
    ]

    operations = [
        migrations.AddField(
            model_name="alquiler",
            name="fecha_pago",
            field=models.DateField(blank=True, null=True),
        ),
    ]
