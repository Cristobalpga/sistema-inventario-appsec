"""Carreras reales: varias conexiones a PostgreSQL a la vez."""

import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from threading import Barrier, Event

import pytest
from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.test import Client

from apps.accounts import services
from apps.accounts.models import Role, User, UserSession
from apps.catalog import services as catalog
from apps.catalog.models import Category, Product
from apps.inventory import services as inventory
from apps.inventory.models import AdjustmentRequest, Stock, StockMovement
from apps.sales import services as sales
from apps.sales.models import Sale, SaleVoid
from conftest import PASSWORD, expected_total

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


def movement(actor, product, kind, quantity, key=None):
    reason = "purchase" if kind == "entry" else "damaged"
    return lambda: inventory.register_movement(
        actor, product, kind=kind, quantity=quantity, reason=reason, request_key=key or uuid.uuid4()
    )


def test_simultaneous_exits_never_oversell(make_user, make_product):
    actor, product = make_user("inventario"), make_product(quantity=5)
    results = race(*[movement(actor, product, "exit", 1) for _ in range(12)])
    assert results.count(True) == 5
    assert Stock.objects.get(product=product).quantity == 0
    balances = StockMovement.objects.order_by("id").values_list("balance", flat=True)
    assert list(balances) == [4, 3, 2, 1, 0]


def test_simultaneous_entries_and_exits_lose_nothing(make_user, make_product):
    actor, product = make_user("inventario"), make_product(quantity=100)
    exits = [movement(actor, product, "exit", 3) for _ in range(6)]
    entries = [movement(actor, product, "entry", 5) for _ in range(6)]
    assert all(race(*exits, *entries))
    assert Stock.objects.get(product=product).quantity == 100 - 18 + 30


def test_a_repeated_form_moves_stock_once(make_user, make_product):
    actor, product, key = make_user("inventario"), make_product(), uuid.uuid4()
    assert all(race(*[movement(actor, product, "entry", 7, key)] * 6))
    assert StockMovement.objects.count() == 1
    assert Stock.objects.get(product=product).quantity == 7


def test_an_adjustment_is_applied_once(make_user, make_product, make_adjustment):
    product = make_product(quantity=10)
    adjustment = make_adjustment(product, delta=-4)
    approvers = [make_user("supervisor"), make_user("admin"), make_user("supervisor")]
    results = race(
        *[lambda a=a: inventory.approve_adjustment(a, adjustment) for a in approvers],
        lambda: inventory.reject_adjustment(approvers[0], adjustment, note="No"),
    )
    assert results.count(True) == 1
    adjustment.refresh_from_db()
    applied = adjustment.status == AdjustmentRequest.Status.APPROVED
    assert Stock.objects.get(product=product).quantity == (6 if applied else 10)
    assert StockMovement.objects.count() == int(applied)


def test_only_one_pending_adjustment_per_product(make_user, make_product):
    product = make_product(quantity=10)
    actors = [make_user("inventario") for _ in range(3)]
    results = race(
        *[
            lambda a=a: inventory.request_adjustment(
                a, product, expected=10, counted=9, reason="Conteo"
            )
            for a in actors
        ]
    )
    assert results == [False, False, True]


def test_requesting_while_approving_does_not_deadlock(make_user, make_product, monkeypatch):
    """Regresión: ambas operaciones deben bloquear primero el saldo."""
    keeper, supervisor = make_user("inventario"), make_user("supervisor")
    product = make_product(quantity=10)
    values = {"expected": 10, "counted": 9, "reason": "Conteo"}
    pending = inventory.request_adjustment(keeper, product, **values)
    original = inventory._lock_stock

    def slow_lock(product):
        stock = original(product)
        time.sleep(0.4)
        return stock

    def approve():
        time.sleep(0.2)
        return inventory.approve_adjustment(supervisor, pending)

    monkeypatch.setattr(inventory, "_lock_stock", slow_lock)
    assert race(lambda: inventory.request_adjustment(keeper, product, **values), approve) == [
        False,
        True,
    ]
    assert Stock.objects.get(product=product).quantity == 9


def sell(cashier, quantities, key=None):
    total = expected_total(quantities)
    return lambda: sales.register_sale(
        cashier,
        quantities,
        discount_rate=Decimal(0),
        expected_total=total,
        request_key=key or uuid.uuid4(),
    )


def test_int_01_parallel_sales_never_oversell(make_user, make_product):
    product = make_product(quantity=5)
    cashiers = [make_user() for _ in range(3)]
    results = race(*[sell(cashiers[n % 3], {product.pk: 1}) for n in range(12)])
    assert results.count(True) == 5
    assert Sale.objects.count() == StockMovement.objects.count() == 5
    assert Stock.objects.get(product=product).quantity == 0


