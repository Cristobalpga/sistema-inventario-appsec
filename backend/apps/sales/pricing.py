"""Cálculo de importes. Siempre en el servidor y con decimales exactos.

Cada línea se redondea al céntimo (la mitad, hacia arriba) y el total es la suma de las líneas,
así que lo impreso siempre cuadra. El impuesto se aplica después del descuento.
"""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from apps.catalog.models import Product

CENT = Decimal("0.01")
ZERO = Decimal("0.00")


def _percent(amount: Decimal, rate: Decimal) -> Decimal:
    return (amount * rate / 100).quantize(CENT, ROUND_HALF_UP)


@dataclass(frozen=True)
class QuoteLine:
    product: Product
    quantity: int
    discount_rate: Decimal

    @property
    def gross(self) -> Decimal:
        return self.product.price * self.quantity

    @property
    def discount(self) -> Decimal:
        return _percent(self.gross, self.discount_rate)

    @property
    def tax(self) -> Decimal:
        return _percent(self.gross - self.discount, self.product.tax_rate)


@dataclass(frozen=True)
class Quote:
    lines: list[QuoteLine]

    @property
    def subtotal(self) -> Decimal:
        return sum((line.gross for line in self.lines), ZERO)

    @property
    def discount(self) -> Decimal:
        return sum((line.discount for line in self.lines), ZERO)

    @property
    def tax(self) -> Decimal:
        return sum((line.tax for line in self.lines), ZERO)

    @property
    def total(self) -> Decimal:
        return self.subtotal - self.discount + self.tax


def quote(products, quantities: dict, discount_rate: Decimal) -> Quote:
    return Quote([QuoteLine(p, quantities[p.pk], discount_rate) for p in products])
