import re
import uuid
from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.utils import timezone

from apps.accounts.models import Role
from apps.audit.models import AuditEvent
from apps.catalog.models import Product
from apps.customers.models import Customer
from apps.inventory.models import Stock, StockMovement
from apps.sales import services
from apps.sales.models import Sale, SaleLine, SaleVoid
from conftest import expected_total

pytestmark = pytest.mark.django_db
URL = "/ventas/nueva/"


@pytest.fixture
def cashier(make_user):
    return make_user("cajero")


@pytest.fixture
def cashier_client(cashier, sign_in):
    return sign_in(cashier)


def quantity(product):
    return Stock.objects.get(product=product).quantity


def cart(quantities, **extra):
    return {"request_key": uuid.uuid4(), "discount_rate": "0"} | {
        f"quantity-{getattr(p, 'pk', p)}": q for p, q in quantities.items()
    } | extra  # fmt: skip


def hidden(response, name):
    return re.search(rf'name="{name}" value="([^"]*)"', response.content.decode())[1]


def test_full_sale_through_the_form(cashier, cashier_client, make_product):
    coffee = make_product(sku="CAF-1", name="Café", price="4.50", tax_rate="10", quantity=10)
    make_product(sku="TE-1", name="Té verde", quantity=5)
    key = hidden(cashier_client.get(URL), "request_key")

    found = cashier_client.post(URL, {"request_key": key, "search": "caf-1"})
    assert [(i.product, i.quantity) for i in found.context["quote"].lines] == [(coffee, 1)]
    assert hidden(found, "request_key") == key
    # El cajero cambia la cantidad y el descuento, y registra sin recalcular: se le avisa.
    data = cart({coffee: 3}, discount_rate="5", register="1", request_key=key)
    stale = cashier_client.post(URL, data | {"expected_total": hidden(found, "expected_total")})
    assert stale.status_code == 400
    assert "El total ha cambiado" in stale.content.decode()
    assert not Sale.objects.exists()
    total = hidden(stale, "expected_total")
    done = cashier_client.post(URL, data | {"expected_total": total})

    sale = Sale.objects.get()
    assert done.url == f"/ventas/{sale.public_id}/"
    # 13,50 − 0,68 (5 %) = 12,82; impuesto 1,28.
    amounts = (sale.subtotal, sale.discount, sale.tax, sale.total)
    assert amounts == tuple(map(Decimal, ("13.50", "0.68", "1.28", "14.10")))
    assert sale.cashier == cashier
    line = sale.lines.get()
    assert (line.sku, line.name, line.unit_price, line.quantity) == (
        "CAF-1",
        "Café",
        Decimal("4.50"),
        3,
    )
    assert quantity(coffee) == 7
    movement = StockMovement.objects.get()
    assert (movement.kind, movement.delta, movement.sale) == ("sale", -3, sale)
    event = AuditEvent.objects.get(action="sales.created")
    assert (event.actor, event.resource_id) == (cashier, str(sale.pk))
    assert event.details == {
        "total": "14.10",
        "discount_rate": "5",
        "payment": "Efectivo",
        "products": 1,
    }


def test_search(cashier_client, make_product):
    exact = make_product(sku="A", name="Uno")
    named = make_product(sku="AB", name="Arroz")
    make_product(sku="AC", name="Oculto", is_active=False)

    def search(text, **extra):
        return cashier_client.post(URL, cart({}, search=text, **extra)).context

    assert search("a")["quote"].lines[0].product == exact
    assert search("arr")["quote"].lines[0].product == named
    assert {p.sku for p in search("o")["matches"]} == {"A", "AB"}
    assert search("Oculto")["problems"]
    picked = search("", pick=named.pk)
    assert picked["quote"].lines[0].product == named
    for n in range(12):
        make_product(name=f"Lote {n}")
    many = search("lote")
    assert (len(many["matches"]), many["more_matches"]) == (10, True)


def test_cart_editing(cashier_client, make_product):
    first, second = make_product(quantity=5, sku="P1"), make_product(quantity=5)
    lines = (
        cashier_client.post(URL, cart({first: 2, second: 1}, search="P1")).context["quote"].lines
    )
    assert [(i.product, i.quantity) for i in lines] == [(first, 3), (second, 1)]
    lines = cashier_client.post(URL, cart({first: 0, second: 9})).context["quote"].lines
    assert [i.product for i in lines] == [second]
    # Pulsar Intro o recalcular nunca registra la venta.
    assert not Sale.objects.exists()


