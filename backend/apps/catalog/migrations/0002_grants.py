from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("catalog", "0001_initial")]
    # El historial de precios queda, a propósito, sin UPDATE ni DELETE.
    operations = [
        migrations.RunSQL(
            "GRANT UPDATE ON catalog_category, catalog_product TO inventario_app",
            "REVOKE UPDATE ON catalog_category, catalog_product FROM inventario_app",
        )
    ]
