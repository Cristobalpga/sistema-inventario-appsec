"""Reglas de inventario. El saldo cambia siempre junto con su movimiento.

Toda operación bloquea primero el saldo y después lo demás, para evitar interbloqueos.
"""

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from apps.accounts.access import authorize
from apps.audit.services import record
from apps.catalog.models import Product
from apps.core.db import save_unique

from .models import MAX_BALANCE, AdjustmentRequest, Stock, StockMovement

Kind = StockMovement.Kind
Reason = StockMovement.Reason
Status = AdjustmentRequest.Status

REASONS = {
    Kind.ENTRY: (Reason.PURCHASE, Reason.CUSTOMER_RETURN, Reason.INITIAL, Reason.OTHER),
    Kind.EXIT: (
        Reason.DAMAGED,
        Reason.EXPIRED,
        Reason.INTERNAL_USE,
        Reason.SUPPLIER_RETURN,
        Reason.OTHER,
    ),
}
REUSED_KEY = "Este formulario ya se usó para otro movimiento. Ábrelo de nuevo."


def _lock_stock(product: Product) -> Stock:
    return Stock.objects.select_for_update().get(product=product)


def lock_stocks(product_ids) -> list[Stock]:
    """Bloquea varios saldos, siempre en el mismo orden."""
    stocks = Stock.objects.select_for_update().filter(product__in=list(product_ids))
    return list(stocks.order_by("product_id"))


def apply_change(stock: Stock, delta: int, **fields) -> StockMovement:
    """Cambia un saldo ya bloqueado y deja constancia. Es la única vía para modificarlo.

    No comprueba permisos: lo hace la operación que la llama.
    """
    balance = stock.quantity + delta
    if balance < 0:
        raise ValidationError(f"No hay existencias suficientes: quedan {stock.quantity}.")
    if balance > MAX_BALANCE:
        raise ValidationError("La cantidad supera el máximo permitido.")
    stock.quantity = balance
    stock.save(update_fields=["quantity"])
    movement = StockMovement(product_id=stock.product_id, delta=delta, balance=balance, **fields)
    save_unique(movement, REUSED_KEY, force_insert=True)
    return movement


@transaction.atomic
def register_movement(
    actor, product, *, kind, quantity, reason, reference="", note="", request_key
) -> StockMovement:
    authorize(actor, "movements.create")
    if reason not in REASONS.get(kind, ()):
        raise ValidationError("El motivo no corresponde a este tipo de movimiento.")
    if reason == Reason.OTHER and not note:
        raise ValidationError("Explica el motivo en la nota.")
    if quantity < 1:
        raise ValidationError("La cantidad debe ser mayor que cero.")
    delta = quantity if kind == Kind.ENTRY else -quantity
    values = {"kind": kind, "reason": reason, "reference": reference, "note": note}

    stock = _lock_stock(product)
    previous = StockMovement.objects.filter(actor=actor, request_key=request_key).first()
    if previous is not None:
        same = {"product_id": product.pk, "delta": delta, **values}
        if all(getattr(previous, name) == value for name, value in same.items()):
            return previous
        raise ValidationError(REUSED_KEY)
    if kind == Kind.ENTRY and not Product.objects.get(pk=product.pk).is_active:
        raise ValidationError("El producto está desactivado: solo admite salidas y ajustes.")
    movement = apply_change(stock, delta, actor=actor, request_key=request_key, **values)
    record(
        "inventory.movement",
        actor=actor,
        resource=movement,
        product=str(product.pk),
        kind=kind,
        delta=delta,
        balance=movement.balance,
        reason=reason,
    )
    return movement


@transaction.atomic
def set_minimum(actor, product, minimum: int) -> None:
    authorize(actor, "catalog.update")
    stock = _lock_stock(product)
    before = stock.minimum
    if before == minimum:
        return
    stock.minimum = minimum
    stock.full_clean()
    stock.save(update_fields=["minimum"])
    record("inventory.minimum_changed", actor=actor, resource=product, before=before, after=minimum)


@transaction.atomic
def request_adjustment(actor, product, *, expected, counted, reason) -> AdjustmentRequest:
    authorize(actor, "adjustments.create")
    stock = _lock_stock(product)
    if stock.quantity != expected:
        raise ValidationError(
            f"Las existencias cambiaron mientras contabas: ahora constan {stock.quantity}. "
            "Revisa el conteo."
        )
    if counted == expected:
        raise ValidationError("Lo contado coincide con lo registrado: no hace falta un ajuste.")
    request = AdjustmentRequest(
        product=product, expected=expected, counted=counted, reason=reason, requested_by=actor
    )
    request.full_clean(validate_constraints=False)
    save_unique(
        request, "Este producto ya tiene un ajuste pendiente de aprobación.", force_insert=True
    )
    record(
        "adjustments.requested",
        actor=actor,
        resource=request,
        product=str(product.pk),
        delta=request.delta,
    )
    return request


def _decide(actor, request, status, note) -> tuple[AdjustmentRequest, Stock]:
    authorize(actor, "adjustments.approve")
    stock = _lock_stock(request.product)
    request = AdjustmentRequest.objects.select_for_update().get(pk=request.pk)
    if request.requested_by_id == actor.pk:
        raise PermissionDenied
    if request.status != Status.PENDING:
        raise ValidationError("Otra persona ya resolvió este ajuste.")
    request.status = status
    request.decided_by = actor
    request.decided_at = timezone.now()
    request.decision_note = note
    request.save(update_fields=["status", "decided_by", "decided_at", "decision_note"])
    return request, stock


@transaction.atomic
def approve_adjustment(actor, request, *, note="") -> StockMovement:
    request, stock = _decide(actor, request, Status.APPROVED, note)
    # Se aplica la diferencia, no el total contado: así se respetan los movimientos
    # registrados entre el conteo y la aprobación.
    movement = apply_change(
        stock,
        request.delta,
        kind=Kind.ADJUSTMENT,
        reason=Reason.COUNT,
        actor=actor,
        adjustment=request,
    )
    record(
        "adjustments.approved",
        actor=actor,
        resource=request,
        product=str(request.product_id),
        delta=request.delta,
        balance=movement.balance,
    )
    return movement


@transaction.atomic
def reject_adjustment(actor, request, *, note) -> None:
    if not note:
        raise ValidationError("Explica por qué se rechaza.")
    request, _ = _decide(actor, request, Status.REJECTED, note)
    record("adjustments.rejected", actor=actor, resource=request, product=str(request.product_id))
