"""Carreras reales: varias conexiones a PostgreSQL a la vez."""

from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from threading import Barrier

import pytest
from django.core.exceptions import ValidationError
from django.db import connection

from apps.accounts import services
from apps.accounts.models import Role, User
from apps.catalog import services as catalog
from apps.catalog.models import Category, Product

pytestmark = pytest.mark.django_db(transaction=True, serialized_rollback=True)


def race(*actions):
    barrier = Barrier(len(actions))

    def run(action):
        try:
            with connection.cursor() as cursor:
                cursor.execute("SET ROLE inventario_app")
            barrier.wait(timeout=10)
            action()
            return True
        except ValidationError:
            return False
        finally:
            connection.close()

    with ThreadPoolExecutor(len(actions)) as pool:
        return sorted(pool.map(run, actions))


def test_two_admins_cannot_deactivate_each_other(make_user):
    first, second = make_user("admin"), make_user("admin")
    results = race(
        lambda: services.set_active(first, second, False),
        lambda: services.set_active(second, first, False),
    )
    assert results == [False, True]
    assert User.objects.filter(is_active=True).count() == 1


def test_a_code_is_spent_once(make_user):
    code = services.issue_code(make_user("admin"), make_user())
    results = race(*[lambda: services.redeem_code(code, "Otra-Clave-Larga-77")] * 4)
    assert results == [False, False, False, True]


def test_simultaneous_duplicate_users(make_user):
    admin, role = make_user("admin"), Role.objects.get(pk="cajero")

    def create():
        services.create_user(admin, username="ana", display_name="Ana", email=None, role=role)

    assert race(create, create) == [False, True]


def test_simultaneous_duplicate_skus(make_user):
    admin, category = make_user("admin"), Category.objects.create(name="Bebidas")

    def create():
        catalog.create_product(
            admin,
            sku="CAF-1",
            name="Café",
            description="",
            category=category,
            price=Decimal(1),
            tax_rate=Decimal(0),
        )

    assert race(create, create, create) == [False, False, True]


def test_category_cannot_close_while_a_product_opens(make_user, make_product):
    admin, product = make_user("admin"), make_product(is_active=False)
    results = race(
        lambda: catalog.set_category_active(admin, product.category, False),
        lambda: catalog.set_product_active(admin, product, True),
    )
    assert results == [False, True]
    assert not Product.objects.filter(is_active=True, category__is_active=False).exists()
