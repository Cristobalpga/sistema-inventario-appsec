import re
import uuid
from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.core.management import CommandError, call_command
from django.utils import timezone

from apps.audit.models import AuditEvent
from apps.inventory import services
from apps.inventory.models import MAX_BALANCE, AdjustmentRequest, Stock, StockMovement

pytestmark = pytest.mark.django_db


@pytest.fixture
def keeper(make_user):
    return make_user("inventario")


@pytest.fixture
def keeper_client(keeper, sign_in):
    return sign_in(keeper)


def post_movement(client, product, action="entrada", **data):
    values = {"quantity": "5", "reason": "purchase", "request_key": uuid.uuid4()} | data
    return client.post(f"/existencias/{product.pk}/{action}/", values)


def quantity(product):
    return Stock.objects.get(product=product).quantity


def test_new_product_starts_without_stock(keeper_client, make_product):
    data = {"sku": "N-1", "name": "Nuevo", "price": "1", "tax_rate": "0"}
    data["category"] = make_product().category_id
    keeper_client.post("/productos/nuevo/", data)
    assert Stock.objects.get(product__sku="N-1").quantity == 0


def test_entry_and_exit(keeper, keeper_client, make_product):
    product = make_product()
    entry = post_movement(keeper_client, product, quantity="8", reference="F-001")
    assert entry.status_code == 302
    left = post_movement(keeper_client, product, "salida", quantity="3", reason="damaged")
    assert left.status_code == 302
    assert quantity(product) == 5
    last, first = StockMovement.objects.all()
    assert (first.delta, first.balance, first.reference, first.actor) == (8, 8, "F-001", keeper)
    assert (last.delta, last.balance, last.kind) == (-3, 5, "exit")
    event = AuditEvent.objects.filter(action="inventory.movement").first()
    assert (event.actor, event.details["delta"], event.details["balance"]) == (keeper, -3, 5)
    page = keeper_client.get("/movimientos/").content.decode()
    assert "F-001" in page
    assert "Producto dañado" in page


@pytest.mark.parametrize(
    ("action", "changes"),
    [
        ("entrada", {"quantity": "0"}),
        ("entrada", {"quantity": "-5"}),
        ("entrada", {"quantity": "1.5"}),
        ("entrada", {"quantity": "1000001"}),
        ("entrada", {"quantity": ""}),
        ("entrada", {"reason": "damaged"}),
        ("entrada", {"reason": "count"}),
        ("entrada", {"reason": ""}),
        ("entrada", {"reason": "other"}),
        ("entrada", {"request_key": ""}),
        ("salida", {"quantity": "11", "reason": "damaged"}),
        ("salida", {"quantity": "-1", "reason": "damaged"}),
    ],
)
def test_invalid_movement_changes_nothing(keeper_client, make_product, action, changes):
    product = make_product(quantity=10)
    assert post_movement(keeper_client, product, action, **changes).status_code == 400
    assert quantity(product) == 10
    assert not StockMovement.objects.exists()
    assert not AuditEvent.objects.filter(action="inventory.movement").exists()


def test_resending_the_form_is_harmless(keeper_client, make_product):
    product = make_product()
    form = keeper_client.get(f"/existencias/{product.pk}/entrada/").content.decode()
    key = re.search(r'name="request_key" value="([^"]+)"', form)[1]
    for _ in range(2):
        assert post_movement(keeper_client, product, request_key=key).status_code == 302
    assert quantity(product) == 5
    # La misma clave con otro contenido no se acepta en silencio.
    changed = post_movement(keeper_client, product, request_key=key, quantity="6")
    assert changed.status_code == 400
    other = post_movement(keeper_client, make_product(), request_key=key)
    assert other.status_code == 400
    assert StockMovement.objects.count() == 1


def test_inactive_product_only_accepts_exits(keeper_client, make_product):
    product = make_product(quantity=5, is_active=False)
    assert post_movement(keeper_client, product).status_code == 400
    assert post_movement(keeper_client, product, "salida", reason="expired").status_code == 302
    assert quantity(product) == 0


def test_balance_has_a_ceiling(keeper, make_product):
    product = make_product(quantity=MAX_BALANCE)
    with pytest.raises(ValidationError):
        services.register_movement(
            keeper, product, kind="entry", quantity=1, reason="purchase", request_key=uuid.uuid4()
        )


def test_low_stock_alerts(keeper_client, make_product, make_user, sign_in):
    make_product(name="Bajo", quantity=3, minimum=3)
    make_product(name="Agotado", quantity=0)
    make_product(name="Suficiente", quantity=4, minimum=3)
    make_product(name="Retirado", quantity=0, is_active=False)
    page = keeper_client.get("/existencias/", {"low": "on"}).context["page"]
    assert [s.product.name for s in page] == ["Agotado", "Bajo"]
    assert "2 productos con inventario bajo" in keeper_client.get("/").content.decode()
    assert "inventario bajo" not in sign_in(make_user("cajero")).get("/").content.decode()


def test_minimum_change_is_audited(keeper_client, make_product):
    product = make_product()
    url = f"/existencias/{product.pk}/minimo/"
    assert keeper_client.post(url, {"minimum": "-1"}).status_code == 400
    assert keeper_client.post(url, {"minimum": "7"}).status_code == 302
    assert Stock.objects.get(product=product).minimum == 7
    details = AuditEvent.objects.get(action="inventory.minimum_changed").details
    assert details == {"before": 0, "after": 7}


