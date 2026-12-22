"""SEC-01, 02, 03, 11 y 13: autenticación, sesiones y CSRF."""

import time
from datetime import timedelta

import pytest
from axes.models import AccessAttempt
from django.conf import settings
from django.core.exceptions import ValidationError
from django.test import Client
from django.utils import timezone

from apps.accounts import services
from apps.accounts.models import OneTimeCode, Role, User, UserSession
from apps.audit.models import AuditEvent
from conftest import PASSWORD

pytestmark = pytest.mark.django_db


def attempt(identifier, password="incorrecta", ip="192.0.2.1", **headers):
    data = {"identifier": identifier, "password": password}
    return Client(REMOTE_ADDR=ip).post("/entrar/", data, headers=headers)


def test_password_is_stored_with_argon2id(make_user):
    user = make_user()
    assert user.password.startswith("argon2$argon2id$")
    assert PASSWORD not in user.password


def test_sec_01_lockout_after_five_failures(make_user):
    user = make_user()
    assert [attempt(user.username).status_code for _ in range(5)] == [400, 400, 400, 400, 429]
    # Bloqueada, ni siquiera la contraseña correcta permite entrar.
    assert attempt(user.username, PASSWORD).status_code == 429


def test_sec_01_lockout_cannot_be_evaded(make_user):
    user = make_user(email="ana@example.com")
    names = [user.username, user.username.upper(), "ana@example.com", "ANA@example.com"]
    for number, name in enumerate([*names, user.username]):
        attempt(name, **{"User-Agent": f"agente-{number}", "X-Forwarded-For": f"10.0.0.{number}"})
    assert attempt(user.username, PASSWORD).status_code == 429


def test_lockout_expires(make_user):
    user = make_user()
    for _ in range(5):
        attempt(user.username)
    assert attempt(user.username, PASSWORD).status_code == 429
    AccessAttempt.objects.update(attempt_time=timezone.now() - timedelta(minutes=16))
    assert attempt(user.username, PASSWORD).status_code == 302


def test_sec_13_lockout_does_not_reach_other_addresses(make_user):
    user = make_user()
    for _ in range(6):
        attempt(user.username, ip="192.0.2.1")
    assert attempt(user.username, PASSWORD, ip="192.0.2.2").status_code == 302


def test_sec_11_login_does_not_reveal_accounts(make_user):
    active, inactive = make_user(), make_user(is_active=False)

    def shown(response, name):
        body = response.content.decode().replace(name, "")
        token = response.context["csrf_token"]
        return response.status_code, body.replace(str(token), "")

    for _ in range(5):
        results = {
            shown(attempt(active.username), active.username),
            shown(attempt(inactive.username, PASSWORD), inactive.username),
            shown(attempt("no.existe"), "no.existe"),
        }
        assert len(results) == 1


def test_unknown_account_costs_the_same_hash(make_user, monkeypatch):
    calls = []
    original = User.set_password
    monkeypatch.setattr(User, "set_password", lambda *a: calls.append(1) or original(*a))
    attempt("no.existe")
    assert calls == [1]


def test_session_id_changes_on_login(make_user):
    user = make_user()
    client = Client()
    session = client.session
    session["previo"] = 1
    session.save()
    client.cookies[settings.SESSION_COOKIE_NAME] = fixed = session.session_key
    client.post("/entrar/", {"identifier": user.username, "password": PASSWORD})
    assert client.cookies[settings.SESSION_COOKIE_NAME].value != fixed
    assert not UserSession.objects.filter(session_key=fixed).exists()


def test_session_cookie_attributes(make_user):
    cookie = attempt(make_user().username, PASSWORD).cookies[settings.SESSION_COOKIE_NAME]
    assert cookie["httponly"]
    assert cookie["samesite"] == "Strict"
    assert cookie["max-age"] == ""


def test_sec_02_stolen_cookie_is_useless_after_logout(make_user, sign_in):
    client = sign_in(make_user())
    thief = Client()
    thief.cookies[settings.SESSION_COOKIE_NAME] = client.session.session_key
    assert thief.get("/").status_code == 200
    client.post("/salir/")
    assert thief.get("/").status_code == 302


def test_sec_02_idle_expiry(make_user, sign_in):
    client = sign_in(make_user())
    stored = UserSession.objects.get()
    assert stored.expire_date <= timezone.now() + timedelta(minutes=15)
    UserSession.objects.update(expire_date=timezone.now() - timedelta(seconds=1))
    assert client.get("/").status_code == 302


def test_sec_02_absolute_expiry_despite_activity(make_user, sign_in, monkeypatch):
    client = sign_in(make_user())
    start = time.time()
    monkeypatch.setattr("apps.accounts.middleware.time.time", lambda: start + 9.9 * 3600)
    assert client.get("/").status_code == 200
    monkeypatch.setattr("apps.accounts.middleware.time.time", lambda: start + 10.1 * 3600)
    assert client.get("/").status_code == 302
    assert not UserSession.objects.exists()
    assert AuditEvent.objects.filter(action="auth.session_expired").count() == 1


@pytest.mark.parametrize("change", ["deactivate", "role", "code"])
def test_sec_02_account_changes_revoke_sessions(admin, make_user, sign_in, change):
    user = make_user()
    client = sign_in(user)
    if change == "deactivate":
        services.set_active(admin, user, False)
    elif change == "role":
        services.change_role(admin, user, Role.objects.get(pk="supervisor"))
    else:
        services.redeem_code(services.issue_code(admin, user), "Otra-Clave-Larga-77")
    assert not UserSession.objects.filter(user=user).exists()
    assert client.get("/").status_code == 302


