"""Pruebas automáticas: misma base que desarrollo, con el modo de depuración apagado."""

from .dev import *  # noqa: F403

DEBUG = False
ALLOWED_HOSTS = ["testserver"]
