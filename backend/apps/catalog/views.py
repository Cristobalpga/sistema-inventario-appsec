from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST, require_safe

from apps.accounts.access import requires
from apps.core.forms import StateForm
from apps.core.http import PAGE_SIZE, form_status, form_view, run_action

from . import services
from .forms import CategoryForm, CreateProductForm, PriceForm, ProductFilterForm, ProductForm


def _product(request, product_id):
    return get_object_or_404(services.visible_products(request.user), pk=product_id)


def _category(request, category_id):
    return get_object_or_404(services.visible_categories(request.user), pk=category_id)


def _edit(request, form, save, *, template, context, success, to):
    """Muestra un formulario y, si es válido, guarda con el servicio indicado."""
    if request.method == "POST" and form.is_valid():
        try:
            result = save(form.cleaned_data)
        except ValidationError as error:
            form.add_error(None, error.messages)
        else:
            messages.success(request, success)
            return to(result)
    return render(request, template, {"form": form, **context}, status=form_status(form))


@requires("catalog.view")
@require_safe
def product_list(request):
    products = services.visible_products(request.user)
    filters = ProductFilterForm(
        request.GET,
        categories=services.visible_categories(request.user),
        sees_inactive=request.user.can("catalog.view_inactive"),
    )
    if filters.is_valid():
        data = filters.cleaned_data
        if data["q"]:
            products = products.filter(Q(name__icontains=data["q"]) | Q(sku__icontains=data["q"]))
        if data["category"]:
            products = products.filter(category=data["category"])
        if data.get("active"):
            products = products.filter(is_active=data["active"] == "1")
        products = products.order_by(*filters.ORDERS[data["order"]])
    else:
        products = products.none()
    page = Paginator(products, PAGE_SIZE).get_page(request.GET.get("page"))
    return render(request, "catalog/product_list.html", {"filters": filters, "page": page})


@requires("catalog.create")
@form_view
def product_create(request):
    return _edit(
        request,
        CreateProductForm(request.POST or None),
        lambda data: services.create_product(request.user, **data),
        template="catalog/product_create.html",
        context={},
        success="Producto creado.",
        to=lambda product: redirect("product-detail", product.pk),
    )


@requires("catalog.view")
@require_safe
def product_detail(request, product_id):
    product = _product(request, product_id)
    history = []
    if request.user.can("prices.update"):
        history = product.price_history.select_related("changed_by")[:20]
    return render(request, "catalog/product_detail.html", {"product": product, "history": history})


@requires("catalog.update")
@form_view
def product_update(request, product_id):
    product = _product(request, product_id)
    return _edit(
        request,
        ProductForm(request.POST or None, instance=product),
        lambda data: services.update_product(request.user, product, **data),
        template="catalog/product_form.html",
        context={"product_id": product_id, "heading": "Editar producto"},
        success="Producto guardado.",
        to=lambda _: redirect("product-detail", product_id),
    )


@requires("prices.update")
@form_view
def product_price(request, product_id):
    product = _product(request, product_id)
    return _edit(
        request,
        PriceForm(request.POST or None, instance=product),
        lambda data: services.change_price(request.user, product, **data),
        template="catalog/product_form.html",
        context={"product_id": product_id, "heading": f"Precio de {product.name}"},
        success="Precio guardado.",
        to=lambda _: redirect("product-detail", product_id),
    )


@requires("catalog.deactivate")
@require_POST
def product_state(request, product_id):
    product = _product(request, product_id)
    form = StateForm(request.POST)
    # Quien no puede ver productos inactivos dejaría de encontrar la ficha.
    sees_inactive = request.user.can("catalog.view_inactive")
    return run_action(
        request,
        lambda: services.set_product_active(request.user, product, form.value()),
        "Estado guardado.",
        *(["product-detail", product_id] if sees_inactive else ["product-list"]),
    )


@requires("catalog.view")
@require_safe
def category_list(request):
    active_products = Count("products", filter=Q(products__is_active=True))
    # Al agrupar, Django descarta el orden predeterminado del modelo.
    categories = services.visible_categories(request.user).annotate(total=active_products)
    categories = categories.order_by("name")
    return render(request, "catalog/category_list.html", {"categories": categories})


@requires("catalog.create")
@form_view
def category_create(request):
    return _edit(
        request,
        CategoryForm(request.POST or None),
        lambda data: services.create_category(request.user, **data),
        template="catalog/category_form.html",
        context={},
        success="Categoría creada.",
        to=lambda _: redirect("category-list"),
    )


@requires("catalog.update")
@form_view
def category_update(request, category_id):
    category = _category(request, category_id)
    return _edit(
        request,
        CategoryForm(request.POST or None, instance=category),
        lambda data: services.rename_category(request.user, category, **data),
        template="catalog/category_form.html",
        context={"category_id": category_id, "is_active": category.is_active},
        success="Categoría guardada.",
        to=lambda _: redirect("category-list"),
    )


@requires("catalog.deactivate")
@require_POST
def category_state(request, category_id):
    category = _category(request, category_id)
    form = StateForm(request.POST)
    return run_action(
        request,
        lambda: services.set_category_active(request.user, category, form.value()),
        "Estado guardado.",
        "category-list",
    )