def test_int_01_crossed_sales_do_not_deadlock(make_user, make_product):
    first, second = make_product(quantity=50), make_product(quantity=50)
    cashier = make_user()
    one_way, other_way = {first.pk: 1, second.pk: 1}, {second.pk: 1, first.pk: 1}
    assert all(race(*[sell(cashier, one_way), sell(cashier, other_way)] * 6))
    assert set(Stock.objects.values_list("quantity", flat=True)) == {38}


def test_int_01_a_failed_line_reverts_the_whole_sale(make_user, make_product):
    plenty, scarce = make_product(quantity=20), make_product(quantity=2)
    cashier = make_user()
    results = race(*[sell(cashier, {plenty.pk: 3, scarce.pk: 1}) for _ in range(5)])
    assert results.count(True) == 2
    assert Stock.objects.get(product=plenty).quantity == 14


def test_int_02_a_repeated_sale_is_registered_once(make_user, make_product):
    product, cashier, key = make_product(quantity=10), make_user(), uuid.uuid4()
    assert all(race(*[sell(cashier, {product.pk: 2}, key)] * 8))
    assert Sale.objects.count() == 1
    assert Stock.objects.get(product=product).quantity == 8


def test_int_02_one_key_with_different_contents_registers_one(make_user, make_product):
    first, second, cashier = make_product(quantity=9), make_product(quantity=9), make_user()
    key = uuid.uuid4()
    results = race(sell(cashier, {first.pk: 1}, key), sell(cashier, {second.pk: 1}, key))
    assert results == [False, True]
    assert Sale.objects.count() == StockMovement.objects.count() == 1


def test_a_sale_is_voided_once(make_user, make_product, make_sale):
    product = make_product(quantity=10)
    sale = make_sale(product, 4)
    actors = [make_user("supervisor"), make_user("admin")] * 3
    results = race(*[lambda a=a: sales.void_sale(a, sale, reason="Error") for a in actors])
    assert results.count(True) == 1
    assert SaleVoid.objects.count() == 1
    assert Stock.objects.get(product=product).quantity == 10


def test_sales_and_catalog_changes_do_not_deadlock(admin, make_user, make_product):
    product, cashier = make_product(quantity=50), make_user()
    race(
        *[sell(cashier, {product.pk: 1}) for _ in range(5)],
        *[
            lambda n=n: catalog.change_price(
                admin, product, price=Decimal(20 + n), tax_rate=Decimal(21)
            )
            for n in range(3)
        ],
        lambda: catalog.set_product_active(admin, product, False),
    )
    for sale in Sale.objects.prefetch_related("lines"):
        assert sale.total == sum(line.total for line in sale.lines.all())
    assert Stock.objects.get(product=product).quantity == 50 - Sale.objects.count()


def test_a_busy_database_answers_503_and_saves_nothing(make_user, make_product, sign_in):
    """Regresión: esperar demasiado un bloqueo terminaba en un error 500."""
    product, keeper = make_product(quantity=5), make_user("inventario")
    client = sign_in(keeper)
    data = {"quantity": "1", "reason": "damaged", "request_key": uuid.uuid4()}
    url = f"/existencias/{product.pk}/salida/"
    with connection.cursor() as cursor:
        cursor.execute("SET lock_timeout = '100ms'")
    try:
        held, release = Event(), Event()

        def hold():
            with transaction.atomic():
                Stock.objects.select_for_update().get(product=product)
                held.set()
                release.wait(10)
            connection.close()

        with ThreadPoolExecutor(1) as pool:
            pool.submit(hold)
            assert held.wait(10)
            response = client.post(url, data)
            release.set()
    finally:
        with connection.cursor() as cursor:
            cursor.execute("RESET lock_timeout")
    assert (response.status_code, response["Retry-After"]) == (503, "5")
    assert "ocupado" in response.content.decode()
    assert Stock.objects.get(product=product).quantity == 5
    # Repetir el mismo formulario funciona.
    assert client.post(url, data).status_code == 302


def test_simultaneous_logins_leave_one_session(make_user):
    user = make_user()
    clients = [Client() for _ in range(4)]
    data = {"identifier": user.username, "password": PASSWORD}
    race(*[lambda client=client: client.post("/entrar/", data) for client in clients])
    assert UserSession.objects.filter(user=user).count() == 1
    assert [client.get("/").status_code for client in clients].count(200) == 1