@pytest.mark.parametrize("wrong", ["-1", "1.5", "x", "", "1000001", "9" * 5000])
def test_invalid_quantity_stops_the_sale(cashier_client, make_product, wrong):
    product = make_product(quantity=5)
    total = expected_total({product.pk: 1})
    data = cart({product: wrong}, register="1", expected_total=total)
    assert cashier_client.post(URL, data).status_code == 400
    assert not Sale.objects.exists()


@pytest.mark.parametrize(
    "changes",
    [
        {"request_key": ""},
        {"request_key": "x"},
        {"discount_rate": "-1"},
        {"discount_rate": "1.234"},
        {"discount_rate": "NaN"},
        {"expected_total": ""},
        {"quantity-no-es-un-id": "1"},
        {f"quantity-{uuid.uuid4()}": "1"},
    ],
)
def test_invalid_request_stops_the_sale(cashier_client, make_product, changes):
    product = make_product(quantity=5)
    data = cart({product: 1}, register="1", expected_total=expected_total({product.pk: 1}))
    assert cashier_client.post(URL, data | changes).status_code == 400
    assert not Sale.objects.exists()
    assert quantity(product) == 5


def test_empty_and_oversized_sales(cashier, cashier_client, make_product):
    empty = cart({}, register="1", expected_total="0")
    assert cashier_client.post(URL, empty).status_code == 400
    too_many = {uuid.uuid4(): 1 for _ in range(services.MAX_LINES + 1)}
    for quantities in (too_many, {make_product(quantity=5).pk: 0}):
        with pytest.raises(ValidationError):
            services.register_sale(
                cashier,
                quantities,
                discount_rate=Decimal(0),
                expected_total=Decimal(0),
                request_key=uuid.uuid4(),
            )


def test_shortage_changes_nothing(cashier_client, make_product):
    plenty = make_product(quantity=50)
    scarce, other = make_product(name="Escaso", quantity=2), make_product(name="Otro", quantity=0)
    quantities = {plenty.pk: 5, scarce.pk: 3, other.pk: 1}
    data = cart(quantities, register="1", expected_total=expected_total(quantities))
    body = cashier_client.post(URL, data)
    assert body.status_code == 400
    assert "Escaso: solo quedan 2." in body.content.decode()
    assert "Otro: solo quedan 0." in body.content.decode()
    assert not Sale.objects.exists()
    assert not StockMovement.objects.exists()
    assert (quantity(plenty), quantity(scarce)) == (50, 2)


def test_product_deactivated_while_selling(cashier_client, make_product):
    product = make_product(quantity=5)
    total = expected_total({product.pk: 1})
    Product.objects.update(is_active=False)
    data = cart({product: 1}, register="1", expected_total=total)
    assert cashier_client.post(URL, data).status_code == 400
    assert not Sale.objects.exists()


def test_resending_a_sale_is_harmless(cashier_client, make_product):
    product = make_product(quantity=10)
    data = cart({product: 2}, register="1", expected_total=expected_total({product.pk: 2}))
    first = cashier_client.post(URL, data)
    # Aunque entretanto cambie el precio, el reenvío devuelve la venta original.
    Product.objects.update(price=99)
    assert cashier_client.post(URL, data).url == first.url
    changed = data | {f"quantity-{product.pk}": "3"}
    assert "ya se usó" in cashier_client.post(URL, changed).content.decode()
    assert (Sale.objects.count(), quantity(product)) == (1, 8)


def test_later_changes_do_not_alter_the_sale(cashier_client, cashier, make_product, make_sale):
    sale = make_sale(make_product(name="Original", quantity=5), 2, cashier)
    Product.objects.update(name="Renombrado", price=1, tax_rate=0)
    body = cashier_client.get(f"/ventas/{sale.public_id}/").content.decode()
    assert "Original" in body
    assert "Renombrado" not in body
    assert "24,20" in body


