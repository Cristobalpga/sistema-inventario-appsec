"""Reglas del catálogo. Cada operación y su evento de auditoría comparten transacción."""

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.accounts.access import authorize
from apps.audit.services import record
from apps.core.db import save_unique
from apps.inventory.models import Stock

from .models import Category, PriceHistory, Product

DUPLICATE_SKU = "Ya existe un producto con ese SKU."
DUPLICATE_CATEGORY = "Ya existe una categoría con ese nombre."


def visible_products(user):
    """Alcance por objeto: sin permiso para los inactivos, es como si no existieran."""
    products = Product.objects.select_related("category")
    return products if user.can("catalog.view_inactive") else products.filter(is_active=True)


def visible_categories(user):
    categories = Category.objects.all()
    return categories if user.can("catalog.view_inactive") else categories.filter(is_active=True)


def _lock_category(category: Category) -> Category:
    """Evita que se desactive mientras recibe un producto. Se bloquea antes que el producto."""
    return Category.objects.select_for_update().get(pk=category.pk)


def _require_active(category: Category) -> None:
    if not category.is_active:
        raise ValidationError("La categoría está desactivada.")


def _lock(product: Product) -> Product:
    return Product.objects.select_for_update().get(pk=product.pk)


def _apply(instance, values: dict) -> list[str]:
    changed = [name for name, value in values.items() if getattr(instance, name) != value]
    for name in changed:
        setattr(instance, name, values[name])
    return changed


def _remember_price(actor, product):
    PriceHistory.objects.create(
        product=product, price=product.price, tax_rate=product.tax_rate, changed_by=actor
    )


@transaction.atomic
def create_product(actor, *, sku, name, description, category, price, tax_rate) -> Product:
    authorize(actor, "catalog.create")
    authorize(actor, "prices.update")
    category = _lock_category(category)
    _require_active(category)
    product = Product(
        sku=sku,
        name=name,
        description=description,
        category=category,
        price=price,
        tax_rate=tax_rate,
    )
    product.full_clean()
    save_unique(product, DUPLICATE_SKU, force_insert=True)
    Stock.objects.create(product=product)
    _remember_price(actor, product)
    record(
        "products.created",
        actor=actor,
        resource=product,
        sku=sku,
        price=str(price),
        tax_rate=str(tax_rate),
    )
    return product


@transaction.atomic
def update_product(actor, product, *, sku, name, description, category) -> None:
    authorize(actor, "catalog.update")
    category = _lock_category(category)
    product = _lock(product)
    if category.pk != product.category_id:
        _require_active(category)
    before = product.sku
    values = {"sku": sku, "name": name, "description": description, "category": category}
    changed = _apply(product, values)
    if not changed:
        return
    product.full_clean()
    save_unique(product, DUPLICATE_SKU, update_fields=changed)
    details = {"sku_before": before, "sku_after": sku} if "sku" in changed else {}
    record("products.updated", actor=actor, resource=product, fields=changed, **details)


@transaction.atomic
def change_price(actor, product, *, price, tax_rate) -> None:
    authorize(actor, "prices.update")
    product = _lock(product)
    before = {"price": str(product.price), "tax_rate": str(product.tax_rate)}
    changed = _apply(product, {"price": price, "tax_rate": tax_rate})
    if not changed:
        return
    product.full_clean()
    product.save(update_fields=changed)
    _remember_price(actor, product)
    after = {"price": str(product.price), "tax_rate": str(product.tax_rate)}
    record("products.price_changed", actor=actor, resource=product, before=before, after=after)


@transaction.atomic
def set_product_active(actor, product, active: bool) -> None:
    authorize(actor, "catalog.deactivate")
    category = _lock_category(product.category)
    product = _lock(product)
    if product.category_id != category.pk:
        raise ValidationError("Otra persona cambió la categoría. Vuelve a intentarlo.")
    if active:
        _require_active(category)
    if product.is_active == active:
        return
    product.is_active = active
    product.save(update_fields=["is_active"])
    record(
        "products.activated" if active else "products.deactivated", actor=actor, resource=product
    )


@transaction.atomic
def create_category(actor, *, name) -> Category:
    authorize(actor, "catalog.create")
    category = Category(name=name)
    category.full_clean()
    save_unique(category, DUPLICATE_CATEGORY, force_insert=True)
    record("categories.created", actor=actor, resource=category, name=name)
    return category


@transaction.atomic
def rename_category(actor, category, *, name) -> None:
    authorize(actor, "catalog.update")
    category = Category.objects.select_for_update().get(pk=category.pk)
    before = category.name
    if not _apply(category, {"name": name}):
        return
    category.full_clean()
    save_unique(category, DUPLICATE_CATEGORY, update_fields=["name"])
    record("categories.updated", actor=actor, resource=category, before=before, after=name)


@transaction.atomic
def set_category_active(actor, category, active: bool) -> None:
    authorize(actor, "catalog.deactivate")
    category = Category.objects.select_for_update().get(pk=category.pk)
    if category.is_active == active:
        return
    if not active and category.products.filter(is_active=True).exists():
        raise ValidationError("Desactiva o mueve antes los productos activos de esta categoría.")
    category.is_active = active
    category.save(update_fields=["is_active"])
    action = "categories.activated" if active else "categories.deactivated"
    record(action, actor=actor, resource=category)