def test_adjustment_respects_later_movements(keeper, keeper_client, make_product, make_user):
    product = make_product(quantity=10)
    data = {"expected": "10", "counted": "8", "reason": "Faltan dos"}
    response = keeper_client.post(f"/existencias/{product.pk}/ajuste/", data)
    adjustment = AdjustmentRequest.objects.get()
    assert response.url == f"/ajustes/{adjustment.pk}/"
    assert quantity(product) == 10
    post_movement(keeper_client, product, quantity="5")
    services.approve_adjustment(make_user("supervisor"), adjustment)
    assert quantity(product) == 13
    movement = StockMovement.objects.first()
    assert (movement.kind, movement.delta, movement.adjustment) == ("adjustment", -2, adjustment)


@pytest.mark.parametrize(
    "data",
    [
        {"expected": "9", "counted": "8", "reason": "x"},
        {"expected": "10", "counted": "10", "reason": "x"},
        {"expected": "10", "counted": "-1", "reason": "x"},
        {"expected": "10", "counted": "8", "reason": " "},
        {"counted": "8", "reason": "x"},
    ],
)
def test_invalid_adjustment(keeper_client, make_product, data):
    product = make_product(quantity=10)
    assert keeper_client.post(f"/existencias/{product.pk}/ajuste/", data).status_code == 400
    assert not AdjustmentRequest.objects.exists()


def test_failed_approval_stays_pending(keeper_client, make_product, make_adjustment, make_user):
    product = make_product(quantity=10)
    adjustment = make_adjustment(product, delta=-8)
    post_movement(keeper_client, product, "salida", reason="damaged", quantity="5")
    with pytest.raises(ValidationError):
        services.approve_adjustment(make_user("supervisor"), adjustment)
    adjustment.refresh_from_db()
    assert (adjustment.status, quantity(product)) == ("pending", 5)


def test_rejection_needs_a_reason(make_product, make_adjustment, make_user, sign_in):
    product = make_product(quantity=10)
    adjustment = make_adjustment(product)
    client = sign_in(make_user("supervisor"))
    assert "1 ajuste por resolver" in client.get("/").content.decode()
    url = f"/ajustes/{adjustment.pk}/rechazar/"
    client.post(url, {"note": ""})
    adjustment.refresh_from_db()
    assert adjustment.status == "pending"
    client.post(url, {"note": "Contar de nuevo"})
    adjustment.refresh_from_db()
    assert (adjustment.status, quantity(product)) == ("rejected", 10)
    # Resuelto el anterior, se puede solicitar otro.
    make_adjustment(product)


def test_movement_filters(keeper_client, make_product):
    first, second = make_product(name="Café"), make_product(name="Té", quantity=9)
    post_movement(keeper_client, first)
    post_movement(keeper_client, second, "salida", reason="expired")

    def listed(**query):
        page = keeper_client.get("/movimientos/", query).context["page"]
        return [m.product.name for m in page]

    today = timezone.localdate()
    assert listed() == ["Té", "Café"]
    assert listed(q="caf") == ["Café"]
    assert listed(kind="exit") == ["Té"]
    assert listed(since=today, until=today) == ["Té", "Café"]
    assert listed(since=today + timedelta(days=1)) == []
    for wrong in ({"since": "ayer"}, {"kind": "x"}, {"since": today, "until": "2000-01-01"}):
        assert listed(**wrong) == []


def test_check_stock_detects_differences(keeper_client, make_product, capsys):
    product = make_product()
    post_movement(keeper_client, product)
    call_command("check_stock")
    assert "1 saldos correctos" in capsys.readouterr().out
    Stock.objects.update(quantity=99)
    with pytest.raises(CommandError):
        call_command("check_stock")
    assert "saldo 99, movimientos 5" in capsys.readouterr().err


@pytest.mark.parametrize(
    "changes",
    [{"reason": "count"}, {"reason": "other"}, {"quantity": 0}, {"kind": "adjustment"}],
)
def test_the_service_repeats_the_form_rules(keeper, make_product, changes):
    values = {"kind": "entry", "quantity": 1, "reason": "purchase", "request_key": uuid.uuid4()}
    with pytest.raises(ValidationError):
        services.register_movement(keeper, make_product(), **values | changes)


def test_unchanged_minimum_is_not_audited(keeper_client, make_product):
    product = make_product(minimum=4)
    keeper_client.post(f"/existencias/{product.pk}/minimo/", {"minimum": "4"})
    assert not AuditEvent.objects.filter(action="inventory.minimum_changed").exists()


def test_stock_and_adjustment_filters(keeper_client, make_product, make_adjustment):
    first, second = make_product(quantity=5), make_product(quantity=5)
    adjustment = make_adjustment(first)
    query = {"category": second.category_id, "q": second.sku}
    page = keeper_client.get("/existencias/", query).context["page"]
    assert [stock.product for stock in page] == [second]
    assert not list(keeper_client.get("/existencias/", {"category": "x"}).context["page"])
    for status, expected in (("pending", [adjustment]), ("approved", []), ("x", [])):
        page = keeper_client.get("/ajustes/", {"status": status}).context["page"]
        assert list(page) == expected


def test_oversized_decision_note_is_rejected(make_product, make_adjustment, make_user, sign_in):
    adjustment = make_adjustment(make_product(quantity=5))
    client = sign_in(make_user("supervisor"))
    client.post(f"/ajustes/{adjustment.pk}/aprobar/", {"note": "x" * 501})
    adjustment.refresh_from_db()
    assert adjustment.status == "pending"
