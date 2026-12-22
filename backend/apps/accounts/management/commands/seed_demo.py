import os
import secrets

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.accounts.models import Role, User

DEMO_USERS = {
    "demo.admin": ("Demostración Administrador", "admin"),
    "demo.supervisor": ("Demostración Supervisor", "supervisor"),
    "demo.inventario": ("Demostración Inventario", "inventario"),
    "demo.cajero": ("Demostración Cajero", "cajero"),
}


class Command(BaseCommand):
    help = "Crea un usuario ficticio por rol, con contraseñas aleatorias. No usar en producción."

    @transaction.atomic
    def handle(self, *args, **options):
        if os.environ.get("ALLOW_DEMO_DATA") != "1":
            raise CommandError("Define ALLOW_DEMO_DATA=1 para confirmar que no es producción.")
        for username, (name, role) in DEMO_USERS.items():
            if User.objects.filter(username=username).exists():
                self.stdout.write(f"{username}: ya existe, sin cambios")
                continue
            password = secrets.token_urlsafe(12)
            user = User(username=username, display_name=name, role=Role.objects.get(pk=role))
            user.set_password(password)
            user.save()
            self.stdout.write(f"{username}: {password}")
