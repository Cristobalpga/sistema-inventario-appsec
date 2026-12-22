"""Cifrado de columnas con AES-256-GCM. La clave no está en la base de datos."""

import hashlib
import os
from base64 import b64decode, b64encode

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import models

PREFIX = "v1:"
NONCE_BYTES = 12


def _cipher() -> AESGCM:
    secret = settings.FIELD_ENCRYPTION_KEY
    if len(secret) < 32 or "REEMPLAZAR" in secret:
        raise ImproperlyConfigured(
            "FIELD_ENCRYPTION_KEY debe ser aleatoria y tener 32+ caracteres."
        )
    # El secreto ya es aleatorio: la huella solo lo ajusta a los 256 bits que pide AES.
    return AESGCM(hashlib.sha256(b"inventario:campos:v1:" + secret.encode()).digest())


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
