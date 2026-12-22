import os
import secrets
import uuid
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import Role, User
from apps.accounts.permissions import CUSTOMER
from apps.catalog.models import Category, Product
from apps.catalog.services import create_category, create_product
from apps.customers.models import Card, Customer
from apps.inventory.models import StockMovement
from apps.inventory.services import register_movement, set_minimum
from apps.sales.models import Sale
from apps.sales.pricing import quote
from apps.sales.services import register_sale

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

# Datos inventados. Las cédulas y los teléfonos usan prefijos que no se asignan, y las tarjetas son
# los números de prueba que publican las propias marcas: no pertenecen a nadie.
DEMO_CUSTOMERS = [
    ("María Pérez", "maria.perez", "0-900-0001", "+507 0000-0001",
     "Calle Ficticia 1, Ciudad Ejemplo", "Visa", "4111111111111111", "12/30"),
    ("José González", "jose.gonzalez", "0-900-0002", "+507 0000-0002",
     "Avenida Imaginaria 22, Ciudad Ejemplo", "Mastercard", "5555555555554444",
     "08/29"),
    ("Ana Rodríguez", "ana.rodriguez", "0-900-0003", "+507 0000-0003",
     "Calle Inventada 15, Villa Muestra", "American Express", "378282246310005",
     "03/31"),
    ("Carlos Martínez", "carlos.martinez", "0-900-0004", "+507 0000-0004",
     "Paseo Modelo 8, Villa Muestra", "Visa", "4012888888881881", "05/28"),
    ("Laura Castillo", "laura.castillo", "0-900-0005", "+507 0000-0005",
     "Vía Simulada 40, Puerto Prueba", "Discover", "6011111111111117", "10/29"),
]  # fmt: skip


class Command(BaseCommand):
    help = "Crea usuarios, clientes y productos ficticios. No usar en producción."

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
        self._sale(User.objects.get(username="demo.cajero"))
        self._customers()
        self._accounts()
        self._purchases(User.objects.get(username="demo.cajero"))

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

    def _sale(self, cashier):
        if cashier.sales.exists():
            return
        products = list(Product.objects.filter(sku__startswith="DEMO-", is_active=True)[:2])
        quantities = {product.pk: 2 for product in products}
        discount_rate = Decimal(5)
        sale = register_sale(
            cashier,
            quantities,
            discount_rate=discount_rate,
            expected_total=quote(products, quantities, discount_rate).total,
            request_key=uuid.uuid4(),
        )
        self.stdout.write(f"{sale}: creada")

    def _purchases(self, cashier):
        """Dos compras por cliente: una en efectivo y otra por transferencia."""
        products = list(Product.objects.filter(sku__in=["DEMO-ARR-1K", "DEMO-CAF-250"]))
        for number, (_, username, *_) in enumerate(DEMO_CUSTOMERS, start=1):
            customer = Customer.objects.get(username=username)
            for transfer in (None, f"TRF-DEMO-{100 + number:06}"):
                # Clave fija: repetir el comando no repite la compra.
                key = uuid.uuid5(uuid.NAMESPACE_URL, f"compra:{username}:{transfer}")
                if cashier.sales.filter(request_key=key).exists():
                    continue
                items = products if transfer else products[:1]
                quantities = {product.pk: 1 for product in items}
                try:
                    sale = register_sale(
                        cashier,
                        quantities,
                        discount_rate=Decimal(0),
                        expected_total=quote(items, quantities, Decimal(0)).total,
                        request_key=key,
                        payment_method=(Sale.Payment.TRANSFER if transfer else Sale.Payment.CASH),
                        customer=customer,
                    )
                except ValidationError as error:
                    self.stdout.write(f"Compra de {username} omitida: {' '.join(error.messages)}")
                else:
                    self.stdout.write(f"{sale}: compra de {username}")

    def _accounts(self):
        role = Role.objects.get(pk=CUSTOMER)
        for customer in Customer.objects.filter(
            username__in=[entry[1] for entry in DEMO_CUSTOMERS], user=None
        ):
            if User.objects.filter(username=customer.username).exists():
                self.stdout.write(f"{customer.username}: el usuario ya existe; no se vincula")
                continue
            password = secrets.token_urlsafe(12)
            user = User(username=customer.username, display_name=customer.name, role=role)
            user.set_password(password)
            user.save()
            customer.user = user
            customer.save(update_fields=["user"])
            self.stdout.write(f"{customer.username}: {password}")

    def _customers(self):
        for name, username, national_id, phone, address, *card in DEMO_CUSTOMERS:
            if Customer.objects.filter(username=username).exists():
                continue
            brand, number, expiry = card
            customer = Customer.objects.create(
                name=name,
                username=username,
                national_id=national_id,
                phone=phone,
                address=address,
                verified_at=timezone.now(),
            )
            Card.objects.create(
                customer=customer,
                brand=brand,
                holder=name,
                number=number,
                last_four=number[-4:],
                expiry=expiry,
            )
            self.stdout.write(f"{username}: cliente creado")
