"""SEC-04, SEC-09 y SEC-15: importes alterados, ventas ajenas y datos cifrados."""

import re
import uuid
from decimal import Decimal

import pytest
from cryptography.exceptions import InvalidTag
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection, transaction
from django.db.utils import IntegrityError, ProgrammingError

from apps.accounts.models import RolePermission
from apps.audit.models import AuditEvent
from apps.customers.models import Card, Customer
from apps.inventory.models import Stock
from apps.sales import services
from apps.sales.models import Sale, SaleLine, SaleVoid
from conftest import expected_total

pytestmark = pytest.mark.django_db
URL = "/ventas/nueva/"


def request_for(product, quantity=1, **extra):
    data = {"request_key": uuid.uuid4(), "register": "1", f"quantity-{product.pk}": quantity}
    return data | {"expected_total": expected_total({product.pk: quantity})} | extra


@pytest.mark.parametrize("total", ["0.01", "0", "-12.10", "12.09", "99999"])
def test_sec_04_altered_total_is_rejected(make_user, make_product, sign_in, total):
    product = make_product(quantity=5)
    client = sign_in(make_user())
    assert client.post(URL, request_for(product, expected_total=total)).status_code == 400
    assert not Sale.objects.exists()


def test_sec_04_extra_amounts_are_ignored(make_user, make_product, sign_in):
    product, cashier, victim = make_product(quantity=5), make_user(), make_user("supervisor")
    forged = {
        "price": "0.01",
        "unit_price": "0.01",
        f"price-{product.pk}": "0.01",
        "tax_rate": "0",
        "tax": "0",
        "discount": "9",
        "subtotal": "0.01",
        "total": "0.01",
        "cashier": victim.pk,
        "max_discount": "100",
    }
    response = sign_in(cashier).post(URL, request_for(product, **forged))
    assert response.status_code == 302
    sale = Sale.objects.get()
    assert (sale.cashier, sale.discount, sale.total) == (cashier, 0, Decimal("12.10"))
    assert sale.lines.get().unit_price == Decimal("10.00")


@pytest.mark.parametrize(("role", "limit"), [("cajero", 5), ("supervisor", 20)])
def test_sec_04_discount_is_limited_by_role(make_user, make_product, sign_in, role, limit):
    product, user = make_product(quantity=5), make_user(role)
    client = sign_in(user)

    def attempt(rate):
        rate = Decimal(rate)
        total = expected_total({product.pk: 1}, rate)
        data = request_for(product, discount_rate=str(rate), expected_total=total)
        return client.post(URL, data).status_code

    assert attempt(f"{limit}.01") == 400
    assert attempt("100") == 400
    assert attempt(limit) == 302
    assert Sale.objects.count() == 1
    # El servicio repite la comprobación aunque falle el formulario.
    with pytest.raises(ValidationError):
        services.register_sale(
            user,
            {product.pk: 1},
            discount_rate=Decimal(limit + 1),
            expected_total=expected_total({product.pk: 1}, Decimal(limit + 1)),
            request_key=uuid.uuid4(),
        )


def test_sec_09_cashier_cannot_reach_other_sales(make_user, make_product, make_sale, sign_in):
    product, cashier = make_product(quantity=9), make_user()
    own, other = make_sale(product, cashier=cashier), make_sale(product)
    client = sign_in(cashier)
    assert client.get(f"/ventas/{own.public_id}/").status_code == 200
    # Una venta ajena responde igual que una inexistente.
    assert client.get(f"/ventas/{other.public_id}/").status_code == 404
    assert client.get(f"/ventas/{uuid.uuid4()}/").status_code == 404
    queries = ({}, {"number": other.pk}, {"cashier": other.cashier.pk}, {"status": "valid"})
    for query in queries:
        assert other not in client.get("/ventas/", query).context["page"]
    assert client.post(f"/ventas/{own.public_id}/anular/", {"reason": "x"}).status_code == 403


