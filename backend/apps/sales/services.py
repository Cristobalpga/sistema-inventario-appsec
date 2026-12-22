"""Reglas de venta. Venta, líneas, existencias y auditoría se confirman juntas o no se confirman."""

import secrets
from decimal import Decimal

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.formats import number_format

from apps.accounts.access import authorize
from apps.audit.services import record
from apps.catalog.models import Product
from apps.core.db import save_unique
from apps.core.encryption import blind_index
from apps.customers.models import Customer
from apps.inventory.models import StockMovement
from apps.inventory.services import apply_change, lock_stocks

from .models import Sale, SaleLine, SaleVoid
from .pricing import quote

MAX_LINES = 100
# Sin caracteres que se confundan al leerlos o dictarlos, como 0 y O.
REFERENCE_ALPHABET = "23456789ABCDEFGHJKMNPQRSTVWXYZ"
REUSED_KEY = "Este formulario ya se usó para otra venta. Abre una venta nueva."


def visible_sales(user):
    """Alcance por objeto: quien solo ve sus ventas no puede saber que existen otras."""
    if user.can("sales.view_all"):
        return Sale.objects.all()
    return Sale.objects.filter(cashier=user) if user.can("sales.view_own") else Sale.objects.none()


def _transfer_reference(payment_method: str) -> dict:
    """Número único e impredecible. Ni quien cobra ni quien compra pueden elegirlo."""
    if payment_method != Sale.Payment.TRANSFER:
        return {}
    code = "".join(secrets.choice(REFERENCE_ALPHABET) for _ in range(10))
    number = f"TRF-{timezone.localdate():%Y%m%d}-{code}"
    return {
        "transfer_number": number,
        "transfer_index": blind_index("sales.transfer_number", number),
    }


def _validate(actor, quantities: dict, discount_rate: Decimal) -> None:
    if not quantities:
        raise ValidationError("Añade al menos un producto.")
    if len(quantities) > MAX_LINES:
        raise ValidationError(f"Una venta admite hasta {MAX_LINES} productos distintos.")
    if min(quantities.values()) < 1:
        raise ValidationError("Las cantidades deben ser mayores que cero.")
    if not 0 <= discount_rate <= actor.role.max_discount:
        raise ValidationError(
            f"El descuento supera el máximo de tu rol: {number_format(actor.role.max_discount)} %."
        )


def _previous(
    actor, request_key, quantities, discount_rate, payment_method, customer
) -> Sale | None:
    sale = Sale.objects.filter(cashier=actor, request_key=request_key).first()
    if sale is None:
        return None
    if (
        dict(sale.lines.values_list("product_id", "quantity")) != quantities
        or sale.discount_rate != discount_rate
        or sale.payment_method != payment_method
        or sale.customer_id != (customer.pk if customer else None)
    ):
        raise ValidationError(REUSED_KEY)
    return sale


@transaction.atomic
def register_sale(
    actor,
    quantities: dict,
    *,
    discount_rate,
    expected_total,
    request_key,
    payment_method: str = Sale.Payment.CASH,
    customer: Customer | None = None,
) -> Sale:
    """Registra una venta de {id de producto: cantidad}.

    `expected_total` es lo que vio quien cobra. Solo sirve para detenerse si difiere del
    importe calculado aquí; nunca se guarda.
    """
    authorize(actor, "sales.create")
    if payment_method not in Sale.Payment.values:
        raise ValidationError("Elige un medio de pago válido.")
    if (
        customer is not None
        and not Customer.objects.filter(pk=customer.pk, verified_at__isnull=False).exists()
    ):
        raise ValidationError("El cliente no está verificado.")
    _validate(actor, quantities, discount_rate)
    stocks = lock_stocks(quantities)
    previous = _previous(actor, request_key, quantities, discount_rate, payment_method, customer)
    if previous is not None:
        return previous

    # Los precios se leen con las existencias ya bloqueadas, dentro de la transacción.
    products = Product.objects.filter(is_active=True).in_bulk(list(quantities))
    if len(products) != len(quantities):
        raise ValidationError("Un producto ya no está disponible. Revisa la venta.")
    # Las líneas conservan el orden en que se añadieron.
    amounts = quote([products[pk] for pk in quantities], quantities, discount_rate)
    shortages = [
        f"{products[stock.pk].name}: solo quedan {stock.quantity}."
        for stock in stocks
        if stock.quantity < quantities[stock.pk]
    ]
    if shortages:
        raise ValidationError(shortages)
    if amounts.total != expected_total:
        raise ValidationError("El total ha cambiado. Revísalo y vuelve a confirmar.")

    sale = Sale(
        cashier=actor,
        customer=customer,
        discount_rate=discount_rate,
        subtotal=amounts.subtotal,
        discount=amounts.discount,
        tax=amounts.tax,
        total=amounts.total,
        payment_method=payment_method,
        **_transfer_reference(payment_method),
        request_key=request_key,
    )
    save_unique(sale, REUSED_KEY, force_insert=True)
    SaleLine.objects.bulk_create(
        SaleLine(
            sale=sale,
            product=line.product,
            sku=line.product.sku,
            name=line.product.name,
            unit_price=line.product.price,
            tax_rate=line.product.tax_rate,
            quantity=line.quantity,
            discount=line.discount,
            tax=line.tax,
        )
        for line in amounts.lines
    )
    for stock in stocks:
        apply_change(
            stock,
            -quantities[stock.pk],
            kind=StockMovement.Kind.SALE,
            reason=StockMovement.Reason.SALE,
            actor=actor,
            sale=sale,
        )
    record(
        "sales.created",
        actor=actor,
        resource=sale,
        total=str(sale.total),
        discount_rate=str(discount_rate),
        payment=sale.get_payment_method_display(),
        products=len(stocks),
    )
    return sale


@transaction.atomic
def void_sale(actor, sale: Sale, *, reason: str) -> SaleVoid:
    """Anula la venta completa y repone sus existencias."""
    authorize(actor, "sales.void")
    if sale.cashier_id == actor.pk:
        raise PermissionDenied
    if not reason:
        raise ValidationError("Explica por qué se anula.")
    quantities = dict(sale.lines.values_list("product_id", "quantity"))
    # Dos anulaciones simultáneas compiten por las mismas existencias: la segunda espera aquí.
    stocks = lock_stocks(quantities)
    if SaleVoid.objects.filter(sale=sale).exists():
        raise ValidationError("Esta venta ya estaba anulada.")
    void = SaleVoid.objects.create(sale=sale, voided_by=actor, reason=reason)
    for stock in stocks:
        apply_change(
            stock,
            quantities[stock.pk],
            kind=StockMovement.Kind.VOID,
            reason=StockMovement.Reason.VOID,
            actor=actor,
            sale=sale,
        )
    record("sales.voided", actor=actor, resource=sale, total=str(sale.total))
    return void
