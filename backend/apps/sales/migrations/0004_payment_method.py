from django.db import migrations, models


def fill(apps, schema_editor):
    sales = apps.get_model("sales", "Sale").objects.filter(transfer_number__isnull=False)
    sales.update(payment_method="transfer")


class Migration(migrations.Migration):
    dependencies = [("sales", "0003_customer")]
    operations = [
        migrations.AddField(
            "sale",
            "payment_method",
            models.CharField(
                "medio de pago",
                max_length=10,
                choices=[("cash", "Efectivo"), ("transfer", "Transferencia")],
                default="cash",
            ),
        ),
        migrations.AddField(
            "sale", "transfer_index", models.CharField(max_length=64, null=True, unique=True)
        ),
        migrations.RunPython(fill, migrations.RunPython.noop),
        migrations.AddConstraint(
            "sale",
            models.CheckConstraint(
                condition=models.Q(payment_method="cash", transfer_number__isnull=True)
                | models.Q(payment_method="transfer", transfer_number__isnull=False),
                name="sale_payment_consistent",
            ),
        ),
    ]
