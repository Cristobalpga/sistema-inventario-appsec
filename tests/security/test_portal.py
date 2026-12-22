"""SEC-16: cada cliente ve solo lo suyo y su cuenta nunca llega a ser del personal."""

import uuid

import pytest
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection, transaction
from django.db.utils import ProgrammingError
from django.test import Client

from apps.accounts import services as accounts
from apps.accounts.models import Role, RolePermission, User
from apps.audit.models import AuditEvent
from apps.customers import services
from apps.customers.models import Card, Customer
from apps.sales.models import Sale
from conftest import PASSWORD, expected_total, shown_code

pytestmark = pytest.mark.django_db
NEW_PASSWORD = "Nube-Verde-Rapida-58"  # gitleaks:allow


def test_sec_16_customer_only_sees_own_purchases_and_data(
    make_user, make_customer, make_product, make_sale, sign_in
):
    product = make_product(quantity=9)
    mine, other = make_customer(make_user("cliente")), make_customer(make_user("cliente"))
    own = make_sale(product, customer=mine, payment_method="transfer")
    foreign = make_sale(product, customer=other, payment_method="transfer")
    anonymous = make_sale(product)
    client = sign_in(mine.user)

    assert client.get("/").url == "/mis-compras/"
    # Los parámetros no cambian de quién son los datos.
    listing = client.get("/mis-compras/", {"customer": other.pk, "user": other.user_id})
    body = listing.content.decode()
    assert own.transfer_number in body
    assert foreign.transfer_number not in body
    assert f"Compra {anonymous.pk}<" not in body
    assert client.get(f"/mis-compras/{own.public_id}/").status_code == 200
    for hidden in (foreign.public_id, anonymous.public_id, uuid.uuid4()):
        assert client.get(f"/mis-compras/{hidden}/").status_code == 404
    # Tampoco por las rutas del personal.
    assert client.get(f"/ventas/{own.public_id}/").status_code == 403

    response = client.get("/mis-datos/", {"customer": other.pk})
    body = response.content.decode()
    assert mine.address in body
    assert other.address not in body
    assert "4111111111111111" not in body
    assert mine.national_id not in body
    assert response.headers["Cache-Control"] == "no-store"
    assert AuditEvent.objects.filter(action="customers.own_data_viewed", actor=mine.user).exists()


def test_purchase_does_not_reveal_staff_data(
    make_user, make_customer, make_product, make_sale, sign_in
):
    customer, cashier = make_customer(make_user("cliente")), make_user("cajero")
    sale = make_sale(make_product(quantity=3), cashier=cashier, customer=customer)
    supervisor = make_user("supervisor")
    sign_in(supervisor).post(f"/ventas/{sale.public_id}/anular/", {"reason": "Motivo interno"})
    body = sign_in(customer.user).get(f"/mis-compras/{sale.public_id}/").content.decode()
    assert "Anulada" in body
    for internal in (cashier.username, supervisor.username, "Motivo interno"):
        assert internal not in body


def test_admin_grants_access_with_a_one_time_code(admin_client, make_customer):
    customer = make_customer()
    url = f"/clientes/{customer.pk}/acceso/"
    code = shown_code(admin_client.post(url))
    data = {"code": code, "new_password": NEW_PASSWORD, "confirmation": NEW_PASSWORD}
    assert Client().post("/restablecer/", data).status_code == 200
    client = Client()
    credentials = {"identifier": customer.username, "password": NEW_PASSWORD}
    assert client.post("/entrar/", credentials).status_code == 302
    assert customer.name in client.get("/mis-datos/").content.decode()
    # Repetirlo no crea otra cuenta.
    assert admin_client.post(url).status_code == 302
    assert User.objects.filter(role="cliente").count() == 1


def test_access_never_reuses_an_existing_account(admin, make_user, make_customer):
    customer = make_customer()
    make_user("cajero", username=customer.username)
    with pytest.raises(ValidationError):
        services.grant_access(admin, customer)
    customer.refresh_from_db()
    assert customer.user_id is None
    with pytest.raises(PermissionDenied):
        services.grant_access(make_user("supervisor"), customer)


