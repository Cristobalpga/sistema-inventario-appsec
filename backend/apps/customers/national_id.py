"""Formato de la cédula y su índice de búsqueda."""

import re

from django.core.validators import RegexValidator

from apps.core.encryption import blind_index

validate_national_id = RegexValidator(
    re.compile(r"\A(?:PE|E|N|\d{1,2}(?:AV|PI)?)-\d{1,4}-\d{1,6}\Z", re.IGNORECASE),
    "Escribe la cédula con guiones, por ejemplo 0-900-0001.",
)


def national_id_index(value: str) -> str:
    """Permite buscar una cédula cifrada. 0-900-0001 y 0-900-1 son la misma."""
    parts = value.strip().upper().split("-")
    return blind_index("customers.national_id", "-".join(p.lstrip("0") or "0" for p in parts))