def test_sec_09_every_role(make_user, make_product, make_sale, sign_in):
    sale = make_sale(make_product(quantity=9))
    expected = {"admin": 200, "supervisor": 200, "inventario": 403, "cajero": 404}
    for role, status in expected.items():
        response = sign_in(make_user(role)).get(f"/ventas/{sale.public_id}/")
        assert response.status_code == status, role


def test_sec_09_voiding_respects_the_scope(make_user, make_product, make_sale, sign_in):
    # Un rol mal configurado puede anular, pero no ver las ventas de otros.
    RolePermission.objects.create(role_id="cajero", codename="sales.void")
    sale = make_sale(make_product(quantity=9))
    url = f"/ventas/{sale.public_id}/anular/"
    assert sign_in(make_user()).post(url, {"reason": "x"}).status_code == 404
    assert not SaleVoid.objects.exists()


def test_another_cashier_cannot_replay_a_key(make_user, make_product, sign_in):
    product = make_product(quantity=9)
    data = request_for(product)
    first = sign_in(make_user()).post(URL, data)
    second = sign_in(make_user()).post(URL, data)
    assert first.url != second.url
    assert Sale.objects.count() == 2


def test_nobody_voids_their_own_sale(make_user, make_product, make_sale, sign_in):
    product, supervisor = make_product(quantity=5), make_user("supervisor")
    sale = make_sale(product, 2, supervisor)
    client = sign_in(supervisor)
    assert (
        '<button class="danger">' not in client.get(f"/ventas/{sale.public_id}/").content.decode()
    )
    response = client.post(f"/ventas/{sale.public_id}/anular/", {"reason": "x"})
    assert response.status_code == 403
    assert not SaleVoid.objects.exists()
    assert Stock.objects.get(product=product).quantity == 3
    assert AuditEvent.objects.filter(action="access.denied", actor=supervisor).count() == 1


def test_services_repeat_the_permission_check(make_user, make_product, make_sale):
    product = make_product(quantity=5)
    sale, keeper = make_sale(product), make_user("inventario")
    for actor in (keeper, make_user("admin")):
        with pytest.raises(PermissionDenied):
            make_sale(product, cashier=actor)
    for actor in (keeper, make_user("cajero")):
        with pytest.raises(PermissionDenied):
            services.void_sale(actor, sale, reason="x")


def test_sales_cannot_be_altered(make_user, make_product, make_sale):
    sale = make_sale(make_product(quantity=5))
    services.void_sale(make_user("admin"), sale, reason="x")
    for model, change in (
        (Sale, {"total": 0}),
        (SaleLine, {"tax": 0}),
        (SaleVoid, {"reason": "y"}),
    ):
        for attempt in (
            lambda m=model, c=change: m.objects.update(**c),
            lambda m=model: m.objects.all()._raw_delete("default"),
        ):
            with pytest.raises(ProgrammingError), transaction.atomic():
                attempt()


def test_database_rejects_inconsistent_sales(make_user):
    good = {"discount_rate": 0, "subtotal": 10, "discount": 1, "tax": 2, "total": 11}
    cashier = make_user()
    for change in ({"total": 1}, {"discount": 20, "total": -8}, {"tax": -1, "total": 8}):
        with pytest.raises(IntegrityError), transaction.atomic():
            Sale.objects.create(cashier=cashier, request_key=uuid.uuid4(), **good | change)


def test_texts_are_escaped(make_user, make_product, make_sale, sign_in):
    script = "<script>alert(1)</script>"
    product = make_product(name=script, sku="XSS", quantity=5)
    make_product(name=script, quantity=5)
    sale = make_sale(product)
    client = sign_in(make_user("supervisor"))
    client.post(f"/ventas/{sale.public_id}/anular/", {"reason": script})
    pages = [client.get(f"/ventas/{sale.public_id}/")]
    pages += [
        client.post(URL, {"request_key": uuid.uuid4(), "search": text})
        for text in ("XSS", "<script>")
    ]
    pages.append(client.post(URL, {"request_key": script, f"quantity-{script}": script}))
    for page in pages:
        assert "<script" not in page.content.decode()
    assert "&lt;script&gt;" in pages[0].content.decode()


