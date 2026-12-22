"""Reglas del número y del vencimiento de una tarjeta."""

import re

from django.core.exceptions import ValidationError
from django.utils import timezone

_BRANDS = (
    ("Visa", r"4(\d{12}|\d{15}|\d{18})"),
    ("Mastercard", r"(5[1-5]\d{2}|222[1-9]|22[3-9]\d|2[3-6]\d{2}|27[01]\d|2720)\d{12}"),
    ("American Express", r"3[47]\d{13}"),
    ("Discover", r"(6011|65\d{2}|64[4-9]\d)\d{12}"),
)


def _valid_checksum(number: str) -> bool:
    """Algoritmo de Luhn: detecta errores al teclear, no que la tarjeta exista."""
    digits = [int(digit) for digit in reversed(number)]
    doubled = [sum(divmod(digit * 2, 10)) for digit in digits[1::2]]
    return (sum(digits[::2]) + sum(doubled)) % 10 == 0


def clean_number(value: str) -> str:
    """Devuelve solo los dígitos. El mensaje nunca repite el número recibido."""
    number = re.sub(r"[ -]", "", value)
    if not brand_of(number) or not _valid_checksum(number):
        raise ValidationError("El número de tarjeta no es válido.")
    return number


def brand_of(number: str) -> str | None:
    matches = (name for name, pattern in _BRANDS if re.fullmatch(pattern, number, re.ASCII))
    return next(matches, None)


def clean_expiry(value: str) -> str:
    match = re.fullmatch(r"(0[1-9]|1[0-2])/(\d{2})", value, re.ASCII)
    if not match:
        raise ValidationError("Escribe el vencimiento como MM/AA, por ejemplo 08/30.")
    today = timezone.localdate()
    if (2000 + int(match[2]), int(match[1])) < (today.year, today.month):
        raise ValidationError("La tarjeta está vencida.")
    return value
