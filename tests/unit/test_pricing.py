from decimal import Decimal
from uuid import uuid4

import pytest
from hypothesis import given
from hypothesis import strategies as st

from apps.catalog.models import Product
from apps.sales.pricing import QuoteLine, quote


def line(price, quantity, tax_rate, discount_rate):
    product = Product(price=Decimal(price), tax_rate=Decimal(tax_rate))
    return QuoteLine(product, quantity, Decimal(discount_rate))


@pytest.mark.parametrize(
    ("values", "gross", "discount", "tax"),
    [
        (("10.00", 1, "21", "0"), "10.00", "0.00", "2.10"),
        (("10.00", 3, "21", "5"), "30.00", "1.50", "5.99"),  # 28,50 × 21 % = 5,985
        (("0.10", 1, "5", "0"), "0.10", "0.00", "0.01"),  # 0,005 sube
        (("0.09", 1, "5", "0"), "0.09", "0.00", "0.00"),  # 0,0045 baja
        (("0.00", 9, "21", "20"), "0.00", "0.00", "0.00"),
        (("9999999999.99", 10, "100", "0"), "99999999999.90", "0.00", "99999999999.90"),
    ],
)  # fmt: skip
def test_known_amounts(values, gross, discount, tax):
    result = line(*values)
    assert (result.gross, result.discount, result.tax) == tuple(
        map(Decimal, (gross, discount, tax))
    )


def rates(maximum):
    return st.decimals(0, maximum, places=2)


items = st.tuples(
    st.decimals(0, Decimal("9999999999.99"), places=2), st.integers(1, 1_000_000), rates(100)
)


@given(st.lists(items, min_size=1, max_size=20), rates(100))
def test_quote_is_always_consistent(rows, discount_rate):
    products = [Product(pk=uuid4(), price=price, tax_rate=tax) for price, _, tax in rows]
    quantities = {p.pk: row[1] for p, row in zip(products, rows, strict=True)}
    result = quote(products, quantities, discount_rate)
    assert result.total == sum(item.gross - item.discount + item.tax for item in result.lines)
    assert 0 <= result.discount <= result.subtotal
    assert result.tax >= 0
    for amount in (result.subtotal, result.discount, result.tax, result.total):
        assert amount == round(amount, 2)
        assert amount < Decimal(10) ** 18  # Cabe en la columna.
    # Frente al cálculo exacto, cada línea se desvía como máximo medio céntimo por redondeo.
    exact = result.subtotal * discount_rate / 100
    assert abs(result.discount - exact) <= Decimal("0.005") * len(rows)


@given(items, rates(100), rates(100))
def test_more_discount_never_costs_more(item, first, second):
    low, high = sorted((first, second))
    price, quantity, tax = item
    totals = []
    for rate in (low, high):
        result = line(price, quantity, tax, rate)
        totals.append(result.gross - result.discount + result.tax)
    assert totals[0] >= totals[1]
