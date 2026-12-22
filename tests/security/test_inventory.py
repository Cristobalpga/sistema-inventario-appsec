"""SEC-08 y autorización del inventario."""

import uuid

import pytest
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.utils import IntegrityError, ProgrammingError
from django.utils import timezone

from apps.accounts.models import RolePermission
from apps.audit.models import AuditEvent
from apps.inventory.models import AdjustmentRequest, Stock, StockMovement

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("action", ["aprobar", "rechazar"])
def test_sec_08_nobody_decides_their_own_adjustment(
    make_user, make_product, make_adjustment, sign_in, action
):
    # Caso más desfavorable: un rol que puede solicitar y también aprobar.
    RolePermission.objects.create(role_id="inventario", codename="adjustments.approve")
    author = make_user("inventario")
    product = make_product(quantity=10)
    adjustment = make_adjustment(product, author)
    client = sign_in(author)
    assert "Aprobar ajuste" not in client.get(f"/ajustes/{adjustment.pk}/").content.decode()
    response = client.post(f"/ajustes/{adjustment.pk}/{action}/", {"note": "x"})
    assert response.status_code == 403
    adjustment.refresh_from_db()
    assert adjustment.status == "pending"
    assert Stock.objects.get(product=product).quantity == 10
    assert AuditEvent.objects.filter(action="access.denied", actor=author).count() == 1
    # Otra persona del mismo rol sí puede.
    sign_in(make_user("inventario")).post(f"/ajustes/{adjustment.pk}/{action}/", {"note": "x"})
    adjustment.refresh_from_db()
    assert adjustment.status != "pending"


def test_sec_08_database_enforces_the_separation(make_user, make_product, make_adjustment):
    author = make_user("inventario")
    adjustment = make_adjustment(make_product(quantity=5), author)
    decided = {"status": "approved", "decided_at": timezone.now()}
    for fields in ({**decided, "decided_by": author}, {**decided, "decided_by": None}):
        with pytest.raises(IntegrityError), transaction.atomic():
            AdjustmentRequest.objects.filter(pk=adjustment.pk).update(**fields)


def test_services_repeat_the_permission_check(make_user, make_product, make_adjustment):
    from apps.inventory import services

    cashier, product = make_user("cajero"), make_product(quantity=5)
    adjustment = make_adjustment(product)
    movement = {"kind": "exit", "quantity": 1, "reason": "damaged", "request_key": uuid.uuid4()}
    for attempt in (
        lambda: services.register_movement(cashier, product, **movement),
        lambda: services.set_minimum(cashier, product, 1),
        lambda: services.request_adjustment(cashier, product, expected=5, counted=1, reason="x"),
        lambda: services.approve_adjustment(cashier, adjustment),
        lambda: services.reject_adjustment(cashier, adjustment, note="x"),
    ):
        with pytest.raises(PermissionDenied):
            attempt()


def test_forms_ignore_privileged_fields(make_user, make_product, sign_in):
    product, victim = make_product(quantity=10), make_user("supervisor")
    author = make_user("inventario")
    extra = {
        "actor": victim.pk,
        "balance": "999",
        "delta": "999",
        "kind": "entry",
        "status": "approved",
    }
    data = {"quantity": "1", "reason": "damaged", "request_key": uuid.uuid4()}
    client = sign_in(author)
    client.post(f"/existencias/{product.pk}/salida/", data | extra)
    movement = StockMovement.objects.get()
    assert (movement.actor, movement.delta, movement.balance) == (author, -1, 9)
    data = {"expected": "9", "counted": "8", "reason": "x", "decided_by": victim.pk}
    client.post(f"/existencias/{product.pk}/ajuste/", data | extra)
    adjustment = AdjustmentRequest.objects.get()
    assert (adjustment.status, adjustment.requested_by) == ("pending", author)


def test_cashier_sees_availability_only(make_user, make_product, sign_in):
    make_product(name="Visible", quantity=7, minimum=40)
    make_product(name="Oculto", quantity=3, is_active=False)
    client = sign_in(make_user("cajero"))
    body = client.get("/existencias/", {"low": "on"}).content.decode()
    assert "Visible" in body
    for hidden in ("Oculto", "Mínimo", "Bajo", ">40<", "Entrada"):
        assert hidden not in body


def test_movements_cannot_be_altered(make_user, make_product):
    StockMovement.objects.create(
        product=make_product(),
        kind="entry",
        delta=1,
        balance=1,
        reason="purchase",
        actor=make_user(),
    )
    for attempt in (
        lambda: StockMovement.objects.update(delta=5),
        lambda: StockMovement.objects.all().delete(),
        lambda: Stock.objects.all().delete(),
    ):
        with pytest.raises(ProgrammingError), transaction.atomic():
            attempt()


def test_database_rejects_inconsistent_movements(make_user, make_product):
    common = {"product": make_product(), "balance": 1, "reason": "other", "actor": make_user()}
    for kind, delta in (("entry", -1), ("exit", 1), ("entry", 0), ("adjustment", 1)):
        with pytest.raises(IntegrityError), transaction.atomic():
            StockMovement.objects.create(kind=kind, delta=delta, **common)
    with pytest.raises(IntegrityError), transaction.atomic():
        Stock.objects.update(quantity=-1)


def test_texts_are_escaped(make_user, make_product, sign_in):
    script = "<script>alert(1)</script>"
    product = make_product(name=script, quantity=5)
    client = sign_in(make_user("inventario"))
    data = {"quantity": "1", "reason": "other", "note": script, "reference": script}
    client.post(f"/existencias/{product.pk}/salida/", data | {"request_key": uuid.uuid4()})
    client.post(
        f"/existencias/{product.pk}/ajuste/", {"expected": "4", "counted": "3", "reason": script}
    )
    adjustment = AdjustmentRequest.objects.get()
    assert StockMovement.objects.get().note == script
    for page in ("/existencias/", "/movimientos/", "/ajustes/", f"/ajustes/{adjustment.pk}/"):
        body = client.get(page).content.decode()
        assert "&lt;script&gt;" in body, page
        assert "<script" not in body, page
