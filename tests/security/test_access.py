"""Autorización: matriz de rol por ruta, objetos ajenos y escalada de privilegios."""

import uuid

import pytest
from django.core.exceptions import PermissionDenied
from django.db import connection, transaction
from django.db.utils import ProgrammingError
from django.http import HttpResponse
from django.test import Client
from django.urls import URLPattern, get_resolver, path, reverse

from apps.accounts import access, permissions
from apps.accounts.models import OneTimeCode, Role, RolePermission, User
from apps.audit.models import AuditEvent
from conftest import PASSWORD, ROLES

pytestmark = pytest.mark.django_db

# Matriz aprobada, escrita aparte del código para detectar cualquier cambio no deseado.
EXPECTED = {
    "supervisor": {
        "catalog.view", "stock.view", "movements.view", "adjustments.view",
        "adjustments.approve", "sales.view_own", "sales.view_all", "sales.create", "sales.void",
        "reports_sales.view", "reports_sales.export", "reports_inventory.view",
        "reports_inventory.export",
    },
    "inventario": {
        "catalog.view", "catalog.view_inactive", "catalog.create", "catalog.update",
        "catalog.deactivate", "prices.update", "stock.view", "movements.view",
        "movements.create", "adjustments.view", "adjustments.create",
        "reports_inventory.view", "reports_inventory.export",
    },
    "cajero": {"catalog.view", "stock.view", "sales.view_own", "sales.create"},
}  # fmt: skip


def undeclared(request):
    return HttpResponse("no debería verse")


urlpatterns = [path("olvidada", undeclared, name="olvidada")]


def routes(patterns=None):
    for entry in patterns if patterns is not None else get_resolver().url_patterns:
        if isinstance(entry, URLPattern):
            yield entry
        else:
            yield from routes(entry.url_patterns)


def url_of(entry, account, product, adjustment, sale):
    values = {
        "user_id": account.pk,
        "code": "cajero",
        "product_id": product.pk,
        "category_id": product.category_id,
        "adjustment_id": adjustment.pk,
        "sale_id": sale.public_id,
        "customer_id": sale.customer_id,
        "card_id": sale.customer.cards.get().pk,
    }
    names = entry.pattern.converters
    return reverse(entry.name, kwargs={name: values[name] for name in names})


def test_approved_matrix():
    for role, expected in EXPECTED.items():
        assert Role.objects.get(pk=role).codenames == expected
    admin = Role.objects.get(pk="admin").codenames
    assert admin >= permissions.ADMIN_ONLY.keys()
    assert not admin & {"sales.create", "movements.create", "adjustments.create", "portal.view"}
    assert Role.objects.get(pk="cliente").codenames == {"portal.view", "portal.update"}


def test_every_route_declares_its_access():
    undeclared_routes = [e.name for e in routes() if not hasattr(e.callback, "access")]
    assert undeclared_routes == []
    public = {e.name for e in routes() if e.callback.access == access.PUBLIC}
    assert public == {
        "login",
        "redeem-code",
        "register",
        "health-live",
        "health-ready",
        "health-public",
    }


@pytest.mark.parametrize("role", [None, *ROLES, "cliente"])
@pytest.mark.parametrize("method", ["get", "post"])
def test_role_by_route(
    make_user, make_product, make_adjustment, make_sale, make_customer, sign_in, role, method
):
    product = make_product(quantity=5)
    adjustment = make_adjustment(product)
    target = make_user("cajero")
    user = make_user(role) if role else None
    customer = make_customer(user if role == "cliente" else None)
    # El cajero recorre una venta suya; las ajenas se prueban en SEC-09.
    sale = make_sale(product, cashier=user if role == "cajero" else target, customer=customer)
    client = sign_in(user) if user else Client()
    allowed = Role.objects.get(pk=role).codenames if role else frozenset()
    for entry in routes():
        required = entry.callback.access
        # La salida invalidaría la sesión con la que se recorren las demás rutas.
        if required == access.PUBLIC or entry.name == "logout":
            continue
        response = getattr(client, method)(url_of(entry, target, product, adjustment, sale))
        if user is None:
            assert response.status_code == 302, entry.name
            assert response.url.startswith("/entrar/"), entry.name
        elif required == access.AUTHENTICATED or required in allowed:
            assert response.status_code in {200, 302, 400, 405}, entry.name
        else:
            assert response.status_code == 403, entry.name
    target.refresh_from_db()
    assert target.role_id == "cajero"


@pytest.mark.urls(__name__)
def test_undeclared_view_is_closed_even_for_admin(admin, rf):
    from django.urls import resolve

    from apps.accounts.middleware import AccessMiddleware

    request = rf.get("/olvidada")
    request.user = admin
    request.resolver_match = resolve("/olvidada")
    with pytest.raises(PermissionDenied):
        AccessMiddleware(None).process_view(request, undeclared, (), {})


