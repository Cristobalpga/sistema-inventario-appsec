import uuid

from django.conf import settings
from django.db import models
from django.db.models import F, Q

from apps.core.encryption import EncryptedTextField


def _amount(label):
    return models.DecimalField(label, max_digits=20, decimal_places=2)


def _rate(label):
    return models.DecimalField(label, max_digits=5, decimal_places=2)


class Sale(models.Model):
    """Venta confirmada. Solo inserción: anularla añade un SaleVoid, no la modifica."""

    class Payment(models.TextChoices):
        CASH = "cash", "Efectivo"
        TRANSFER = "transfer", "Transferencia"

    # La clave es el número visible de la venta; en las URL se usa el identificador público.
    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    cashier = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="sales"
    )
    # NULL en las ventas sin cliente identificado.
    customer = models.ForeignKey(
        "customers.Customer", null=True, on_delete=models.PROTECT, related_name="purchases"
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    discount_rate = _rate("descuento (%)")
    subtotal = _amount("subtotal")
    discount = _amount("descuento")
    tax = _amount("impuesto")
    total = _amount("total")
    payment_method = models.CharField(
        "medio de pago", max_length=10, choices=Payment, default=Payment.CASH
    )
    # Lo genera el servidor al registrar la venta; nadie lo escribe. NULL si se pagó en efectivo.
    transfer_number = EncryptedTextField("número de transferencia", null=True)
    # NULL en los números anteriores, que se escribían a mano y podían repetirse.
    transfer_index = models.CharField(max_length=64, null=True, unique=True)  # noqa: DJ001
    # Identifica el formulario: repetir el envío no repite la venta.
    request_key = models.UUIDField()

    class Meta:
        ordering = ["-id"]
        constraints = [
            models.UniqueConstraint(fields=["cashier", "request_key"], name="sale_request_once"),
            models.CheckConstraint(
                condition=Q(discount_rate__gte=0, discount_rate__lte=100)
                & Q(discount__gte=0, discount__lte=F("subtotal"), tax__gte=0),
                name="sale_amounts_valid",
            ),
            models.CheckConstraint(
                condition=Q(total=F("subtotal") - F("discount") + F("tax")),
                name="sale_total_consistent",
            ),
            models.CheckConstraint(
                condition=Q(payment_method="cash", transfer_number__isnull=True)
                | Q(payment_method="transfer", transfer_number__isnull=False),
                name="sale_payment_consistent",
            ),
        ]

    def __str__(self):
        return f"Venta {self.pk}"


class SaleLine(models.Model):
    """Copia los datos del producto: un cambio posterior no altera la venta."""

    sale = models.ForeignKey(Sale, on_delete=models.PROTECT, related_name="lines")
    product = models.ForeignKey(
        "catalog.Product", on_delete=models.PROTECT, related_name="sale_lines"
    )
    sku = models.CharField(max_length=40)
    name = models.CharField(max_length=150)
    unit_price = _amount("precio")
    tax_rate = _rate("impuesto (%)")
    quantity = models.PositiveIntegerField("cantidad")
    discount = _amount("descuento")
    tax = _amount("impuesto")

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(fields=["sale", "product"], name="sale_line_product_once"),
            models.CheckConstraint(
                condition=Q(quantity__gt=0, unit_price__gte=0, tax__gte=0, discount__gte=0)
                & Q(discount__lte=F("unit_price") * F("quantity")),
                name="sale_line_valid",
            ),
        ]

    def __str__(self):
        return f"{self.quantity} × {self.sku}"

    @property
    def total(self):
        return self.unit_price * self.quantity - self.discount + self.tax


class SaleVoid(models.Model):
    """Anulación de una venta completa. Solo inserción."""

    sale = models.OneToOneField(Sale, on_delete=models.PROTECT, related_name="void")
    voided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    reason = models.CharField("motivo", max_length=500)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=~Q(reason=""), name="sale_void_has_reason"),
        ]

    def __str__(self):
        return f"Anulación de {self.sale_id}"
