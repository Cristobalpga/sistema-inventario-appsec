import uuid

from django.conf import settings
from django.core.validators import MaxValueValidator
from django.db import models
from django.db.models import F, Q

# Muy por debajo del máximo de una columna entera, para que nunca se desborde.
MAX_BALANCE = 1_000_000_000


class StockQuerySet(models.QuerySet):
    def low(self):
        """Con mínimo 0, avisa cuando el producto se agota."""
        return self.filter(product__is_active=True, quantity__lte=F("minimum"))


class Stock(models.Model):
    """Saldo actual. Solo cambia junto con un movimiento, en la misma transacción."""

    product = models.OneToOneField(
        "catalog.Product", primary_key=True, on_delete=models.PROTECT, related_name="stock"
    )
    quantity = models.PositiveIntegerField("existencias", default=0)
    minimum = models.PositiveIntegerField(
        "mínimo", default=0, validators=[MaxValueValidator(MAX_BALANCE)]
    )

    objects = StockQuerySet.as_manager()

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(quantity__gte=0, quantity__lte=MAX_BALANCE), name="stock_quantity_valid"
            )
        ]

    def __str__(self):
        return f"{self.product_id}: {self.quantity}"

    @property
    def is_low(self) -> bool:
        return self.product.is_active and self.quantity <= self.minimum


class AdjustmentRequest(models.Model):
    """Diferencia entre lo contado y lo registrado. Solo surte efecto si otra persona la aprueba."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pendiente"
        APPROVED = "approved", "Aprobado"
        REJECTED = "rejected", "Rechazado"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    product = models.ForeignKey(
        "catalog.Product", on_delete=models.PROTECT, related_name="adjustments"
    )
    expected = models.PositiveIntegerField("registrado")
    counted = models.PositiveIntegerField("contado")
    reason = models.CharField("explicación", max_length=500)
    status = models.CharField("estado", max_length=10, choices=Status, default=Status.PENDING)
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    requested_at = models.DateTimeField(auto_now_add=True)
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    decided_at = models.DateTimeField(null=True, blank=True)
    decision_note = models.CharField("comentario", max_length=500, blank=True)

    class Meta:
        ordering = ["-requested_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["product"], condition=Q(status="pending"), name="adjustment_one_pending"
            ),
            models.CheckConstraint(
                condition=Q(status="pending", decided_by=None, decided_at=None)
                | (~Q(status="pending") & Q(decided_by__isnull=False, decided_at__isnull=False)),
                name="adjustment_decision_complete",
            ),
            # La separación de funciones se cumple incluso si fallara el código.
            models.CheckConstraint(
                condition=Q(decided_by=None) | ~Q(decided_by=F("requested_by")),
                name="adjustment_decided_by_another",
            ),
        ]

    def __str__(self):
        return f"{self.product_id}: {self.delta:+}"

    @property
    def delta(self) -> int:
        return self.counted - self.expected


class StockMovement(models.Model):
    """Historial de solo inserción. Un error se corrige con otro movimiento."""

    class Kind(models.TextChoices):
        ENTRY = "entry", "Entrada"
        EXIT = "exit", "Salida"
        ADJUSTMENT = "adjustment", "Ajuste"
        SALE = "sale", "Venta"
        VOID = "void", "Anulación"

    class Reason(models.TextChoices):
        INITIAL = "initial", "Existencia inicial"
        PURCHASE = "purchase", "Compra"
        CUSTOMER_RETURN = "customer_return", "Devolución de cliente"
        DAMAGED = "damaged", "Producto dañado"
        EXPIRED = "expired", "Producto vencido"
        INTERNAL_USE = "internal_use", "Uso interno"
        SUPPLIER_RETURN = "supplier_return", "Devolución a proveedor"
        COUNT = "count", "Conteo físico"
        SALE = "sale", "Venta"
        VOID = "void", "Anulación de venta"
        OTHER = "other", "Otro"

    product = models.ForeignKey(
        "catalog.Product", on_delete=models.PROTECT, related_name="movements"
    )
    kind = models.CharField("tipo", max_length=12, choices=Kind)
    delta = models.IntegerField("cantidad")
    balance = models.PositiveIntegerField("saldo")
    reason = models.CharField("motivo", max_length=20, choices=Reason)
    reference = models.CharField("referencia", max_length=60, blank=True)
    note = models.CharField("nota", max_length=500, blank=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    # Identifica el envío del formulario: repetirlo no repite el movimiento.
    request_key = models.UUIDField(null=True)
    adjustment = models.OneToOneField(
        AdjustmentRequest, null=True, on_delete=models.PROTECT, related_name="movement"
    )
    sale = models.ForeignKey(
        "sales.Sale", null=True, on_delete=models.PROTECT, related_name="movements"
    )

    class Meta:
        ordering = ["-id"]
        constraints = [
            models.UniqueConstraint(fields=["actor", "request_key"], name="movement_request_once"),
            # Cada venta descuenta una vez y se repone, como mucho, una vez.
            models.UniqueConstraint(fields=["sale", "product", "kind"], name="movement_sale_once"),
            models.CheckConstraint(
                condition=Q(kind="entry", delta__gt=0)
                | Q(kind="exit", delta__lt=0)
                | (Q(kind="adjustment", adjustment__isnull=False) & ~Q(delta=0))
                | Q(kind="sale", sale__isnull=False, delta__lt=0)
                | Q(kind="void", sale__isnull=False, delta__gt=0),
                name="movement_sign_valid",
            ),
        ]

    def __str__(self):
        return f"{self.kind} {self.delta:+}"
