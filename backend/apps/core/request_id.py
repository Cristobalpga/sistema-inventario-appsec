"""Identificador de correlación de la solicitud en curso."""

import re
import uuid
from contextvars import ContextVar

current_request_id: ContextVar[str] = ContextVar("current_request_id", default="-")

_VALID = re.compile(r"[0-9a-f]{32}")


def resolve(value: str | None) -> str:
    """Acepta solo el formato que genera Nginx; así no se inyecta texto en los registros."""
    if value and _VALID.fullmatch(value):
        return value
    return uuid.uuid4().hex
