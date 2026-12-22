from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("customers", "0005_verified_id_unique")]
    operations = [
        # La tarjeta es el único dato que se borra de verdad: conservarla sin uso solo añade riesgo.
        # `customer_id` queda fuera: una tarjeta no puede pasar a otro cliente.
        migrations.RunSQL(
            "GRANT UPDATE (brand, holder, number, last_four, expiry), DELETE"
            " ON customers_card TO inventario_app;",
            "REVOKE UPDATE (brand, holder, number, last_four, expiry), DELETE"
            " ON customers_card FROM inventario_app;",
        ),
    ]
