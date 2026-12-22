import uuid

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST, require_safe

from apps.accounts.access import requires
from apps.audit.services import Outcome, record
from apps.catalog.services import visible_products
from apps.core.http import PAGE_SIZE, form_view, run_action

from . import services
from .forms import SaleFilterForm, SaleForm, VoidForm, read_quantities
from .pricing import quote

MAX_MATCHES = 10


@requires("sales.view_own")
@require_safe
def sale_list(request):
    sees_all = request.user.can("sales.view_all")
    sales = services.visible_sales(request.user).select_related("cashier", "void")
    filters = SaleFilterForm(request.GET, sees_all=sees_all)
    if filters.is_valid():
        data = filters.cleaned_data
        if data["number"]:
            sales = sales.filter(pk=data["number"])
        if data["since"]:
            sales = sales.filter(created_at__date__gte=data["since"])
        if data["until"]:
            sales = sales.filter(created_at__date__lte=data["until"])
        if data["status"]:
            sales = sales.filter(void__isnull=data["status"] == "valid")
        if data["payment"]:
            sales = sales.filter(payment_method=data["payment"])
        if data.get("cashier"):
            sales = sales.filter(cashier=data["cashier"])
    else:
        sales = sales.none()
    page = Paginator(sales, PAGE_SIZE).get_page(request.GET.get("page"))
    context = {"filters": filters, "page": page, "sees_all": sees_all}
    return render(request, "sales/sale_list.html", context)


def _find(products, data) -> list:
    """Un SKU exacto gana; si no, busca por parte del SKU o del nombre."""
    if data["pick"]:
        return list(products.filter(pk=data["pick"]))
    text = data["search"]
    exact = products.filter(sku=text.upper())
    partial = products.filter(Q(name__icontains=text) | Q(sku__icontains=text))
    return list(exact) or list(partial[: MAX_MATCHES + 1])


@requires("sales.create")
@form_view
def sale_create(request):
    """Prepara la venta. Cada envío la recalcula; solo «Registrar venta» la confirma."""
    data = request.POST if request.method == "POST" else None
    role = request.user.role
    form = SaleForm(data, max_discount=role.max_discount, initial={"request_key": uuid.uuid4()})
    quantities, problems = read_quantities(request.POST)
    products = visible_products(request.user).filter(is_active=True).select_related("stock")
    matches, discount_rate = [], 0

    if form.is_bound and form.has_error("national_id", "not_found"):
        # Una serie de búsquedas fallidas delata a quien prueba cédulas. No se guarda cuál.
        record("customers.lookup_failed", actor=request.user, outcome=Outcome.FAILURE)
    if form.is_bound and form.is_valid():
        cleaned = form.cleaned_data
        discount_rate = cleaned["discount_rate"]
        if "register" in request.POST:
            if not problems:
                try:
                    sale = services.register_sale(
                        request.user,
                        quantities,
                        discount_rate=discount_rate,
                        expected_total=cleaned["expected_total"],
                        request_key=cleaned["request_key"],
                        payment_method=cleaned["payment_method"],
                        customer=cleaned["customer"],
                    )
                except ValidationError as error:
                    problems += error.messages
                else:
                    messages.success(request, f"{sale} registrada.")
                    return redirect("sale-detail", sale.public_id)
        elif cleaned["pick"] or cleaned["search"]:
            matches = _find(products, cleaned)
            if len(matches) == 1:
                product = matches.pop()
                quantities[product.pk] = quantities.get(product.pk, 0) + 1
            elif not matches:
                problems.append("Ningún producto disponible coincide con la búsqueda.")

    found = {product.pk: product for product in products.filter(pk__in=quantities)}
    if len(found) != len(quantities):
        problems.append("Un producto ya no está disponible y se quitó de la venta.")
    # Se conserva el orden en que se añadieron.
    amounts = quote([found[pk] for pk in quantities if pk in found], quantities, discount_rate)
    context = {
        "form": form,
        "customer": form.cleaned_data.get("customer") if form.is_bound else None,
        "quote": amounts,
        "problems": problems,
        "matches": matches[:MAX_MATCHES],
        "more_matches": len(matches) > MAX_MATCHES,
        "max_discount": role.max_discount,
    }
    status = 400 if problems or form.errors else 200
    return render(request, "sales/sale_form.html", context, status=status)


def _sale(request, sale_id):
    # Del cliente solo hace falta el usuario: sus datos cifrados no se leen.
    sales = (
        services.visible_sales(request.user)
        .select_related("cashier", "customer", "void__voided_by")
        .defer("customer__national_id", "customer__phone", "customer__address")
    )
    return get_object_or_404(sales, public_id=sale_id)


@requires("sales.view_own")
@require_safe
def sale_detail(request, sale_id):
    sale = _sale(request, sale_id)
    context = {
        "sale": sale,
        "lines": sale.lines.all(),
        "is_own": sale.cashier_id == request.user.pk,
    }
    return render(request, "sales/sale_detail.html", context)


@requires("sales.void")
@require_POST
def sale_void(request, sale_id):
    sale = _sale(request, sale_id)
    form = VoidForm(request.POST)

    def action():
        if not form.is_valid():
            raise ValidationError("Explica el motivo, con un máximo de 500 caracteres.")
        services.void_sale(request.user, sale, reason=form.cleaned_data["reason"])

    success = "Venta anulada. Las existencias se han repuesto."
    return run_action(request, action, success, "sale-detail", sale_id)
