"""Desarrollo fuera de Docker, contra la base de datos de docker-compose.dev.yml."""

import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

# Secretos aleatorios de cada equipo: no hay ninguno escrito en el código.
_env = Path(__file__).resolve().parents[3] / ".env.dev"
if not _env.exists():
    raise ImproperlyConfigured("Falta .env.dev: python deploy/scripts/init_env.py --dev")
for _line in _env.read_text(encoding="utf-8").splitlines():
    if "=" in _line and not _line.startswith("#"):
        _name, _value = _line.split("=", 1)
        os.environ.setdefault(_name, _value.strip("'"))

# Superusuario: las pruebas crean su propia base y después bajan a los privilegios de la aplicación.
for _name, _value in {
    "DB_USER": "postgres",
    "DB_PASSWORD": os.environ["POSTGRES_PASSWORD"],
    "DB_HOST": "127.0.0.1",
    "DB_PORT": "55432",
}.items():
    os.environ.setdefault(_name, _value)

from .base import *  # noqa: E402, F403

DEBUG = True
