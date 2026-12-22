from django.core.management.base import BaseCommand, CommandError
from django.db.models import F, Sum
from django.db.models.functions import Coalesce

from apps.inventory.models import Stock


class Command(BaseCommand):
    help = "Comprueba que cada saldo coincida con la suma de sus movimientos. No cambia nada."

    def handle(self, *args, **options):
        stocks = Stock.objects.annotate(total=Coalesce(Sum("product__movements__delta"), 0))
        wrong = stocks.exclude(quantity=F("total")).values_list("product__sku", "quantity", "total")
        for sku, quantity, total in wrong:
            self.stderr.write(f"{sku}: saldo {quantity}, movimientos {total}")
        if wrong:
            raise CommandError(f"{len(wrong)} productos no cuadran.")
        self.stdout.write(f"{stocks.count()} saldos correctos.")
