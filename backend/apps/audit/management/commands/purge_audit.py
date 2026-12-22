from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.utils import ProgrammingError
from django.utils import timezone

from apps.audit.models import AuditEvent
from apps.audit.services import record


def cutoff(now, months: int):
    """Mismo día y hora, `months` meses antes. Del 29 al 31 se usa el 28, que existe siempre."""
    total = now.year * 12 + now.month - 1 - months
    return now.replace(year=total // 12, month=total % 12 + 1, day=min(now.day, 28))


class Command(BaseCommand):
    help = (
        "Elimina la auditoría más antigua que el plazo de retención. Sin --apply solo la cuenta. "
        "La cuenta de la aplicación no puede ejecutarlo: requiere la propietaria."
    )

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true", help="Elimina de forma irreversible.")

    @transaction.atomic
    def handle(self, *args, **options):
        limit = cutoff(timezone.now(), settings.AUDIT_RETENTION_MONTHS)
        old = AuditEvent.objects.filter(created_at__lt=limit)
        if not options["apply"]:
            self.stdout.write(f"{old.count()} eventos anteriores al {limit:%Y-%m-%d}. Sin cambios.")
            return
        try:
            with transaction.atomic():
                deleted, _ = old.delete()
        except ProgrammingError as error:
            raise CommandError("Esta cuenta de base de datos no puede eliminarlos.") from error
        if deleted:
            record("audit.purged", deleted=deleted, before=limit.isoformat())
        self.stdout.write(f"{deleted} eventos anteriores al {limit:%Y-%m-%d} eliminados.")
