from django.db import migrations


def open_stocks(apps, schema_editor):
    """Los productos creados antes de este módulo empiezan sin existencias."""
    Product = apps.get_model("catalog", "Product")
    Stock = apps.get_model("inventory", "Stock")
    products = Product.objects.filter(stock=None).values_list("pk", flat=True)
    Stock.objects.bulk_create(Stock(product_id=pk) for pk in products)


class Migration(migrations.Migration):
    dependencies = [("inventory", "0001_initial")]
    # Los movimientos quedan, a propósito, sin UPDATE ni DELETE.
    operations = [
        migrations.RunPython(open_stocks, migrations.RunPython.noop),
        migrations.RunSQL(
            "GRANT UPDATE ON inventory_stock, inventory_adjustmentrequest TO inventario_app",
            "REVOKE UPDATE ON inventory_stock, inventory_adjustmentrequest FROM inventario_app",
        ),
    ]
