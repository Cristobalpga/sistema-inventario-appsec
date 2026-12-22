from django.core.exceptions import ValidationError
from django.db import transaction

from apps.accounts.access import authorize
from apps.accounts.models import User
from apps.accounts.services import create_customer_account
from apps.audit.services import record

from .models import Customer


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
