import uuid

from django.conf import settings
from django.db import models

from apps.core.encryption import EncryptedTextField


class Customer(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField("nombre", max_length=100)
    username = models.CharField("usuario", max_length=50, unique=True)
    # NULL mientras no se le dé acceso al portal.
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT, related_name="customer"
    )
    national_id = EncryptedTextField("cédula")
    phone = EncryptedTextField("teléfono")
    address = EncryptedTextField("dirección")

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Card(models.Model):
    """Todos los datos van cifrados. El código de seguridad (CVV) no se guarda nunca."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="cards")
    brand = EncryptedTextField("marca")
    holder = EncryptedTextField("titular")
    number = EncryptedTextField("número")
    # Aparte, para mostrar la tarjeta sin descifrar el número completo.
    last_four = EncryptedTextField("últimos cuatro dígitos")
    expiry = EncryptedTextField("vencimiento")

    def __str__(self):
        return f"Tarjeta {self.pk}"
