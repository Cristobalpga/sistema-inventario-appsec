"""SEC-05, SEC-10 y SEC-12: inyección en filtros, exportación por rol y consultas costosas."""

import pytest
from django.db import connection
from django.test import Client

from apps.accounts.models import RolePermission
from apps.audit.models import AuditEvent
from apps.reports import engine, views
from apps.reports.engine import Report
from conftest import ROLES

pytestmark = pytest.mark.django_db

SALES = {"/reportes/ventas/", "/reportes/productos/"}
INVENTORY = {"/reportes/inventario/", "/reportes/movimientos/"}
AUDIT = {"/auditoria/"}
ALLOWED = {
    "admin": SALES | INVENTORY | AUDIT,
    "supervisor": SALES | INVENTORY,
    "inventario": INVENTORY,
    "cajero": set(),
}
PAYLOADS = [
    "' OR '1'='1",
    "'; DROP TABLE sales_sale; --",
    "1) UNION SELECT password FROM accounts_user --",
    "quantity; SELECT pg_sleep(5)",
    "%' ESCAPE '",
    "\\",
    "\x00",
    "-password",
    "actor__password",
]
# Cada pantalla con filtros y todos sus parámetros.
FILTERS = {
    "/productos/": ["q", "category", "active", "order", "page"],
    "/existencias/": ["q", "category", "low", "page"],
    "/movimientos/": ["q", "kind", "since", "until", "page"],
    "/ajustes/": ["status", "page"],
    "/ventas/": ["number", "since", "until", "status", "cashier", "page"],
    "/usuarios/": ["q", "role", "active", "page"],
    "/reportes/ventas/": ["since", "until", "group", "cashier", "page"],
    "/reportes/productos/": ["since", "until", "category", "order", "page"],
    "/reportes/inventario/": ["since", "until", "category", "low", "page"],
    "/reportes/movimientos/": ["since", "until", "q", "kind", "page"],
    "/auditoria/": ["since", "until", "actor", "action", "outcome", "reference", "page"],
}


@pytest.mark.parametrize("url", FILTERS)
def test_sec_05_filters_do_not_inject(admin_client, make_product, make_sale, url):
    make_sale(make_product(quantity=5))
    context = admin_client.get(url).context
    form = context["filters"] if "filters" in context else context["form"]
    # Si se añade un filtro, esta prueba obliga a incluirlo.
    assert set(form.fields) <= set(FILTERS[url])
    for name in FILTERS[url]:
        for payload in PAYLOADS:
            response = admin_client.get(url, {name: payload})
            assert response.status_code in {200, 400}, (name, payload)
            assert "password" not in str(response.context.get("cells"))
    unknown = {"password": "x", "role__code": "admin", "fields": "password", "order_by": "password"}
    assert admin_client.get(url, unknown).status_code == 200


@pytest.mark.parametrize("role", [None, *ROLES])
def test_sec_10_export_by_role(make_user, sign_in, role):
    user = make_user(role) if role else None
    client = sign_in(user) if user else Client()
    for url in SALES | INVENTORY | AUDIT:
        for target in (url, f"{url}exportar/"):
            expected = 302 if role is None else 200 if url in ALLOWED[role] else 403
            assert client.get(target).status_code == expected, target
    exports = AuditEvent.objects.filter(action="reports.exported").count()
    assert exports == (len(ALLOWED[role]) if role else 0)


def test_sec_10_viewing_does_not_allow_exporting(make_user, sign_in):
    RolePermission.objects.filter(role="supervisor", codename="reports_sales.export").delete()
    client = sign_in(make_user("supervisor"))
    assert "Exportar CSV" not in client.get("/reportes/ventas/").content.decode()
    assert client.get("/reportes/ventas/exportar/").status_code == 403
    assert "Exportar CSV" in client.get("/reportes/inventario/").content.decode()


