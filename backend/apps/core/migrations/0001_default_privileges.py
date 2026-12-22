from django.db import migrations

# La cuenta de la aplicación solo recibe SELECT e INSERT sobre las tablas nuevas.
# UPDATE y DELETE se conceden tabla por tabla en la migración que los necesite, de modo
# que olvidar un permiso produce un error visible y no un acceso excesivo.
FORWARD = """
GRANT SELECT ON django_migrations TO inventario_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT ON TABLES TO inventario_app;
"""
REVERSE = """
ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE SELECT, INSERT ON TABLES FROM inventario_app;
REVOKE SELECT ON django_migrations FROM inventario_app;
"""


class Migration(migrations.Migration):
    initial = True
    dependencies = []
    # Los privilegios predeterminados solo afectan a tablas creadas después.
    run_before = [
        ("contenttypes", "0001_initial"),
        ("auth", "0001_initial"),
        ("axes", "0001_initial"),
        ("accounts", "0001_initial"),
        ("audit", "0001_initial"),
    ]
    operations = [migrations.RunSQL(FORWARD, REVERSE)]
