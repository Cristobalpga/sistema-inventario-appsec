from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from apps.accounts.services import create_admin_from_console


class Command(BaseCommand):
    help = "Crea un administrador y muestra un código de un solo uso para fijar su contraseña."

    def add_arguments(self, parser):
        parser.add_argument("username")
        parser.add_argument("--name", default="Administración")

    def handle(self, *args, **options):
        try:
            user, code = create_admin_from_console(options["username"], options["name"])
        except ValidationError as error:
            raise CommandError(" ".join(error.messages)) from error
        self.stdout.write(f"Usuario: {user.username}")
        self.stdout.write(f"Código (caduca en 30 minutos): {code}")
        self.stdout.write("Úsalo en /restablecer/ para fijar la contraseña.")