def test_customer_role_is_fixed_and_isolated(admin, admin_client, make_user):
    account, cashier = make_user("cliente"), make_user("cajero")
    role, staff = Role.objects.get(pk="cliente"), Role.objects.get(pk="cajero")
    with pytest.raises(ValidationError):
        accounts.change_role(admin, account, staff)
    with pytest.raises(ValidationError):
        accounts.change_role(admin, cashier, role)
    with pytest.raises(ValidationError):
        accounts.create_user(admin, username="otro", display_name="Otro", email="", role=role)
    data = {"username": "otro", "display_name": "Otro", "role": "cliente"}
    assert admin_client.post("/usuarios/nuevo/", data).status_code == 400
    assert admin_client.post("/roles/cliente/", {"codenames": ["sales.void"]}).status_code == 403
    # Tampoco surte efecto una fila insertada directamente en la base.
    RolePermission.objects.create(role=role, codename="sales.view_all")
    assert not User.objects.get(pk=account.pk).can("sales.view_all")


def test_application_cannot_change_customer_data(make_customer):
    customer = make_customer()
    with pytest.raises(ProgrammingError), transaction.atomic(), connection.cursor() as cursor:
        cursor.execute("UPDATE customers_customer SET name = 'x' WHERE id = %s", [customer.pk])


def test_cashier_links_a_sale_by_national_id(make_user, make_customer, make_product, sign_in):
    customer, product = make_customer(), make_product(quantity=5)
    pending = make_customer(verified=False)
    client = sign_in(make_user("cajero"))
    data = {
        f"quantity-{product.pk}": "1",
        "national_id": customer.national_id,
        "expected_total": expected_total({product.pk: 1}),
        "request_key": uuid.uuid4(),
    }
    # Antes de registrar se muestra lo justo para reconocer a la persona.
    body = client.post("/ventas/nueva/", data).content.decode()
    assert customer.short_name in body
    assert customer.address not in body
    data["register"] = "1"
    for wrong in ("8-888-8888", pending.national_id, "no es una cédula"):
        response = client.post("/ventas/nueva/", data | {"national_id": wrong})
        assert response.status_code == 400
    failures = AuditEvent.objects.filter(action="customers.lookup_failed")
    assert failures.count() == 2
    assert "8-888" not in str(failures.values_list("details", flat=True))
    response = client.post("/ventas/nueva/", data)
    assert response.status_code == 302
    assert Sale.objects.get().customer == customer
    body = client.get(response.url).content.decode()
    assert customer.username in body
    assert customer.national_id not in body
    # La misma solicitud con otro cliente no se confunde con un reintento.
    assert client.post("/ventas/nueva/", data | {"national_id": ""}).status_code == 400
    assert customer.purchases.count() == 1


REGISTRATION = {
    "name": "Rosa Prueba",
    "username": "rosa.prueba",
    "national_id": "0-901-0007",
    "phone": "+507 0000-0007",
    "address": "Calle Inventada 7",
    "new_password": NEW_PASSWORD,
    "confirmation": NEW_PASSWORD,
}


def test_sec_17_registration_only_creates_an_unverified_customer(admin_client, sign_in):
    injected = {"role": "admin", "is_active": "1", "verified_at": "2026-01-01", "user": "x"}
    assert Client().post("/registro/", REGISTRATION | injected).status_code == 200
    customer = Customer.objects.get()
    assert customer.user.role_id == "cliente"
    assert customer.verified_at is None
    assert customer.user.password.startswith("argon2")
    assert NEW_PASSWORD not in str(list(AuditEvent.objects.values()))

    client = Client()
    credentials = {"identifier": "rosa.prueba", "password": NEW_PASSWORD}
    assert client.post("/entrar/", credentials).status_code == 302
    assert "pendiente de verificación" in client.get("/mis-compras/").content.decode()
    # Un cliente no puede verificarse a sí mismo.
    url = f"/clientes/{customer.pk}/verificar/"
    assert client.post(url).status_code == 403
    assert "1 cliente por verificar" in admin_client.get("/").content.decode()
    assert admin_client.post(url).status_code == 302
    assert admin_client.post(url).status_code == 302
    assert "pendiente de verificación" not in client.get("/mis-compras/").content.decode()
    assert client.get("/registro/").url == "/"