def test_denial_is_audited(make_user, sign_in):
    cashier, victim = make_user(), make_user("supervisor")
    sign_in(cashier).post(f"/usuarios/{victim.pk}/rol/", {"role": "admin"})
    event = AuditEvent.objects.get(action="access.denied")
    assert (event.actor, event.outcome) == (cashier, "denied")
    assert event.details["target"] == {"user_id": str(victim.pk)}


def test_unknown_object_is_not_found(admin_client):
    assert admin_client.get(f"/usuarios/{uuid.uuid4()}/").status_code == 404


@pytest.mark.parametrize(
    ("action", "data"), [("rol", {"role": "cajero"}), ("estado", {"active": "0"}), ("codigo", {})]
)
def test_admin_cannot_act_on_own_account(admin, admin_client, make_user, action, data):
    make_user("admin")
    assert admin_client.post(f"/usuarios/{admin.pk}/{action}/", data).status_code == 403
    admin.refresh_from_db()
    assert (admin.role_id, admin.is_active) == ("admin", True)
    # El rechazo revierte la operación, pero no su registro.
    assert AuditEvent.objects.filter(action="access.denied", actor=admin).count() == 1


PRIVILEGED = {
    "role": "admin",
    "role_id": "admin",
    "is_active": "0",
    "id": str(uuid.uuid4()),
    "username": "otro",
    "password": "x",
}


def test_sec_14_profile_ignores_privileged_fields(admin_client, make_user):
    user = make_user()
    data = PRIVILEGED | {"display_name": "Ana", "email": ""}
    assert admin_client.post(f"/usuarios/{user.pk}/", data).status_code == 302
    saved = User.objects.get(pk=user.pk)
    assert saved.display_name == "Ana"
    for field in ("role_id", "is_active", "username", "password"):
        assert getattr(saved, field) == getattr(user, field)


def test_sec_14_password_form_ignores_privileged_fields(make_user, sign_in):
    user = make_user()
    new = "Otra-Clave-Larga-77"
    data = {"current_password": PASSWORD, "new_password": new, "confirmation": new}
    assert sign_in(user).post("/mi-cuenta/contrasena/", PRIVILEGED | data).status_code == 302
    saved = User.objects.get(pk=user.pk)
    assert (saved.role_id, saved.username) == ("cajero", user.username)


def test_admin_only_permissions_cannot_be_delegated(admin_client, make_user):
    response = admin_client.post("/roles/cajero/", {"codenames": ["users.update"]})
    assert response.status_code == 400
    # Tampoco surte efecto una fila insertada directamente en la base.
    RolePermission.objects.create(role_id="cajero", codename="users.update")
    assert not make_user().can("users.update")


def test_admin_role_is_fixed(admin_client):
    assert admin_client.post("/roles/admin/", {"codenames": []}).status_code == 403


def test_sec_07_audit_cannot_be_altered(admin_client):
    assert AuditEvent.objects.exists()
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_user")
        assert cursor.fetchone() == ("inventario_app",)
    for attempt in (
        lambda: AuditEvent.objects.update(action="x"),
        lambda: AuditEvent.objects.all().delete(),
    ):
        with pytest.raises(ProgrammingError), transaction.atomic():
            attempt()


def test_audit_never_contains_secrets(admin_client, make_user):
    typed = "MiClaveSecreta-Escrita-Donde-No-Era"
    Client().post("/entrar/", {"identifier": typed, "password": typed})
    user = make_user()
    admin_client.post(f"/usuarios/{user.pk}/codigo/")
    Client().post("/restablecer/", {"code": typed, "new_password": typed, "confirmation": typed})
    content = str(list(AuditEvent.objects.values()))
    assert typed not in content
    assert PASSWORD not in content
    assert OneTimeCode.objects.get().digest not in content


def test_unknown_permissions_fail_loudly(make_user):
    """Una errata en un permiso no puede convertirse en un acceso ni pasar inadvertida."""
    with pytest.raises(ValueError, match="desconocido"):
        access.requires("sales.crear")
    with pytest.raises(ValueError, match="desconocido"):
        make_user("admin").can("sales.crear")


def test_admin_home_warns_about_recent_failures(make_user, sign_in, admin_client):
    assert "Últimas 24 horas" not in admin_client.get("/").content.decode()
    cashier = make_user()
    Client().post("/entrar/", {"identifier": cashier.username, "password": "incorrecta"})
    client = sign_in(cashier)
    client.get("/usuarios/")
    body = admin_client.get("/").content.decode()
    assert "1 intento fallido" in body
    assert "1 acceso denegado" in body
    assert "Últimas 24 horas" not in client.get("/").content.decode()
