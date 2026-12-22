import re

import pytest
from playwright.sync_api import expect

from apps.accounts import services
from apps.accounts.models import User
from apps.inventory.models import Stock
from apps.sales.models import Sale

pytestmark = pytest.mark.django_db(transaction=True, serialized_rollback=True)


def test_cashier_sells_and_supervisor_voids(enter, make_user, make_product):
    product = make_product(sku="CAF-1", name="Café", price="4.50", tax_rate="10", quantity=10)
    page = enter(make_user("cajero"))
    page.get_by_role("link", name="Nueva venta").click()
    # Como un lector de códigos: escribe el SKU y pulsa Intro.
    for _ in range(3):
        page.locator("#search").fill("CAF-1")
        page.locator("#search").press("Enter")
        expect(page.get_by_label("Cantidad de Café")).to_be_visible()
    expect(page.get_by_label("Cantidad de Café")).to_have_value("3")
    page.get_by_label("Descuento").fill("5")
    page.get_by_label("Descuento").press("Enter")
    expect(page.locator(".totals")).to_contain_text("14,10")
    assert not Sale.objects.exists()
    page.get_by_role("button", name="Registrar venta").dblclick()
    expect(page.get_by_text("registrada.")).to_be_visible()
    assert Sale.objects.count() == 1
    assert Stock.objects.get(product=product).quantity == 7
    assert page.get_by_role("button", name="Anular").count() == 0

    path = re.sub(r"^https?://[^/]+", "", page.url)
    supervisor = enter(make_user("supervisor"))
    supervisor.goto(path)
    supervisor.get_by_label("Motivo").fill("Cobro equivocado")
    supervisor.get_by_role("button", name="Anular venta").click()
    expect(supervisor.get_by_text("Venta anulada.")).to_be_visible()
    assert Stock.objects.get(product=product).quantity == 10


def test_adjustment_needs_a_second_person(enter, make_user, make_product):
    product = make_product(name="Arroz", quantity=10)
    keeper = enter(make_user("inventario"))
    keeper.get_by_role("link", name="Existencias").click()
    keeper.get_by_role("row", name="Arroz").get_by_role("link", name="Ajuste").click()
    keeper.get_by_label("Unidades contadas").fill("8")
    keeper.get_by_label("Explicación").fill("Faltan dos")
    keeper.get_by_role("button", name="Guardar").click()
    expect(keeper.get_by_text("Debe resolverlo otra persona")).to_be_visible()
    assert keeper.get_by_role("button", name="Aprobar").count() == 0

    supervisor = enter(make_user("supervisor"))
    supervisor.get_by_role("link", name="1 ajuste por resolver").click()
    supervisor.get_by_role("cell").get_by_role("link").first.click()
    supervisor.get_by_role("button", name="Aprobar ajuste").click()
    expect(supervisor.get_by_text("Ajuste aplicado.")).to_be_visible()
    assert Stock.objects.get(product=product).quantity == 8


def test_admin_creates_a_user_who_is_later_expelled(enter, open_page, admin):
    page = enter(admin)
    page.get_by_role("link", name="Usuarios").click()
    page.get_by_role("link", name="Crear usuario").click()
    page.get_by_label("Usuario", exact=False).first.fill("ana.lopez")
    page.get_by_label("Nombre", exact=False).last.fill("Ana López")
    page.get_by_label("Rol").select_option("cajero")
    page.get_by_role("button").last.click()
    code = page.locator(".secret").inner_text()

    password = "Una-Clave-Nueva-88"
    person = open_page()
    person.goto("/restablecer/")
    person.get_by_label("Código de un solo uso").fill(code)
    person.get_by_label("Contraseña nueva", exact=False).first.fill(password)
    person.get_by_label("Repite la contraseña nueva").fill(password)
    person.get_by_role("button").last.click()
    ana = User.objects.get(username="ana.lopez")
    cashier = enter(ana, password)
    # Un cajero no ve la administración.
    assert cashier.get_by_role("link", name="Usuarios").count() == 0

    services.set_active(admin, ana, False)
    cashier.reload()
    expect(cashier).to_have_url(re.compile(r"/entrar/"))


def test_report_download(enter, make_user, make_product, make_sale):
    make_sale(make_product(quantity=5))
    page = enter(make_user("supervisor"))
    page.get_by_role("link", name="Reportes").click()
    with page.expect_download() as download:
        page.get_by_role("button", name="Exportar CSV").click()
    assert re.fullmatch(r"ventas-[\d-]+\.csv", download.value.suggested_filename)
    assert "Periodo;Ventas" in download.value.path().read_text("utf-8")