def test_sec_17_nobody_can_claim_another_persons_id(admin, make_customer, make_product, make_sale):
    victim = make_customer()
    make_sale(make_product(quantity=2), customer=victim)
    data = REGISTRATION | {"national_id": victim.national_id}
    # La respuesta es la misma que con una cédula nueva: no revela quién es cliente.
    assert Client().post("/registro/", data).status_code == 200
    impostor = Customer.objects.get(username="rosa.prueba")
    assert not impostor.purchases.exists()
    assert services.find_verified(victim.national_id) == victim
    # Con otros ceros sigue siendo la misma cédula.
    assert services.find_verified(victim.national_id.replace("-000", "-")) == victim
    with pytest.raises(ValidationError):
        services.verify_identity(admin, impostor)


@pytest.mark.parametrize(
    "change",
    [
        {"username": "Rosa Prueba"},
        {"national_id": "123"},
        {"phone": "llámame"},
        {"address": ""},
        {"confirmation": "otra"},
        {"new_password": "rosa.prueba1", "confirmation": "rosa.prueba1"},
        {"new_password": "corta", "confirmation": "corta"},
    ],
)
def test_registration_rejects_invalid_data(change):
    assert Client().post("/registro/", REGISTRATION | change).status_code == 400
    assert not User.objects.exists()


def test_registration_is_limited_and_never_takes_an_account(make_user):
    staff = make_user("cajero", username="rosa.prueba")
    responses = [Client().post("/registro/", REGISTRATION).status_code for _ in range(11)]
    assert responses == [400] * 10 + [429]
    assert not Customer.objects.exists()
    staff.refresh_from_db()
    assert staff.role_id == "cajero"


def test_customer_edits_only_own_contact_data(make_user, make_customer, sign_in):
    mine, other = make_customer(make_user("cliente")), make_customer(make_user("cliente"))
    client = sign_in(mine.user)
    data = {
        "phone": "+507 1111-1111",
        "address": "Calle Nueva 9",
        "current_password": PASSWORD,
        # Campos que no se pueden cambiar.
        "name": "Otra Persona",
        "national_id": "9-999-9999",
        "user": other.user_id,
        "customer": other.pk,
    }
    url = "/mis-datos/editar/"
    assert client.post(url, data | {"phone": "<script>"}).status_code == 400
    assert client.post(url, data).status_code == 302
    assert client.post(url, data).status_code == 302  # Sin cambios, sin evento.
    saved = Customer.objects.get(pk=mine.pk)
    assert (saved.phone, saved.address) == ("+507 1111-1111", "Calle Nueva 9")
    assert (saved.name, saved.national_id) == (mine.name, mine.national_id)
    assert Customer.objects.get(pk=other.pk).address == other.address
    event = AuditEvent.objects.get(action="customers.contact_changed")
    assert event.details == {"fields": ["phone", "address"]}
    assert "Datos de contacto modificados" in client.get("/mi-actividad/").content.decode()


def test_editing_requires_the_password_and_ends_after_too_many_failures(
    make_user, make_customer, sign_in
):
    customer = make_customer(make_user("cliente"))
    client = sign_in(customer.user)
    data = {"phone": "+507 1111-1111", "address": "Calle Nueva 9", "current_password": "x"}
    responses = [client.post("/mis-datos/editar/", data).status_code for _ in range(5)]
    assert responses == [400] * 4 + [302]
    assert client.get("/mis-datos/").url.startswith("/entrar/")
    assert Customer.objects.get().phone == customer.phone


def test_activity_only_shows_own_events(make_user, make_customer, sign_in):
    mine, other = make_customer(make_user("cliente")), make_customer(make_user("cliente"))
    Client().post("/entrar/", {"identifier": mine.username, "password": "incorrecta"})
    sign_in(other.user)
    events = sign_in(mine.user).get("/mi-actividad/").context["events"]
    assert [event.action for event in events] == ["auth.login", "auth.login_failed"]


CARD = {"number": "5555 5555 5555 4444", "holder": "Rosa Prueba", "expiry": "12/90"}


@pytest.fixture
def card_owner(make_user, make_customer, sign_in):
    customer = make_customer(make_user("cliente"))
    return customer, sign_in(customer.user)


