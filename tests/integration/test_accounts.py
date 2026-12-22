import re

import pytest
from django.core.exceptions import ValidationError
from django.core.management import CommandError, call_command
from django.test import Client

from apps.accounts import services
from apps.accounts.models import OneTimeCode, Role, User
from apps.audit.models import AuditEvent
from conftest import PASSWORD, shown_code

pytestmark = pytest.mark.django_db
NEW_PASSWORD = "Otra-Clave-Larga-77"


def events(action):
    return AuditEvent.objects.filter(action=action)


def redeem(code, password=NEW_PASSWORD):
    data = {"code": code, "new_password": password, "confirmation": password}
    return Client().post("/restablecer/", data)


def test_login_and_logout(make_user, sign_in):
    user = make_user()
    client = sign_in(user)
    assert user.display_name in client.get("/").content.decode()
    client.post("/salir/")
    assert client.get("/").status_code == 302
    assert [e.actor for e in (*events("auth.login"), *events("auth.logout"))] == [user, user]


def test_login_with_email_ignores_case(make_user):
    make_user(email="Ana@example.com")
    data = {"identifier": "ana@EXAMPLE.com", "password": PASSWORD}
    assert Client().post("/entrar/", data).status_code == 302


def test_new_user_sets_own_password_with_code(admin_client):
    data = {"username": "ana.lopez", "display_name": "Ana", "email": "", "role": "cajero"}
    code = shown_code(admin_client.post("/usuarios/nuevo/", data))
    user = User.objects.get(username="ana.lopez")
    assert not user.has_usable_password()
    assert code not in str(list(OneTimeCode.objects.values()))
    assert redeem(code).status_code == 200
    credentials = {"identifier": "ana.lopez", "password": NEW_PASSWORD}
    assert Client().post("/entrar/", credentials).status_code == 302
    assert events("users.created").get().details == {"role": "cajero"}


@pytest.mark.parametrize(
    "changes",
    [
        {"username": "Ana"},
        {"username": "ana@x"},
        {"username": "admin1"},
        {"display_name": ""},
        {"email": "no-es-correo"},
        {"email": "ADMIN@example.com"},
        {"role": "root"},
    ],
)
def test_invalid_user_is_rejected(make_user, sign_in, changes):
    client = sign_in(make_user("admin", email="admin@example.com"))
    data = {"username": "ana", "display_name": "Ana", "email": "", "role": "cajero"} | changes
    assert client.post("/usuarios/nuevo/", data).status_code == 400
    assert User.objects.count() == 1


def test_list_filters_and_pages(admin_client, make_user):
    for number in range(30):
        make_user("inventario", username=f"inv{number:02}")
    make_user("cajero", username="cajera", is_active=False)
    page = admin_client.get("/usuarios/", {"role": "inventario"}).context["page"]
    assert (page.paginator.count, page.paginator.num_pages) == (30, 2)
    page = admin_client.get("/usuarios/", {"active": "0", "q": "CAJ"}).context["page"]
    assert [u.username for u in page] == ["cajera"]
    assert not admin_client.get("/usuarios/", {"role": "root"}).context["page"].object_list


def test_profile_update_records_fields_without_values(admin_client, make_user):
    user = make_user()
    data = {"display_name": "Nombre nuevo", "email": "nuevo@example.com"}
    assert admin_client.post(f"/usuarios/{user.pk}/", data).status_code == 302
    user.refresh_from_db()
    assert (user.display_name, user.email) == ("Nombre nuevo", "nuevo@example.com")
    assert events("users.updated").get().details == {"fields": ["display_name", "email"]}


def test_role_permissions_apply_immediately(admin_client, make_user, sign_in):
    cashier = make_user()
    client = sign_in(cashier)
    assert not cashier.can("sales.void")
    form = {"codenames": ["catalog.view", "sales.void"]}
    assert admin_client.post("/roles/cajero/", form).status_code == 302
    client.get("/")
    assert User.objects.get(pk=cashier.pk).role.codenames == {"catalog.view", "sales.void"}
    details = events("roles.permissions_changed").get().details
    assert details["added"] == ["sales.void"]
    assert "sales.create" in details["removed"]


def test_role_can_lose_every_permission(admin_client):
    assert admin_client.post("/roles/cajero/", {}).status_code == 302
    assert Role.objects.get(pk="cajero").codenames == frozenset()


def test_change_own_password(make_user, sign_in):
    user = make_user()
    client, other = sign_in(user), sign_in(user)
    form = {"new_password": NEW_PASSWORD, "confirmation": NEW_PASSWORD}
    wrong = client.post("/mi-cuenta/contrasena/", form | {"current_password": "no"})
    assert wrong.status_code == 400
    old_key = client.session.session_key
    done = client.post("/mi-cuenta/contrasena/", form | {"current_password": PASSWORD})
    assert done.status_code == 302
    assert client.session.session_key != old_key
    assert client.get("/").status_code == 200
    assert other.get("/").status_code == 302


@pytest.mark.parametrize("password", ["corta", "123456789012345", "contraseña", "ana.lopez2026"])
def test_weak_password_is_rejected_without_spending_the_code(admin, make_user, password):
    user = make_user(username="ana.lopez")
    code = services.issue_code(admin, user)
    assert redeem(code, password).status_code == 400
    assert redeem(code).status_code == 200


def test_unlock_removes_lockout(admin_client, make_user, sign_in):
    user = make_user()
    for _ in range(5):
        Client().post("/entrar/", {"identifier": user.username, "password": "no"})
    good = {"identifier": user.username, "password": PASSWORD}
    assert Client().post("/entrar/", good).status_code == 429
    admin_client.post(f"/usuarios/{user.pk}/desbloqueo/")
    sign_in(user)


def test_console_admin_receives_a_code(capsys):
    call_command("create_admin", "jefa")
    code = capsys.readouterr().out.split("minutos): ")[1].split()[0]
    assert redeem(code).status_code == 200
    assert User.objects.get(username="jefa").role_id == "admin"
    with pytest.raises(CommandError):
        call_command("create_admin", "jefa")


def test_demo_data_needs_confirmation(monkeypatch):
    monkeypatch.delenv("ALLOW_DEMO_DATA", raising=False)
    with pytest.raises(CommandError):
        call_command("seed_demo")
    monkeypatch.setenv("ALLOW_DEMO_DATA", "1")
    call_command("seed_demo")
    call_command("seed_demo")
    assert User.objects.count() == 4


def test_the_last_admin_cannot_be_removed(admin, make_user):
    other = make_user("admin")
    services.set_active(admin, other, False)
    # `other` conserva en memoria su estado anterior, como una solicitud ya en curso.
    with pytest.raises(ValidationError):
        services.set_active(other, admin, False)
    with pytest.raises(ValidationError):
        services.change_role(other, admin, Role.objects.get(pk="cajero"))


def test_role_form_shows_current_permissions(admin_client):
    """Regresión: las casillas salían vacías y guardar habría borrado los permisos."""
    before = Role.objects.get(pk="cajero").codenames
    body = admin_client.get("/roles/cajero/").content.decode()
    checked = {
        re.search(r'value="([^"]+)"', tag)[1]
        for tag in re.findall(r"<input[^>]+>", body)
        if "checked" in tag
    }
    assert checked == before
    admin_client.post("/roles/cajero/", {"codenames": sorted(checked)})
    assert Role.objects.get(pk="cajero").codenames == before
