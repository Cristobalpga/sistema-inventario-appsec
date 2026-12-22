"""Lectura literal de variables de entorno: sin interpolar valores ni mostrarlos en errores."""

import os

from django.core.exceptions import ImproperlyConfigured


def text(name: str, default: str | None = None) -> str:
    value = os.environ.get(name) or default
    if value is None:
        raise ImproperlyConfigured(f"Falta la variable de entorno {name}.")
    return value


def integer(name: str, default: int) -> int:
    try:
        return int(text(name, str(default)))
    except ValueError:
        raise ImproperlyConfigured(f"{name} debe ser un número entero.") from None


def items(name: str) -> list[str]:
    return [item.strip() for item in text(name).split(",") if item.strip()]
