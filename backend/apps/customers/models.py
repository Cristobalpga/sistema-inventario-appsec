import uuid

from django.conf import settings
from django.db import models

from apps.core.encryption import EncryptedTextField

from .national_id import national_id_index


class Customer(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField("nombre", max_length=100)
    username = models.CharField("usuario", max_length=50, unique=True)
    # NULL mientras no se le dé acceso al portal.
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT, related_name="customer"
    )
    # NULL hasta que la tienda comprueba la cédula. Sin verificar no se le asignan compras.
    verified_at = models.DateTimeField(null=True)
    national_id_index = models.CharField(max_length=64, editable=False, db_index=True)
    national_id = EncryptedTextField("cédula")
    phone = EncryptedTextField("teléfono")
    address = EncryptedTextField("dirección")

    class Meta:
        ordering = ["name"]
        constraints = [
            # Solo entre verificados: así nadie puede reservar la cédula de otra persona.
            models.UniqueConstraint(
                fields=["national_id_index"],
                condition=models.Q(verified_at__isnull=False),
                name="customer_verified_id_unique",
            )
        ]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if self._state.adding:
            self.national_id_index = national_id_index(self.national_id)
        super().save(*args, **kwargs)

    @property
    def short_name(self) -> str:
        """Lo justo para que quien cobra confirme que es la persona correcta."""
        first, *rest = self.name.split()
        return f"{first} {rest[-1][0]}." if rest else first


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
