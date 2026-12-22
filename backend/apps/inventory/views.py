from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST, require_safe

from apps.accounts.access import requires
from apps.catalog.services import visible_categories, visible_products
from apps.core.http import PAGE_SIZE, form_view, handle_form, run_action

from . import services
from .forms import (
    AdjustmentFilterForm,
    AdjustmentForm,
    DecisionForm,
    MinimumForm,
    MovementFilterForm,
    MovementForm,
    StockFilterForm,
)
from .models import AdjustmentRequest, Stock, StockMovement


def _product(request, product_id):
    products = visible_products(request.user).select_related("stock")
    return get_object_or_404(products, pk=product_id)


def _page(request, items):
    return Paginator(items, PAGE_SIZE).get_page(request.GET.get("page"))


def _matching(items, text):
    return items.filter(Q(product__name__icontains=text) | Q(product__sku__icontains=text))


@requires("stock.view")
@require_safe
def stock_list(request):
    # Quien solo vende ve la disponibilidad, no los mínimos ni las alertas.
    sees_alerts = request.user.can("movements.view")
    stocks = (
        Stock.objects.filter(product__in=visible_products(request.user))
        .select_related("product__category")
        .order_by("product__name", "product__sku")
    )
    filters = StockFilterForm(
        request.GET, categories=visible_categories(request.user), sees_alerts=sees_alerts
    )
    if filters.is_valid():
        data = filters.cleaned_data
        if data["q"]:
            stocks = _matching(stocks, data["q"])
        if data["category"]:
            stocks = stocks.filter(product__category=data["category"])
        if data.get("low"):
            stocks = stocks.low()
    else:
        stocks = stocks.none()
    context = {"filters": filters, "page": _page(request, stocks), "sees_alerts": sees_alerts}
    return render(request, "inventory/stock_list.html", context)


@requires("movements.create")
@form_view
def movement_create(request, product_id, kind):
    product = _product(request, product_id)
    return handle_form(
        request,
        MovementForm(request.POST or None, kind=kind),
        lambda data: services.register_movement(request.user, product, kind=kind, **data),
        template="inventory/stock_form.html",
        context={"product": product, "heading": f"Registrar {kind.label.lower()}"},
        success="Movimiento registrado.",
        to=lambda _: redirect("stock-list"),
    )


@requires("catalog.update")
@form_view
def minimum_update(request, product_id):
    product = _product(request, product_id)
    return handle_form(
        request,
        MinimumForm(request.POST or None, instance=product.stock),
        lambda data: services.set_minimum(request.user, product, data["minimum"]),
        template="inventory/stock_form.html",
        context={"product": product, "heading": "Inventario mínimo"},
        success="Mínimo guardado.",
        to=lambda _: redirect("stock-list"),
    )


@requires("adjustments.create")
@form_view
def adjustment_create(request, product_id):
    product = _product(request, product_id)
    form = AdjustmentForm(request.POST or None, initial={"expected": product.stock.quantity})
    return handle_form(
        request,
        form,
        lambda data: services.request_adjustment(request.user, product, **data),
        template="inventory/stock_form.html",
        context={
            "product": product,
            "heading": "Solicitar ajuste",
            "hint": "Cuenta las unidades físicas. El cambio se aplicará cuando otra persona "
            "lo apruebe.",
        },
        success="Ajuste enviado para aprobación.",
        to=lambda adjustment: redirect("adjustment-detail", adjustment.pk),
    )


@requires("movements.view")
@require_safe
def movement_list(request):
    movements = StockMovement.objects.select_related("product", "actor", "sale")
    filters = MovementFilterForm(request.GET)
    if filters.is_valid():
        data = filters.cleaned_data
        if data["q"]:
            movements = _matching(movements, data["q"])
        if data["kind"]:
            movements = movements.filter(kind=data["kind"])
        if data["since"]:
            movements = movements.filter(created_at__date__gte=data["since"])
        if data["until"]:
            movements = movements.filter(created_at__date__lte=data["until"])
    else:
        movements = movements.none()
    context = {"filters": filters, "page": _page(request, movements)}
    return render(request, "inventory/movement_list.html", context)


@requires("adjustments.view")
@require_safe
def adjustment_list(request):
    adjustments = AdjustmentRequest.objects.select_related("product", "requested_by")
    filters = AdjustmentFilterForm(request.GET)
    if not filters.is_valid():
        adjustments = adjustments.none()
    elif filters.cleaned_data["status"]:
        adjustments = adjustments.filter(status=filters.cleaned_data["status"])
    context = {"filters": filters, "page": _page(request, adjustments)}
    return render(request, "inventory/adjustment_list.html", context)


@requires("adjustments.view")
@require_safe
def adjustment_detail(request, adjustment_id):
    adjustment = get_object_or_404(
        AdjustmentRequest.objects.select_related("product__stock", "requested_by", "decided_by"),
        pk=adjustment_id,
    )
    pending = adjustment.status == AdjustmentRequest.Status.PENDING
    is_own = adjustment.requested_by_id == request.user.pk
    context = {
        "adjustment": adjustment,
        "pending": pending,
        "can_decide": pending and not is_own and request.user.can("adjustments.approve"),
    }
    return render(request, "inventory/adjustment_detail.html", context)


def _decide(request, adjustment_id, decision, success):
    adjustment = get_object_or_404(AdjustmentRequest, pk=adjustment_id)
    form = DecisionForm(request.POST)

    def action():
        if not form.is_valid():
            raise ValidationError("El comentario no puede superar 500 caracteres.")
        decision(request.user, adjustment, note=form.cleaned_data["note"])

    return run_action(request, action, success, "adjustment-detail", adjustment_id)


@requires("adjustments.approve")
@require_POST
def adjustment_approve(request, adjustment_id):
    return _decide(request, adjustment_id, services.approve_adjustment, "Ajuste aplicado.")


@requires("adjustments.approve")
@require_POST
def adjustment_reject(request, adjustment_id):
    return _decide(request, adjustment_id, services.reject_adjustment, "Ajuste rechazado.")
