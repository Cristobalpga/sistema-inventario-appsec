"""Consultas de cada reporte. Solo leen, y solo dentro de lo que la persona puede consultar."""

from decimal import Decimal

from django.db.models import Count, F, FilteredRelation, Q, Sum
from django.db.models.functions import Coalesce, TruncDate, TruncMonth

from apps.audit.actions import ACTIONS, describe
from apps.audit.models import AuditEvent
from apps.catalog.services import visible_products
from apps.core.templatetags.money import money
from apps.inventory.models import StockMovement
from apps.sales.models import SaleLine
from apps.sales.services import visible_sales

from .engine import Column, Report

ZERO = Decimal("0.00")
Kind = StockMovement.Kind


def sales_by_period(form) -> Report:
    data = form.cleaned_data
    by_month = data["group"] == "month"
    sales = visible_sales(form.user).filter(**form.period())
    if data["cashier"]:
        sales = sales.filter(cashier=data["cashier"])
    valid, voided = Q(void__isnull=True), Q(void__isnull=False)

    def total(field, condition=valid):
        return Coalesce(Sum(field, filter=condition), ZERO)

    trunc = TruncMonth if by_month else TruncDate
    rows = list(
        sales.annotate(period=trunc("created_at"))
        .values("period")
        .annotate(
            count=Count("pk", filter=valid),
            net=total("subtotal") - total("discount"),
            discounts=total("discount"),
            taxes=total("tax"),
            amount=total("total"),
            void_count=Count("pk", filter=voided),
            void_amount=total("total", voided),
        )
        .order_by("period")
    )

    def add(name):
        return sum(row[name] for row in rows) if rows else 0

    return Report(
        columns=[
            Column("Periodo", (lambda row: f"{row['period']:%Y-%m}") if by_month else "period"),
            Column("Ventas", "count", is_number=True),
            Column("Descuentos", "discounts", is_money=True),
            Column("Importe sin impuesto", "net", is_money=True),
            Column("Impuesto", "taxes", is_money=True),
            Column("Total", "amount", is_money=True),
            Column("Anuladas", "void_count", is_number=True),
            Column("Importe anulado", "void_amount", is_money=True),
        ],
        rows=rows,
        totals=[
            ("Ventas", str(add("count"))),
            ("Importe sin impuesto", money(add("net"))),
            ("Impuesto", money(add("taxes"))),
            ("Total", money(add("amount"))),
            ("Anuladas", f"{add('void_count')} · {money(add('void_amount'))}"),
        ],
    )


def top_products(form) -> Report:
    data = form.cleaned_data
    sales = visible_sales(form.user).filter(void__isnull=True, **form.period())
    lines = SaleLine.objects.filter(sale__in=sales)
    if data["category"]:
        lines = lines.filter(product__category=data["category"])
    first, second = ("amount", "units") if data["order"] == "amount" else ("units", "amount")
    rows = (
        lines.values("product__sku", "product__name", "product__category__name")
        .annotate(
            units=Sum("quantity"),
            sales=Count("sale"),
            amount=Sum(F("unit_price") * F("quantity") - F("discount")),
        )
        .order_by(f"-{first}", f"-{second}", "product__sku")
    )
    return Report(
        columns=[
            Column("SKU", "product__sku"),
            Column("Producto", "product__name"),
            Column("Categoría", "product__category__name"),
            Column("Unidades", "units", is_number=True),
            Column("Ventas", "sales", is_number=True),
            Column("Importe sin impuesto", "amount", is_money=True),
        ],
        # Hay como mucho una fila por producto: leerlas de una vez evita repetir la consulta.
        rows=list(rows),
    )


def inventory(form) -> Report:
    data = form.cleaned_data
    products = visible_products(form.user)
    if data["category"]:
        products = products.filter(category=data["category"])
    is_low = Q(is_active=True, stock__quantity__lte=F("stock__minimum"))
    if data["low"]:
        products = products.filter(is_low)
    in_period = Q(**form.period("movements__created_at"))

    def moved(kind):
        return Coalesce(Sum("period__delta", filter=Q(period__kind=kind)), 0)

    rows = (
        products.annotate(period=FilteredRelation("movements", condition=in_period))
        .annotate(**{f"moved_{kind}": moved(kind) for kind in Kind.values})
        .select_related("category", "stock")
        .order_by("name", "sku")
    )

    def notice(product):
        if not product.is_active:
            return "Inactivo"
        if not product.stock.is_low:
            return ""
        return "Bajo" if product.stock.quantity else "Agotado"

    return Report(
        columns=[
            Column("SKU", "sku"),
            Column("Producto", "name"),
            Column("Categoría", lambda product: product.category.name),
            Column("Entradas", "moved_entry", is_number=True),
            Column("Salidas", "moved_exit", is_number=True),
            Column("Ajustes", "moved_adjustment", is_number=True),
            Column("Ventas", "moved_sale", is_number=True),
            Column("Anulaciones", "moved_void", is_number=True),
            Column("Existencias hoy", lambda product: product.stock.quantity, is_number=True),
            Column("Mínimo", lambda product: product.stock.minimum, is_number=True),
            Column("Aviso", notice),
        ],
        rows=rows,
    )


def movements(form) -> Report:
    data = form.cleaned_data
    rows = StockMovement.objects.filter(**form.period()).select_related("product", "actor", "sale")
    if data["q"]:
        rows = rows.filter(
            Q(product__name__icontains=data["q"]) | Q(product__sku__icontains=data["q"])
        )
    if data["kind"]:
        rows = rows.filter(kind=data["kind"])
    return Report(
        columns=[
            Column("Fecha", "created_at"),
            Column("SKU", lambda movement: movement.product.sku),
            Column("Producto", lambda movement: movement.product.name),
            Column("Tipo", lambda movement: movement.get_kind_display()),
            Column("Cantidad", "delta", is_number=True),
            Column("Saldo", "balance", is_number=True),
            Column("Motivo", lambda movement: movement.get_reason_display()),
            Column("Referencia", lambda movement: movement.sale or movement.reference),
            Column("Nota", "note"),
            Column("Persona", "actor"),
        ],
        rows=rows,
    )


def audit(form) -> Report:
    data = form.cleaned_data
    events = AuditEvent.objects.filter(**form.period()).select_related("actor")
    for name in ("actor", "action", "outcome"):
        if data[name]:
            events = events.filter(**{name: data[name]})
    if data["reference"]:
        events = events.filter(Q(resource_id=data["reference"]) | Q(request_id=data["reference"]))
    return Report(
        columns=[
            Column("Fecha", "created_at"),
            Column("Persona", lambda event: event.actor or "—"),
            Column("Acción", lambda event: ACTIONS.get(event.action, event.action)),
            Column("Resultado", lambda event: event.get_outcome_display()),
            Column("Recurso", lambda event: f"{event.resource_type} {event.resource_id}".strip()),
            Column("Detalles", lambda event: describe(event.details)),
            Column("IP", lambda event: event.ip_address or "—"),
            Column("Correlación", "request_id"),
        ],
        rows=events,
    )
