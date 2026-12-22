"""Desarrollo fuera de Docker, contra la base de datos de docker-compose.dev.yml."""

import os

# Valores públicos, válidos solo para una base local desechable en 127.0.0.1.
for name, value in {
    "DJANGO_SECRET_KEY": "solo-desarrollo-no-usar-en-produccion",  # nosec B105
    "FIELD_ENCRYPTION_KEY": "solo-desarrollo-no-usar-en-produccion",  # nosec B105
    "DJANGO_ALLOWED_HOSTS": "localhost,127.0.0.1",
    "DB_NAME": "inventario",
    "DB_USER": "postgres",
    "DB_PASSWORD": "solo-desarrollo",  # nosec B105
    "DB_HOST": "127.0.0.1",
    "DB_PORT": "55432",
}.items():
    os.environ.setdefault(name, value)

from .base import *  # noqa: E402, F403

DEBUG = True