def test_void_restores_stock(make_product, make_sale, make_user, sign_in):
    product = make_product(quantity=10)
    sale = make_sale(product, 4)
    Product.objects.update(is_active=False)
    supervisor = make_user("supervisor")
    client, url = sign_in(supervisor), f"/ventas/{sale.public_id}/anular/"
    for wrong in ({}, {"reason": "  "}, {"reason": "x" * 501}):
        client.post(url, wrong)
        assert not SaleVoid.objects.exists()
    client.post(url, {"reason": "Cobro equivocado"})
    void = SaleVoid.objects.get()
    assert (void.voided_by, void.reason) == (supervisor, "Cobro equivocado")
    assert quantity(product) == 10
    assert [m.delta for m in StockMovement.objects.all()] == [4, -4]
    assert AuditEvent.objects.get(action="sales.voided").actor == supervisor
    assert "Cobro equivocado" in client.get(f"/ventas/{sale.public_id}/").content.decode()
    # Una segunda anulación no repone de nuevo.
    client.post(url, {"reason": "Otra vez"})
    assert (SaleVoid.objects.count(), quantity(product)) == (1, 10)


def test_sale_filters(make_product, make_sale, make_user, sign_in):
    product = make_product(quantity=10)
    first, second = make_sale(product), make_sale(product)
    services.void_sale(make_user("admin"), second, reason="x")
    client = sign_in(make_user("supervisor"))

    def listed(**query):
        return list(client.get("/ventas/", query).context["page"])

    today = timezone.localdate()
    assert listed() == [second, first]
    assert listed(number=first.pk) == [first]
    assert listed(status="valid") == [first]
    assert listed(status="void") == [second]
    assert listed(cashier=first.cashier.pk) == [first]
    assert listed(since=today, until=today) == [second, first]
    assert listed(since=today + timedelta(days=1)) == []
    for wrong in ({"number": "x"}, {"status": "x"}, {"since": today, "until": "2000-01-01"}):
        assert listed(**wrong) == []


def test_admin_changes_the_discount_limit(admin_client, make_user, sign_in, make_product):
    url = "/roles/cajero/descuento/"
    for wrong in ("-1", "101", "x", ""):
        admin_client.post(url, {"max_discount": wrong})
        assert Role.objects.get(pk="cajero").max_discount == 5
    admin_client.post(url, {"max_discount": "7.5"})
    assert Role.objects.get(pk="cajero").max_discount == Decimal("7.50")
    details = AuditEvent.objects.get(action="roles.discount_changed").details
    assert details == {"before": "5.00", "after": "7.5"}
    assert admin_client.post("/roles/admin/descuento/", {"max_discount": "7"}).status_code == 403


def test_movements_link_to_the_sale(make_product, make_sale, make_user, sign_in):
    sale = make_sale(make_product(quantity=3))
    link = f"/ventas/{sale.public_id}/"
    assert link in sign_in(make_user("supervisor")).get("/movimientos/").content.decode()
    # Inventario ve de qué venta viene, pero no puede abrirla.
    body = sign_in(make_user("inventario")).get("/movimientos/").content.decode()
    assert f"Venta {sale.pk}" in body
    assert link not in body


def test_lines_keep_the_order_of_the_form(cashier_client, make_product):
    products = [make_product(quantity=5) for _ in range(6)]
    quantities = {product.pk: 1 for product in reversed(products)}
    data = cart(quantities, register="1", expected_total=expected_total(quantities))
    assert cashier_client.post(URL, data).status_code == 302
    assert [line.product_id for line in Sale.objects.get().lines.all()] == list(quantities)


def test_stored_lines_add_up(make_product, make_sale):
    make_sale(
        make_product(price="3.33", tax_rate="7.77", quantity=50), 7, discount_rate=Decimal("3.33")
    )
    sale = Sale.objects.get()
    assert sale.total == sum(line.total for line in SaleLine.objects.all())


def test_demo_data(monkeypatch, capsys):
    monkeypatch.setenv("ALLOW_DEMO_DATA", "1")
    call_command("seed_demo")
    call_command("seed_demo")
    assert Sale.objects.count() == 11
    assert Customer.objects.filter(user=None).count() == 0
    assert all(customer.purchases.count() == 2 for customer in Customer.objects.all())
    call_command("check_stock")
    assert "4 saldos correctos" in capsys.readouterr().out


def test_the_service_requires_a_reason_to_void(make_product, make_sale, make_user):
    sale = make_sale(make_product(quantity=5))
    with pytest.raises(ValidationError):
        services.void_sale(make_user("supervisor"), sale, reason="")
