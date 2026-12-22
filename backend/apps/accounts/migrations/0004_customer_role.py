from django.db import migrations


def create_role(apps, schema_editor):
    # Sin permisos en la base: los de este rol son fijos y están en el código.
    apps.get_model("accounts", "Role").objects.get_or_create(
        code="cliente", defaults={"name": "Cliente"}
    )


class Migration(migrations.Migration):
    dependencies = [("accounts", "0003_role_max_discount")]
    operations = [migrations.RunPython(create_role, migrations.RunPython.noop)]
