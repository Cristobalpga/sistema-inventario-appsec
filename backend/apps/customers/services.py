from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.accounts.access import authorize
from apps.accounts.models import User
from apps.accounts.services import create_customer_account, register_customer_account
from apps.audit.services import record
from apps.core.db import save_unique

from .models import Customer
from .national_id import national_id_index

USERNAME_TAKEN = "Ese usuario no está disponible. Prueba con otro."
ALREADY_VERIFIED = "Ya hay un cliente verificado con esa cédula. Revisa cuál es el correcto."


def find_verified(national_id: str) -> Customer | None:
    """Busca por cédula sin descifrar ni devolver los demás datos."""
    return (
        Customer.objects.only("name", "username")
        .filter(national_id_index=national_id_index(national_id), verified_at__isnull=False)
        .first()
    )


@transaction.atomic
def grant_access(actor, customer: Customer) -> tuple[User, str]:
    """Crea la cuenta del cliente. El código devuelto le permite fijar su contraseña."""
    authorize(actor, "customers.grant_access")
    customer = Customer.objects.select_for_update().get(pk=customer.pk)
    if customer.user_id:
        raise ValidationError("Este cliente ya tiene acceso.")
    user, code = create_customer_account(actor, customer.username, customer.name)
    customer.user = user
    customer.save(update_fields=["user"])
    record("customers.access_granted", actor=actor, resource=customer)
    return user, code


@transaction.atomic
def register(*, name, username, national_id, phone, address, password) -> Customer:
    """Alta pública. La cuenta queda sin verificar: todavía no se le pueden asignar compras.

    No comprueba si la cédula ya existe. Decirlo permitiría averiguar quién es cliente, y
    rechazarla dejaría a alguien reservar la cédula de otra persona.
    """
    user = register_customer_account(username, name, password, taken=USERNAME_TAKEN)
    customer = Customer(
        name=name,
        username=username,
        user=user,
        national_id=national_id,
        phone=phone,
        address=address,
    )
    save_unique(customer, USERNAME_TAKEN, force_insert=True)
    record("customers.registered", actor=user, resource=customer)
    return customer


@transaction.atomic
def verify_identity(actor, customer: Customer) -> None:
    """La tienda confirma, con la cédula delante, que la cuenta es de esa persona."""
    authorize(actor, "customers.verify")
    customer = Customer.objects.select_for_update().get(pk=customer.pk)
    if customer.verified_at:
        return
    customer.verified_at = timezone.now()
    save_unique(customer, ALREADY_VERIFIED, update_fields=["verified_at"])
    record("customers.verified", actor=actor, resource=customer)


@transaction.atomic
def update_contact(actor, *, phone, address) -> None:
    """Cada cliente cambia solo lo suyo: la ficha sale de su cuenta, no de la solicitud."""
    authorize(actor, "portal.update")
    customer = Customer.objects.select_for_update().get(user=actor)
    values = {"phone": phone, "address": address}
    changed = [name for name, value in values.items() if getattr(customer, name) != value]
    if not changed:
        return
    for name in changed:
        setattr(customer, name, values[name])
    customer.save(update_fields=changed)
    # Se registra qué cambió, no los valores: son datos personales.
    record("customers.contact_changed", actor=actor, resource=customer, fields=changed)
