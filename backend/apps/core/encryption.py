"""Cifrado de columnas con AES-256-GCM. La clave no está en la base de datos."""

import hashlib
import hmac
import os
from base64 import b64decode, b64encode

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import models

PREFIX = "v1:"
NONCE_BYTES = 12


def _key(purpose: str) -> bytes:
    secret = settings.FIELD_ENCRYPTION_KEY
    if len(secret) < 32 or "REEMPLAZAR" in secret:
        raise ImproperlyConfigured(
            "FIELD_ENCRYPTION_KEY debe ser aleatoria y tener 32+ caracteres."
        )
    # El secreto ya es aleatorio: la huella lo ajusta a 256 bits y da una clave a cada uso.
    return hashlib.sha256(f"inventario:{purpose}:v1:{secret}".encode()).digest()


def _cipher() -> AESGCM:
    return AESGCM(_key("campos"))


def blind_index(context: str, value: str) -> str:
    """Huella con clave de un valor cifrado, para buscarlo o exigir que sea único.

    Una huella sin clave no serviría: hay tan pocas cédulas posibles que se podrían probar todas.
    """
    return hmac.new(_key("indices"), f"{context}:{value}".encode(), hashlib.sha256).hexdigest()


class EncryptedTextField(models.TextField):
    """Texto cifrado y autenticado: un valor alterado o copiado a otra columna no se descifra."""

    def _context(self) -> bytes:
        return f"{self.model._meta.db_table}.{self.column}".encode()

    def get_prep_value(self, value):
        value = super().get_prep_value(value)
        if value is None:
            return None
        nonce = os.urandom(NONCE_BYTES)
        sealed = _cipher().encrypt(nonce, value.encode(), self._context())
        return PREFIX + b64encode(nonce + sealed).decode()

    def from_db_value(self, value, expression, connection):
        if value is None:
            return None
        raw = b64decode(value.removeprefix(PREFIX))
        return _cipher().decrypt(raw[:NONCE_BYTES], raw[NONCE_BYTES:], self._context()).decode()

    def get_lookup(self, lookup_name):
        # Cada cifrado es distinto: comparar daría siempre un resultado vacío y engañoso.
        return super().get_lookup(lookup_name) if lookup_name == "isnull" else None
