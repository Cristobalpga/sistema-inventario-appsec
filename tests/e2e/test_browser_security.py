import re
import uuid

import pytest
from playwright.sync_api import expect

from apps.catalog.models import Category
from apps.inventory import services as inventory
from apps.sales import services as sales

pytestmark = pytest.mark.django_db(transaction=True, serialized_rollback=True)

ATTACKS = (
    "<script>window.xss=1</script>",
    '"><img src=x onerror="window.xss=1">',
    "<svg onload=window.xss=1>",
)


def test_sec_06_stored_scripts_never_run(
    enter, make_user, make_product, make_sale, make_adjustment
):
    pages = ["/", "/categorias/", "/existencias/", "/movimientos/", "/ajustes/", "/ventas/"]
    pages += [f"/reportes/{name}/" for name in ("ventas", "productos", "inventario", "movimientos")]
    pages += ["/usuarios/", "/auditoria/", "/productos/"]
    keeper, supervisor = make_user("inventario"), make_user("supervisor")
    for attack in ATTACKS:
        category = Category.objects.create(name=attack)
        product = make_product(name=attack, description=attack, category=category, quantity=9)
        cashier = make_user("cajero", display_name=attack)
        sale = make_sale(product, cashier=cashier)
        sales.void_sale(supervisor, sale, reason=attack)
        inventory.register_movement(
            keeper,
            product,
            kind="exit",
            quantity=1,
            reason="other",
            note=attack,
            reference=attack,
            request_key=uuid.uuid4(),
        )
        adjustment = make_adjustment(product, keeper)
        pages += [f"/productos/{product.pk}/", f"/ventas/{sale.public_id}/"]
        pages += [f"/ajustes/{adjustment.pk}/", f"/usuarios/{cashier.pk}/"]
    page = enter(make_user("admin", display_name=ATTACKS[0]))
    for path in pages:
        assert page.goto(path).status == 200, path
        assert page.evaluate("window.xss") is None, path
        assert page.locator("main script, main svg, main img").count() == 0, path
    assert "window.xss" in page.content()


def test_csp_blocks_injected_scripts(enter, open_page, make_user):
    """Segunda barrera: aunque fallara el escape, el navegador no ejecutaría el código."""
    page = enter(make_user())
    page.evaluate(
        """() => {
            const inline = document.createElement('script');
            inline.textContent = 'window.xss = 1';
            document.body.append(inline);
            const image = document.createElement('div');
            image.innerHTML = '<img src="data:," onerror="window.xss = 1">';
            document.body.append(image);
        }"""
    )
    page.wait_for_timeout(200)
    assert page.evaluate("window.xss") is None
    assert open_page.problems
    assert all("Content Security Policy" in problem for problem in open_page.problems)
    open_page.problems.clear()


def test_going_back_after_logout_shows_nothing(enter, make_user, make_product, make_sale):
    cashier = make_user()
    sale = make_sale(make_product(name="Reservado", quantity=5), cashier=cashier)
    page = enter(cashier)
    page.goto(f"/ventas/{sale.public_id}/")
    expect(page.get_by_text("Reservado")).to_be_visible()
    page.get_by_role("button", name="Salir").click()
    page.go_back()
    expect(page).to_have_url(re.compile(r"/entrar/"))
    assert "Reservado" not in page.content()


@pytest.mark.parametrize("role", ["admin", "supervisor", "inventario", "cajero"])
def test_pages_are_usable_on_a_phone(enter, make_user, make_product, role):
    make_product(name="Nombre de producto bastante largo para una pantalla", quantity=5)
    page = enter(make_user(role), viewport={"width": 360, "height": 740})
    links = page.locator("header nav a").evaluate_all("all => all.map(a => a.pathname)")
    for path in links:
        page.goto(path)
        overflow = "document.documentElement.scrollWidth - document.documentElement.clientWidth"
        assert page.evaluate(overflow) <= 0, path
        # Todo campo visible tiene una etiqueta que lo describe.
        unlabelled = page.locator("main :is(input, select, textarea):not([type=hidden])")
        names = unlabelled.evaluate_all(
            "all => all.filter(e => !e.labels.length && !e.ariaLabel).map(e => e.name)"
        )
        assert names == [], path
        assert page.locator("h1").count() == 1, path