def test_the_admin_connection_is_not_used():
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_user")
        assert cursor.fetchone() == ("inventario_app",)


def test_sec_15_sensitive_data_is_encrypted_at_rest(make_user, make_product, sign_in):
    product = make_product(quantity=5)
    client = sign_in(make_user("cajero"))
    data = {
        f"quantity-{product.pk}": "1",
        "payment_method": "transfer",
        "expected_total": expected_total({product.pk: 1}),
        "request_key": uuid.uuid4(),
        "register": "1",
    }
    assert client.post("/ventas/nueva/", data).status_code == 302
    # Repetir el envío no repite la venta.
    assert client.post("/ventas/nueva/", data).status_code == 302
    assert Sale.objects.count() == 1
    number = Sale.objects.get().transfer_number
    assert number in client.get("/ventas/").content.decode()

    customer = Customer.objects.create(
        name="Ficticia", username="ficticia", national_id="0-900", phone="0000", address="Calle"
    )
    card = {"brand": "Visa", "holder": "Ficticia", "last_four": "1111", "expiry": "12/30"}
    Card.objects.create(customer=customer, number="4111111111111111", **card)
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT s.transfer_number, c.national_id, c.phone, c.address,"
            " k.number, k.holder, k.brand, k.last_four, k.expiry"
            " FROM sales_sale s, customers_customer c, customers_card k"
        )
        assert all(value.startswith("v1:") for value in cursor.fetchone())
        # Un cifrado copiado a otra columna no se puede leer allí.
        cursor.execute(
            "INSERT INTO customers_customer (id, name, username, national_id, phone, address,"
            " national_id_index)"
            " SELECT gen_random_uuid(), 'Copia', 'copia', phone, phone, address, 'x'"
            " FROM customers_customer"
        )
    with pytest.raises(InvalidTag):
        Customer.objects.get(username="copia")


def test_sec_18_transfer_number_comes_from_the_server(make_user, make_product, sign_in):
    product = make_product(quantity=9)
    client = sign_in(make_user("cajero"))
    data = {
        f"quantity-{product.pk}": "1",
        "expected_total": expected_total({product.pk: 1}),
        "register": "1",
        # Campos que el formulario no tiene: se ignoran.
        "transfer_number": "TRF-ESCRITA-A-MANO",
        "transfer_index": "x",
    }
    for method in ("transfer", "transfer", "cash"):
        extra = {"payment_method": method, "request_key": uuid.uuid4()}
        assert client.post("/ventas/nueva/", data | extra).status_code == 302
    first, second, cash = Sale.objects.order_by("pk")
    assert re.fullmatch(r"TRF-\d{8}-[2-9A-Z]{10}", first.transfer_number)
    assert first.transfer_number != second.transfer_number
    assert cash.transfer_number is None
    extra = {"payment_method": "cheque", "request_key": uuid.uuid4()}
    assert client.post("/ventas/nueva/", data | extra).status_code == 400
    assert "TRF-" not in str(list(AuditEvent.objects.values_list("details", flat=True)))
    assert client.get("/ventas/", {"payment": "cash"}).context["page"].object_list[0] == cash
    # La base de datos tampoco admite cambiarlo ni una transferencia sin número.
    with pytest.raises(ProgrammingError), transaction.atomic():
        Sale.objects.filter(pk=first.pk).update(transfer_number="TRF-OTRA")
    with pytest.raises(IntegrityError), transaction.atomic():
        Sale.objects.create(
            cashier=first.cashier,
            payment_method="transfer",
            discount_rate=0,
            subtotal=0,
            discount=0,
            tax=0,
            total=0,
            request_key=uuid.uuid4(),
        )


def test_service_rejects_invalid_payment_and_unverified_customer(
    make_product, make_sale, make_customer
):
    product = make_product(quantity=5)
    with pytest.raises(ValidationError):
        make_sale(product, payment_method="cheque")
    with pytest.raises(ValidationError):
        make_sale(product, customer=make_customer(verified=False))
    assert not Sale.objects.exists()
