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
from apps.customers.models import Customer
from apps.sales.models import Sale
from conftest import expected_total, shown_code

pytestmark = pytest.mark.django_db
NEW_PASSWORD = "Nube-Verde-Rapida-58"  # gitleaks:allow


def test_sec_16_customer_only_sees_own_purchases_and_data(
    make_user, make_customer, make_product, make_sale, sign_in
):
    product = make_product(quantity=9)
    mine, other = make_customer(make_user("cliente")), make_customer(make_user("cliente"))
    own = make_sale(product, customer=mine, transfer_number="TRF-MIA")
    foreign = make_sale(product, customer=other, transfer_number="TRF-AJENA")
    anonymous = make_sale(product)
    client = sign_in(mine.user)

    assert client.get("/").url == "/mis-compras/"
    # Los parámetros no cambian de quién son los datos.
    listing = client.get("/mis-compras/", {"customer": other.pk, "user": other.user_id})
    body = listing.content.decode()
    assert "TRF-MIA" in body
    assert "TRF-AJENA" not in body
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


def test_cashier_links_a_sale_to_a_customer(make_user, make_customer, make_product, sign_in):
    customer, product = make_customer(), make_product(quantity=5)
    client = sign_in(make_user("cajero"))
    data = {
        f"quantity-{product.pk}": "1",
        "customer": customer.username.upper(),
        "expected_total": expected_total({product.pk: 1}),
        "request_key": uuid.uuid4(),
        "register": "1",
    }
    assert client.post("/ventas/nueva/", data | {"customer": "nadie"}).status_code == 400
    response = client.post("/ventas/nueva/", data)
    assert response.status_code == 302
    assert Sale.objects.get().customer == customer
    body = client.get(response.url).content.decode()
    assert customer.username in body
    assert customer.address not in body
    # La misma solicitud con otro cliente no se confunde con un reintento.
    assert client.post("/ventas/nueva/", data | {"customer": ""}).status_code == 400
    assert Customer.objects.get().purchases.count() == 1