def test_sec_20_customer_manages_own_cards(card_owner):
    customer, client = card_owner
    data = CARD | {"current_password": PASSWORD, "brand": "Falsa", "last_four": "0000"}
    assert client.post("/mis-tarjetas/nueva/", data).status_code == 302
    card = next(c for c in customer.cards.all() if c.holder == "Rosa Prueba")
    assert (card.number, card.brand, card.last_four) == ("5555555555554444", "Mastercard", "4444")
    # La misma tarjeta no se guarda dos veces.
    assert client.post("/mis-tarjetas/nueva/", data).status_code == 400

    url = f"/mis-tarjetas/{card.pk}/editar/"
    assert "5555555555554444" not in client.get(url).content.decode()
    changes = {"number": "", "holder": "Rosa P.", "expiry": "01/91", "current_password": PASSWORD}
    assert client.post(url, changes).status_code == 302
    card.refresh_from_db()
    assert (card.number, card.holder, card.expiry) == ("5555555555554444", "Rosa P.", "01/91")
    assert client.post(url, changes | {"number": "4111111111111111"}).status_code == 400
    assert client.post(url, changes | {"number": "378282246310005"}).status_code == 302
    card.refresh_from_db()
    assert (card.brand, card.last_four) == ("American Express", "0005")

    url = f"/mis-tarjetas/{card.pk}/eliminar/"
    assert client.get(url).status_code == 200
    assert client.post(url, {"current_password": "x"}).status_code == 400
    assert customer.cards.count() == 2
    assert client.post(url, {"current_password": PASSWORD}).status_code == 302
    assert not Card.objects.filter(pk=card.pk).exists()

    events = AuditEvent.objects.filter(action__startswith="customers.card_")
    assert events.count() == 4
    details = str(list(events.values_list("details", flat=True)))
    for private in ("5555", "4444", "378282", "0005", "Rosa"):
        assert private not in details
    assert "Tarjeta eliminada" in client.get("/mi-actividad/").content.decode()


@pytest.mark.parametrize(
    "change",
    [
        {"number": "5555555555554445"},
        {"number": "1234567812345678"},
        {"number": "\u0664" + "\u0661" * 15},
        {"number": "<script>"},
        {"number": ""},
        {"expiry": "13/90"},
        {"expiry": "01/20"},
        {"expiry": "2090"},
        {"holder": ""},
        {"current_password": "incorrecta"},
    ],
)
def test_sec_20_invalid_card_is_rejected_and_never_echoed(card_owner, change):
    customer, client = card_owner
    data = CARD | {"current_password": PASSWORD} | change
    response = client.post("/mis-tarjetas/nueva/", data)
    assert response.status_code == 400
    if data["number"]:
        assert data["number"] not in response.content.decode()
    assert customer.cards.count() == 1


def test_sec_20_other_customers_cards_are_out_of_reach(card_owner, make_user, make_customer):
    customer, client = card_owner
    foreign = make_customer(make_user("cliente", username="otro.cliente")).cards.get()
    data = CARD | {"current_password": PASSWORD}
    for action in ("editar", "eliminar"):
        url = f"/mis-tarjetas/{foreign.pk}/{action}/"
        assert client.get(url).status_code == 404
        assert client.post(url, data).status_code == 404
    # El servicio lo comprueba otra vez, por si una vista lo olvidara.
    with pytest.raises(ValidationError):
        services.update_card(customer.user, foreign.pk, **CARD)
    with pytest.raises(ValidationError):
        services.delete_card(customer.user, foreign.pk)
    assert Card.objects.get(pk=foreign.pk).holder == foreign.holder


def test_cards_are_limited_and_cannot_move_to_another_customer(card_owner, make_customer):
    customer, client = card_owner
    for number in ("5555555555554444", "378282246310005", "6011111111111117", "4012888888881881"):
        services.add_card(customer.user, **CARD | {"number": number})
    data = CARD | {"number": "5105105105105100", "current_password": PASSWORD}
    assert client.post("/mis-tarjetas/nueva/", data).status_code == 400
    assert "Agregar tarjeta" not in client.get("/mis-datos/").content.decode()
    other = make_customer()
    with pytest.raises(ProgrammingError), transaction.atomic():
        customer.cards.update(customer=other)
