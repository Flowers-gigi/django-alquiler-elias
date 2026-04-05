from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("tienda", "0016_alquiler_fecha_pago"),
    ]

    operations = [
        migrations.AddField(
            model_name="alquiler",
            name="estado",
            field=models.CharField(
                choices=[("pendiente", "Pendiente"), ("pagado", "Pagado"), ("anulado", "Anulado")],
                default="pendiente",
                max_length=10,
            ),
        ),
    ]
