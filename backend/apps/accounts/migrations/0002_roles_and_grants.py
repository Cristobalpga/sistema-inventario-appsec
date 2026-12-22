from django.db import migrations

ROLES = {
    "admin": "Administrador",
    "supervisor": "Supervisor",
    "inventario": "Inventario",
    "cajero": "Cajero",
}

# Copia fija de la matriz aprobada. Los permisos del Administrador están en el código.
GRANTS = {
    "supervisor": [
        "catalog.view",
        "stock.view",
        "movements.view",
        "adjustments.view",
        "adjustments.approve",
        "sales.view_own",
        "sales.view_all",
        "sales.create",
        "sales.void",
        "reports_sales.view",
        "reports_sales.export",
        "reports_inventory.view",
        "reports_inventory.export",
    ],
    "inventario": [
        "catalog.view",
        "catalog.view_inactive",
        "catalog.create",
        "catalog.update",
        "catalog.deactivate",
        "prices.update",
        "stock.view",
        "movements.view",
        "movements.create",
        "adjustments.view",
        "adjustments.create",
        "reports_inventory.view",
        "reports_inventory.export",
    ],
    "cajero": ["catalog.view", "stock.view", "sales.view_own", "sales.create"],
}

FORWARD = """
GRANT UPDATE ON accounts_user, accounts_role, accounts_onetimecode TO inventario_app;
GRANT UPDATE, DELETE ON accounts_usersession, axes_accessattempt TO inventario_app;
GRANT DELETE ON accounts_rolepermission, axes_accessattemptexpiration TO inventario_app;
"""
REVERSE = """
REVOKE UPDATE ON accounts_user, accounts_role, accounts_onetimecode FROM inventario_app;
REVOKE UPDATE, DELETE ON accounts_usersession, axes_accessattempt FROM inventario_app;
REVOKE DELETE ON accounts_rolepermission, axes_accessattemptexpiration FROM inventario_app;
"""


def create_roles(apps, schema_editor):
    Role = apps.get_model("accounts", "Role")
    RolePermission = apps.get_model("accounts", "RolePermission")
    for code, name in ROLES.items():
        Role.objects.create(code=code, name=name)
    RolePermission.objects.bulk_create(
        RolePermission(role_id=role, codename=codename)
        for role, codenames in GRANTS.items()
        for codename in codenames
    )


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0001_initial"),
        ("axes", "0010_accessattemptexpiration"),
    ]
    operations = [
        migrations.RunPython(create_roles, migrations.RunPython.noop),
        migrations.RunSQL(FORWARD, REVERSE),
    ]
