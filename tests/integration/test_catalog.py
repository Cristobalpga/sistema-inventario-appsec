from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import transaction
from django.db.utils import IntegrityError

from apps.audit.models import AuditEvent
from apps.catalog import services
from apps.catalog.models import Category, PriceHistory, Product

pytestmark = pytest.mark.django_db


@pytest.fixture
def stock_client(make_user, sign_in):
    return sign_in(make_user("inventario", username="inventarista"))


@pytest.fixture
def product_data():
    category = Category.objects.create(name="Bebidas")
    return {
        "sku": "caf-250",
        "name": "Café",
        "description": "Molido",
        "category": category.pk,
        "price": "4.50",
        "tax_rate": "10",
    }


def test_create_product(stock_client, product_data):
    response = stock_client.post("/productos/nuevo/", product_data)
    product = Product.objects.get()
    assert response.url == f"/productos/{product.pk}/"
    assert (product.sku, product.price, product.tax_rate) == ("CAF-250", Decimal("4.50"), 10)
    assert product.price_history.get().price == Decimal("4.50")
    event = AuditEvent.objects.get(action="products.created")
    assert event.details == {"sku": "CAF-250", "price": "4.50", "tax_rate": "10"}
    page = stock_client.get(response.url).content.decode()
    assert "$ 4,50" in page
    assert "inventarista" in page


@pytest.mark.parametrize(
    "changes",
    [
        {"price": "-0.01"},
        {"price": "1.005"},
        {"price": "NaN"},
        {"price": "Infinity"},
        {"price": "1e20"},
        {"price": "99999999999.00"},
        {"price": ""},
        {"tax_rate": "-1"},
        {"tax_rate": "100.01"},
        {"sku": ""},
        {"sku": "CON ESPACIO"},
        {"sku": "CAFÉ"},
        {"sku": "A" * 41},
        {"sku": "usado-1"},
        {"name": " "},
        {"description": "x" * 2001},
        {"category": "00000000-0000-0000-0000-000000000000"},
        {"category": "no-es-uuid"},
    ],
)
def test_invalid_product_is_rejected(stock_client, make_product, product_data, changes):
    make_product(sku="USADO-1", is_active=False)
    assert stock_client.post("/productos/nuevo/", product_data | changes).status_code == 400
    assert Product.objects.count() == 1


def test_price_zero_is_allowed(stock_client, product_data):
    zero = {"price": "0", "tax_rate": "0"}
    assert stock_client.post("/productos/nuevo/", product_data | zero).status_code == 302


def test_database_rejects_invalid_values(make_product):
    make_product(sku="A-1")
    for fields in ({"price": -1}, {"tax_rate": 101}, {"sku": "A-1"}):
        with pytest.raises(IntegrityError), transaction.atomic():
            make_product(**fields)


def test_price_change_keeps_history(stock_client, make_product):
    product = make_product()
    url = f"/productos/{product.pk}/precio/"
    assert stock_client.post(url, {"price": "12.00", "tax_rate": "21"}).status_code == 302
    # Guardar sin cambios no ensucia el historial.
    assert stock_client.post(url, {"price": "12.00", "tax_rate": "21"}).status_code == 302
    assert [h.price for h in product.price_history.all()] == [Decimal("12.00")]
    details = AuditEvent.objects.get(action="products.price_changed").details
    assert details["before"] == {"price": "10.00", "tax_rate": "21.00"}
    assert details["after"]["price"] == "12.00"


def test_update_product(stock_client, make_product):
    product, other = make_product(), Category.objects.create(name="Otra")
    data = {"sku": "nuevo", "name": "Nuevo", "description": "", "category": other.pk}
    url = f"/productos/{product.pk}/editar/"
    assert stock_client.post(url, data).status_code == 302
    product.refresh_from_db()
    assert (product.sku, product.category) == ("NUEVO", other)
    details = AuditEvent.objects.get(action="products.updated").details
    assert details["fields"] == ["sku", "name", "category"]
    assert (details["sku_before"], details["sku_after"]) == ("SKU-1", "NUEVO")


