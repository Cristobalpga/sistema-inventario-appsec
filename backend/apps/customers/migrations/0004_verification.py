from django.db import migrations, models
from django.utils import timezone

from apps.customers.national_id import national_id_index


def fill(apps, schema_editor):
    """Los clientes que ya existían los dio de alta la empresa: se consideran verificados."""
    for customer in apps.get_model("customers", "Customer").objects.all():
        customer.national_id_index = national_id_index(customer.national_id)
        customer.verified_at = timezone.now()
        customer.save(update_fields=["national_id_index", "verified_at"])


class Migration(migrations.Migration):
    dependencies = [("customers", "0003_portal_account")]
    operations = [
        migrations.AddField(
            "customer",
            "national_id_index",
            models.CharField(max_length=64, editable=False, db_index=True, null=True),
        ),
        migrations.AddField("customer", "verified_at", models.DateTimeField(null=True)),
        migrations.RunPython(fill, migrations.RunPython.noop),
        # El nombre y la cédula siguen sin poder modificarse desde la aplicación.
        migrations.RunSQL(
            "GRANT UPDATE (phone, address, verified_at) ON customers_customer TO inventario_app;",
            "REVOKE UPDATE (phone, address, verified_at) ON customers_customer"
            " FROM inventario_app;",
        ),
    ]
