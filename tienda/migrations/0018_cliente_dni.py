from django.db import migrations, models
import django.core.validators


def poblar_dni_clientes(apps, schema_editor):
    Cliente = apps.get_model("tienda", "Cliente")
    for index, cliente in enumerate(Cliente.objects.order_by("id"), start=1):
        cliente.dni = f"{index:08d}"
        cliente.save(update_fields=["dni"])


class Migration(migrations.Migration):

    dependencies = [
        ("tienda", "0017_alquiler_estado"),
    ]

    operations = [
        migrations.AddField(
            model_name="cliente",
            name="dni",
            field=models.CharField(
                blank=True,
                max_length=8,
                null=True,
                validators=[django.core.validators.RegexValidator(r"^\d{8}$", "El DNI debe tener exactamente 8 dígitos.")],
            ),
        ),
        migrations.RunPython(poblar_dni_clientes, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="cliente",
            name="dni",
            field=models.CharField(
                max_length=8,
                unique=True,
                validators=[django.core.validators.RegexValidator(r"^\d{8}$", "El DNI debe tener exactamente 8 dígitos.")],
            ),
        ),
    ]