def test_edit_form_keeps_current_values(stock_client, make_product):
    """Guardar un formulario sin tocarlo no debe cambiar nada."""
    product = make_product(price=Decimal("1234.50"), description="Línea 1")
    for name in ("editar", "precio"):
        url = f"/productos/{product.pk}/{name}/"
        form = stock_client.get(url).context["form"]
        body = stock_client.get(url).content.decode()
        if name == "precio":
            assert 'value="1234.50"' in body
        assert stock_client.post(url, {f: form[f].value() for f in form.fields}).status_code == 302
    assert Product.objects.filter(pk=product.pk).values().get() == {
        f.attname: getattr(product, f.attname) for f in Product._meta.concrete_fields
    }
    assert not AuditEvent.objects.filter(action__startswith="products.").exists()


def test_category_rules(stock_client, make_product):
    product = make_product()
    category = product.category
    state = f"/categorias/{category.pk}/estado/"
    stock_client.post(state, {"active": "0"})
    category.refresh_from_db()
    assert category.is_active
    stock_client.post(f"/productos/{product.pk}/estado/", {"active": "0"})
    stock_client.post(state, {"active": "0"})
    category.refresh_from_db()
    assert not category.is_active
    stock_client.post(f"/productos/{product.pk}/estado/", {"active": "1"})
    product.refresh_from_db()
    assert not product.is_active


def test_category_names_are_unique_ignoring_case(stock_client):
    assert stock_client.post("/categorias/nueva/", {"name": "Bebidas"}).status_code == 302
    assert stock_client.post("/categorias/nueva/", {"name": "bebidas"}).status_code == 400
    category = Category.objects.get()
    url = f"/categorias/{category.pk}/"
    assert stock_client.post(url, {"name": "BEBIDAS"}).status_code == 302
    category.refresh_from_db()
    assert category.name == "BEBIDAS"


def test_filters_order_and_pages(stock_client, make_product):
    category = Category.objects.create(name="Grande")
    for number in range(30):
        make_product(category=category, price=Decimal(number), name=f"Cosa {number:02}")
    make_product(sku="AGUA-1", name="Agua", is_active=False)

    def listing(**query):
        return stock_client.get("/productos/", query).context["page"]

    assert listing(category=category.pk).paginator.num_pages == 2
    assert [p.sku for p in listing(q="agua-")] == ["AGUA-1"]
    assert [p.name for p in listing(active="0")] == ["Agua"]
    assert [p.price for p in listing(order="-price")][:2] == [29, 28]
    assert listing(category=category.pk, page="2").number == 2
    assert listing(page="basura").number == 1


def test_demo_catalog(monkeypatch):
    monkeypatch.setenv("ALLOW_DEMO_DATA", "1")
    call_command("seed_demo")
    call_command("seed_demo")
    assert (Product.objects.count(), PriceHistory.objects.count()) == (4, 4)


def test_stale_product_cannot_open_in_a_closed_category(make_user, make_product):
    """Regresión: activar comprobaba la categoría anterior si alguien movía el producto."""
    actor, product = make_user("inventario"), make_product(is_active=False)
    stale = Product.objects.get(pk=product.pk)
    closed = Category.objects.create(name="Cerrada", is_active=False)
    Product.objects.filter(pk=product.pk).update(category=closed)
    with pytest.raises(ValidationError):
        services.set_product_active(actor, stale, True)
    with pytest.raises(ValidationError):
        values = {"sku": "X", "name": "X", "description": ""}
        services.update_product(actor, make_product(), category=closed, **values)


def test_product_in_a_closed_category_can_still_be_edited(make_user, make_product):
    closed = Category.objects.create(name="Cerrada", is_active=False)
    product = make_product(category=closed, is_active=False)
    values = {"sku": product.sku, "name": "Corregido", "description": ""}
    services.update_product(make_user("inventario"), product, category=closed, **values)
    assert Product.objects.get(pk=product.pk).name == "Corregido"


def test_categories_are_listed_alphabetically(stock_client, make_product):
    for name in ("Limpieza", "Alimentos", "Papelería"):
        make_product(category=Category.objects.create(name=name))
    listed = [c.name for c in stock_client.get("/categorias/").context["categories"]]
    assert listed == ["Alimentos", "Limpieza", "Papelería"]