def test_sec_10_formulas_are_neutralized(make_user, make_product, make_sale, sign_in):
    make_sale(make_product(name="=HYPERLINK(1)", quantity=5))
    client = sign_in(make_user("supervisor"))
    for name in ("productos", "inventario", "movimientos"):
        body = client.get(f"/reportes/{name}/exportar/").content.decode()
        assert ";'=HYPERLINK(1)" in body
        assert ";=HYPERLINK" not in body


def test_reports_keep_the_scope_of_each_person(make_user, make_product, make_sale, sign_in):
    """Un rol con el reporte, pero sin ver todas las ventas, solo suma las suyas."""
    RolePermission.objects.create(role_id="cajero", codename="reports_sales.view")
    cashier, product = make_user(), make_product(quantity=20)
    other = make_sale(product, 7).cashier
    make_sale(product, 2, cashier)
    client = sign_in(cashier)
    assert client.get("/reportes/productos/").context["cells"][0][3][0] == "2"
    assert client.get("/reportes/ventas/").context["cells"][0][1][0] == "1"
    response = client.get("/reportes/ventas/", {"cashier": other.pk})
    assert response.status_code == 400
    assert other.username not in response.content.decode()


def test_inactive_products_stay_hidden(make_user, make_product, sign_in):
    make_product(name="Retirado", is_active=False)
    for role, visible in (("supervisor", False), ("inventario", True)):
        client = sign_in(make_user(role))
        for url in ("/reportes/inventario/", "/reportes/inventario/exportar/"):
            assert ("Retirado" in client.get(url).content.decode()) is visible


@pytest.mark.parametrize(
    "period",
    [
        {"since": "2025-01-01", "until": "2026-01-02"},
        {"since": "0001-01-01", "until": "9999-12-31"},
        {"since": "0001-01-01", "until": "0001-01-02"},
        {"since": "9999-12-30", "until": "9999-12-31"},
        {"since": "2026-02-01", "until": "2026-01-01"},
        {"since": "", "until": ""},
        {"since": "ayer"},
    ],
)
def test_sec_12_period_is_bounded(admin_client, period):
    for url in SALES | INVENTORY | AUDIT:
        for target in (url, f"{url}exportar/"):
            response = admin_client.get(target, period)
            assert response.status_code == 400, target
            assert response.context["report"] is None
    assert not AuditEvent.objects.filter(action="reports.exported").exists()


def test_sec_12_longest_period_is_accepted(admin_client):
    period = {"since": "2025-01-01", "until": "2026-01-01"}
    assert admin_client.get("/reportes/ventas/", period).status_code == 200


def test_sec_12_large_exports_are_rejected(admin_client, monkeypatch):
    monkeypatch.setattr(engine, "MAX_EXPORT_ROWS", 1)
    response = admin_client.get("/auditoria/exportar/", {"action": "auth.login"})
    assert response.status_code == 200
    admin_client.post("/usuarios/nuevo/", {})
    admin_client.get("/auditoria/exportar/")
    assert admin_client.get("/auditoria/exportar/").status_code == 400


def test_sec_12_slow_reports_are_cancelled(admin, rf, monkeypatch):
    def slow(form):
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_sleep(5)")
        return Report([], [])

    monkeypatch.setattr(views, "TIMEOUT", "50ms")
    spec = views.Spec("lento", "Lento", "audit", views.AUDIT.form, slow)
    request = rf.get("/auditoria/")
    request.user = admin
    response = views._view(spec, export=False)(request)
    assert response.status_code == 503
    assert "tardó demasiado" in response.content.decode()


def test_texts_are_escaped(admin_client, make_product, make_sale):
    script = "<script>alert(1)</script>"
    make_sale(make_product(name=script, quantity=5))
    for name in ("productos", "inventario", "movimientos"):
        body = admin_client.get(f"/reportes/{name}/").content.decode()
        assert "&lt;script&gt;" in body
        assert "<script" not in body
