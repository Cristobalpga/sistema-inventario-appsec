"""SEC-06 y autorización por objeto del catálogo."""

import uuid
from decimal import Decimal

import pytest
from django.db import transaction
from django.db.utils import ProgrammingError

from apps.accounts.models import RolePermission
from apps.catalog.models import Category, PriceHistory, Product

pytestmark = pytest.mark.django_db
SCRIPT = "<script>alert(1)</script>\"'><img src=x onerror=alert(2)>"


def test_sec_06_stored_markup_is_escaped(make_user, make_product, sign_in):
    client = sign_in(make_user("inventario", display_name=SCRIPT))
    category = Category.objects.create(name=SCRIPT[:80])
    product = make_product(name=SCRIPT, description=SCRIPT, category=category)
    pages = [
        "/",
        "/productos/",
        f"/productos/{product.pk}/",
        f"/productos/{product.pk}/editar/",
        f"/productos/{product.pk}/precio/",
        "/categorias/",
        f"/categorias/{category.pk}/",
    ]
    for page in pages:
        response = client.get(page)
        body = response.content.decode()
        assert "&lt;script&gt;" in body, page
        assert "<script" not in body, page
        assert "<img" not in body, page
        assert "script-src 'self'" in response.headers["Content-Security-Policy"]


def test_sec_06_reflected_search_is_escaped(make_user, sign_in):
    client = sign_in(make_user("cajero"))
    body = client.get("/productos/", {"q": SCRIPT[:100]}).content.decode()
    assert "<script" not in body


@pytest.mark.parametrize("role", ["cajero", "supervisor"])
def test_inactive_products_do_not_exist_for_other_roles(make_user, make_product, sign_in, role):
    client = sign_in(make_user(role))
    hidden = make_product(name="Oculto", is_active=False)
    closed = Category.objects.create(name="Cerrada", is_active=False)
    assert client.get(f"/productos/{hidden.pk}/").status_code == 404
    assert client.get(f"/productos/{uuid.uuid4()}/").status_code == 404
    for query in ({}, {"active": "0"}, {"q": "oculto"}, {"category": closed.pk}):
        body = client.get("/productos/", query).content.decode()
        assert "Oculto" not in body
        assert "Cerrada" not in body
    assert "Cerrada" not in client.get("/categorias/").content.decode()


def test_price_history_is_only_for_those_who_set_prices(make_user, make_product, sign_in):
    product = make_product()
    author = make_user("inventario")
    PriceHistory.objects.create(product=product, price=7, tax_rate=0, changed_by=author)
    for role, visible in (("cajero", False), ("inventario", True)):
        body = sign_in(make_user(role)).get(f"/productos/{product.pk}/").content.decode()
        assert ("Historial de precios" in body) is visible


def test_edit_form_cannot_change_price_or_state(make_user, make_product, sign_in):
    product = make_product()
    data = {
        "sku": product.sku,
        "name": "Nuevo",
        "description": "",
        "category": product.category_id,
        "price": "0.01",
        "tax_rate": "0",
        "is_active": "0",
        "id": str(uuid.uuid4()),
    }
    client = sign_in(make_user("inventario"))
    assert client.post(f"/productos/{product.pk}/editar/", data).status_code == 302
    saved = Product.objects.get(pk=product.pk)
    assert (saved.name, saved.price, saved.tax_rate) == ("Nuevo", product.price, product.tax_rate)
    assert saved.is_active


def test_creating_a_product_also_needs_the_price_permission(make_user, sign_in):
    RolePermission.objects.filter(role="inventario", codename="prices.update").delete()
    category = Category.objects.create(name="Bebidas")
    data = {"sku": "A", "name": "A", "category": category.pk, "price": "1", "tax_rate": "0"}
    client = sign_in(make_user("inventario"))
    assert client.post("/productos/nuevo/", data).status_code == 403
    assert not Product.objects.exists()
    assert "Crear producto" not in client.get("/productos/").content.decode()


@pytest.mark.parametrize(
    "query",
    [
        {"q": "' OR 1=1 --"},
        {"q": "%"},
        {"order": "category__name"},
        {"order": "price; DROP TABLE catalog_product"},
        {"category": "' OR '1'='1"},
        {"q": "\x00"},
        {"page": "1 UNION SELECT 1"},
    ],
)
def test_filters_do_not_alter_the_query(make_user, make_product, sign_in, query):
    make_product()
    response = sign_in(make_user("cajero")).get("/productos/", query)
    assert response.status_code == 200
    if "page" not in query:
        assert not response.context["page"].object_list


def test_price_history_cannot_be_altered(make_user, make_product):
    PriceHistory.objects.create(
        product=make_product(), price=Decimal(1), tax_rate=0, changed_by=make_user()
    )
    for attempt in (
        lambda: PriceHistory.objects.update(price=0),
        lambda: PriceHistory.objects.all().delete(),
        lambda: Product.objects.all()._raw_delete("default"),
    ):
        with pytest.raises(ProgrammingError), transaction.atomic():
            attempt()
