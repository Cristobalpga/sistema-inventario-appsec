import uuid
from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.db.models.functions import Lower


class Category(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField("nombre", max_length=80)
    is_active = models.BooleanField("activa", default=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                Lower("name"),
                name="category_name_unique",
                violation_error_message="Ya existe una categoría con ese nombre.",
            )
        ]

    def __str__(self):
        return self.name


def price_field():
    return models.DecimalField(
        "precio sin impuesto",
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal(0))],
    )


def tax_rate_field():
    return models.DecimalField(
        "impuesto (%)",
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(Decimal(0)), MaxValueValidator(Decimal(100))],
    )


class Product(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sku = models.CharField(
        "SKU",
        max_length=40,
        unique=True,  # Siempre en mayúsculas. Un producto inactivo conserva su SKU.
        error_messages={"unique": "Ya existe un producto con ese SKU."},
        validators=[
            RegexValidator(
                r"\A[A-Z0-9][A-Z0-9._-]{0,39}\Z",
                "Usa letras sin acentos, números, puntos o guiones, sin espacios.",
            )
        ],
    )
    name = models.CharField("nombre", max_length=150)
    description = models.TextField("descripción", max_length=2000, blank=True)
    category = models.ForeignKey(
        Category, verbose_name="categoría", on_delete=models.PROTECT, related_name="products"
    )
    price = price_field()
    tax_rate = tax_rate_field()
    is_active = models.BooleanField("activo", default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name", "sku"]
        constraints = [
            models.CheckConstraint(condition=models.Q(price__gte=0), name="product_price_valid"),
            models.CheckConstraint(
                condition=models.Q(tax_rate__gte=0, tax_rate__lte=100), name="product_tax_valid"
            ),
        ]

    def __str__(self):
        return f"{self.sku} · {self.name}"


class PriceHistory(models.Model):
    """Precio vigente desde cada fecha. Solo inserción."""

    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="price_history")
    price = price_field()
    tax_rate = tax_rate_field()
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]

    def __str__(self):
        return f"{self.product_id}: {self.price}"
