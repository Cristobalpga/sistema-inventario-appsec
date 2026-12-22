import os
import secrets
import uuid
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.accounts.models import Role, User
from apps.catalog.models import Category, Product
from apps.catalog.services import create_category, create_product
from apps.inventory.models import StockMovement
from apps.inventory.services import register_movement, set_minimum

DEMO_USERS = {
    "demo.admin": ("Demostración Administrador", "admin"),
    "demo.supervisor": ("Demostración Supervisor", "supervisor"),
    "demo.inventario": ("Demostración Inventario", "inventario"),
    "demo.cajero": ("Demostración Cajero", "cajero"),
}
DEMO_PRODUCTS = [
    ("DEMO-CAF-250", "Café molido 250 g", "Demostración: alimentos", "4.50", "10", 40),
    ("DEMO-ARR-1K", "Arroz 1 kg", "Demostración: alimentos", "1.80", "0", 120),
    ("DEMO-JAB-01", "Jabón de manos", "Demostración: limpieza", "2.35", "21", 5),
    ("DEMO-CUA-A5", "Cuaderno A5", "Demostración: papelería", "3.20", "21", 25),
]


class Command(BaseCommand):
    help = "Crea usuarios y productos ficticios. No usar en producción."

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
        self._products(
            User.objects.get(username="demo.admin"), User.objects.get(username="demo.inventario")
        )

    def _products(self, actor, stock_keeper):
        for sku, name, category_name, price, tax_rate, quantity in DEMO_PRODUCTS:
            if Product.objects.filter(sku=sku).exists():
                continue
            category = Category.objects.filter(name=category_name).first() or create_category(
                actor, name=category_name
            )
            product = create_product(
                actor,
                sku=sku,
                name=name,
                description="Producto ficticio.",
                category=category,
                price=Decimal(price),
                tax_rate=Decimal(tax_rate),
            )
            register_movement(
                stock_keeper,
                product,
                kind=StockMovement.Kind.ENTRY,
                quantity=quantity,
                reason=StockMovement.Reason.INITIAL,
                request_key=uuid.uuid4(),
            )
            set_minimum(actor, product, 10)
            self.stdout.write(f"{sku}: creado con {quantity} unidades")
