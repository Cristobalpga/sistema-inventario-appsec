import os
import re
import secrets
import uuid
from decimal import Decimal
from itertools import count

import pytest
from django.db import connection
from django.test import Client
from django.utils import timezone

from apps.accounts.models import Role, User
from apps.catalog.models import Category, Product
from apps.customers.models import Card, Customer
from apps.inventory import services as inventory
from apps.inventory.models import Stock
from apps.sales.pricing import quote
from apps.sales.services import register_sale

# Distinta en cada ejecución: no hay contraseñas escritas en el código. Pasa por el entorno
# porque pytest carga este archivo más de una vez en el mismo proceso.
PASSWORD = os.environ.setdefault("TEST_PASSWORD", f"Prueba-{secrets.token_urlsafe(12)}")
ROLES = ("admin", "supervisor", "inventario", "cajero")


@pytest.fixture(autouse=True)
def _least_privilege(request):
    """Las pruebas usan los privilegios reales de la aplicación, no los de un superusuario."""
    marker = request.node.get_closest_marker("django_db")
    if marker is None or marker.kwargs.get("transaction"):
        yield
        return
    request.getfixturevalue("db")
    with connection.cursor() as cursor:
        cursor.execute("SET LOCAL ROLE inventario_app")
    yield


@pytest.fixture
def make_user(request):
    sequence = count(1)

    def create(role="cajero", **fields):
        number = next(sequence)
        user = User(
            username=fields.pop("username", f"{role}{number}"),
            display_name=fields.pop("display_name", f"Persona {number}"),
            role=Role.objects.get(pk=role),
            **fields,
        )
        user.set_password(PASSWORD)
        user.save()
        return user

    return create


@pytest.fixture
def make_product():
    sequence = count(1)

    def create(**fields):
        number = next(sequence)
        category = fields.pop("category", None) or Category.objects.create(name=f"Cat {number}")
        values = {"price": Decimal("10.00"), "tax_rate": Decimal("21.00")} | fields
        quantity, minimum = values.pop("quantity", 0), values.pop("minimum", 0)
        product = Product.objects.create(
            sku=values.pop("sku", f"SKU-{number}"),
            name=values.pop("name", f"Producto {number}"),
            category=category,
            **values,
        )
        Stock.objects.create(product=product, quantity=quantity, minimum=minimum)
        return product

    return create


@pytest.fixture
def make_adjustment(make_user):
    def create(product, actor=None, delta=-1):
        actor = actor or make_user("inventario")
        expected = Stock.objects.get(product=product).quantity
        counted = expected + delta
        return inventory.request_adjustment(
            actor, product, expected=expected, counted=counted, reason="Conteo mensual"
        )

    return create


def expected_total(quantities, discount_rate=Decimal(0)):
    products = Product.objects.filter(pk__in=quantities)
    return quote(products, quantities, discount_rate).total


@pytest.fixture
def make_sale(make_user):
    def create(product, quantity=1, cashier=None, discount_rate=Decimal(0), **extra):
        quantities = {product.pk: quantity}
        return register_sale(
            cashier or make_user("cajero"),
            quantities,
            discount_rate=discount_rate,
            expected_total=expected_total(quantities, discount_rate),
            request_key=uuid.uuid4(),
            **extra,
        )

    return create


@pytest.fixture
def make_customer():
    """Cliente ficticio con una tarjeta de prueba."""
    sequence = count(1)

    def create(user=None, *, verified=True):
        number = next(sequence)
        customer = Customer.objects.create(
            name=f"Cliente {number}",
            username=user.username if user else f"comprador{number}",
            user=user,
            national_id=f"0-900-000{number}",
            phone=f"+507 0000-000{number}",
            address=f"Calle Ficticia {number}",
            verified_at=timezone.now() if verified else None,
        )
        Card.objects.create(
            customer=customer,
            brand="Visa",
            holder=customer.name,
            number="4111111111111111",
            last_four=f"111{number}",
            expiry="12/30",
        )
        return customer

    return create


@pytest.fixture
def sign_in():
    def enter(user, **options):
        client = Client(**options)
        response = client.post("/entrar/", {"identifier": user.username, "password": PASSWORD})
        assert response.status_code == 302, response.content.decode()
        return client

    return enter


@pytest.fixture
def admin(make_user):
    return make_user("admin")


@pytest.fixture
def admin_client(admin, sign_in):
    return sign_in(admin)


def shown_code(response) -> str:
    return re.search(r'class="secret">([^<]+)<', response.content.decode())[1]