@pytest.mark.parametrize("url", ["/entrar/", "/salir/", "/restablecer/", "/usuarios/nuevo/"])
def test_sec_03_post_without_token(admin, sign_in, url):
    client = sign_in(admin)
    client.handler.enforce_csrf_checks = True
    assert client.post(url).status_code == 403


def test_sec_03_state_changes_reject_get(admin_client, make_user):
    user = make_user()
    for url in ("/salir/", *(f"/usuarios/{user.pk}/{a}/" for a in ("rol", "estado", "codigo"))):
        assert admin_client.get(url).status_code == 405


@pytest.mark.parametrize(
    "target", ["https://malicioso.example/", "//malicioso.example", "javascript:alert(1)", "\\\\x"]
)
def test_login_does_not_redirect_outside(make_user, target):
    data = {"identifier": make_user().username, "password": PASSWORD, "next": target}
    assert Client().post("/entrar/", data).url == "/"


def test_login_returns_to_requested_page(admin):
    asked = Client().get("/usuarios/?q=a")
    data = {"identifier": admin.username, "password": PASSWORD}
    assert Client().post(asked.url, data).url == "/usuarios/?q=a"


@pytest.mark.parametrize("case", ["used", "expired", "replaced", "inactive"])
def test_code_stops_working(admin, make_user, case):
    user = make_user()
    code = services.issue_code(admin, user)
    if case == "used":
        services.redeem_code(code, "Otra-Clave-Larga-77")
    elif case == "expired":
        OneTimeCode.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    elif case == "replaced":
        services.issue_code(admin, user)
    else:
        services.set_active(admin, user, False)
        services.set_active(admin, user, True)
    with pytest.raises(ValidationError):
        services.redeem_code(code, "Clave-Del-Intruso-88")
    user.refresh_from_db()
    assert not user.check_password("Clave-Del-Intruso-88")


def test_proxy_address_is_used_only_when_trusted(make_user, settings):
    user = make_user()
    attempt(user.username, **{"X-Forwarded-For": "203.0.113.9"})
    settings.TRUST_PROXY_HEADERS = True
    attempt(user.username, **{"X-Forwarded-For": "203.0.113.9"})
    addresses = AuditEvent.objects.filter(action="auth.login_failed").order_by("id")
    assert [e.ip_address for e in addresses] == ["192.0.2.1", "203.0.113.9"]


def test_changing_the_password_expires_pending_codes(admin, make_user, sign_in):
    """Regresión: un código emitido antes permitía deshacer el cambio y tomar la cuenta."""
    user = make_user()
    code = services.issue_code(admin, user)
    new = "Otra-Clave-Larga-77"
    data = {"current_password": PASSWORD, "new_password": new, "confirmation": new}
    assert sign_in(user).post("/mi-cuenta/contrasena/", data).status_code == 302
    stolen = "Clave-Del-Intruso-99"
    data = {"code": code, "new_password": stolen, "confirmation": stolen}
    assert Client().post("/restablecer/", data).status_code == 400
    user.refresh_from_db()
    assert user.check_password(new)


def test_guessing_the_current_password_closes_the_session(make_user, sign_in):
    """Regresión: desde una sesión abierta se podían probar contraseñas sin límite."""
    user = make_user()
    client = sign_in(user)
    new = "Otra-Clave-Larga-77"
    data = {"current_password": "incorrecta", "new_password": new, "confirmation": new}
    statuses = [client.post("/mi-cuenta/contrasena/", data).status_code for _ in range(5)]
    assert statuses == [400] * 4 + [302]
    assert client.get("/").url.startswith("/entrar/")
    assert AuditEvent.objects.filter(action="auth.session_revoked", actor=user).count() == 1


def test_sec_19_a_new_login_closes_the_previous_session(make_user, sign_in):
    user, other = make_user(), make_user()
    first, unrelated = sign_in(user), sign_in(other)
    second = sign_in(user)
    assert UserSession.objects.filter(user=user).count() == 1
    assert second.get("/").status_code == 200
    assert unrelated.get("/").status_code == 200
    # La anterior deja de servir, y se explica por qué.
    response = first.get("/ventas/")
    assert response.status_code == 302
    assert "se abrió en otro equipo" in first.get(response.url).content.decode()
    assert AuditEvent.objects.filter(action="auth.session_replaced", actor=user).count() == 1


def test_sec_19_a_replaced_session_cannot_write(make_user, make_product, sign_in):
    user, product = make_user("inventario"), make_product()
    first = sign_in(user)
    sign_in(user)
    response = first.post(f"/productos/{product.pk}/", {"name": "Cambiado"})
    assert response.url.startswith("/entrar/")
    name = product.name
    product.refresh_from_db()
    assert product.name == name


def test_failed_login_does_not_close_the_open_session(make_user, sign_in):
    user = make_user()
    client = sign_in(user)
    attempt(user.username)
    assert client.get("/").status_code == 200


def test_idle_screen_is_hidden_without_extending_the_session(make_user, sign_in):
    response = sign_in(make_user()).get("/")
    assert response["Refresh"] == "900; url=/static/sesion-inactiva.html"
    assert "Refresh" not in Client().get("/entrar/")
