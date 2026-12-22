"""Configuración endurecida. La usan Docker Compose local y producción."""

from django.core.exceptions import ImproperlyConfigured

from config import env

from .base import *  # noqa: F403
from .base import ALLOWED_HOSTS, DATABASES, SECRET_KEY

PLACEHOLDER = "REEMPLAZAR"

if len(SECRET_KEY) < 50 or PLACEHOLDER in SECRET_KEY:
    raise ImproperlyConfigured("DJANGO_SECRET_KEY debe ser aleatoria y tener 50+ caracteres.")
if not DATABASES["default"]["PASSWORD"] or PLACEHOLDER in DATABASES["default"]["PASSWORD"]:
    raise ImproperlyConfigured("DB_PASSWORD no está configurada.")
if not ALLOWED_HOSTS or "*" in ALLOWED_HOSTS:
    raise ImproperlyConfigured("DJANGO_ALLOWED_HOSTS debe enumerar los nombres permitidos.")

# Nginx sobrescribe siempre esta cabecera; Gunicorn no es accesible desde fuera.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
TRUST_PROXY_HEADERS = True
SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = env.integer("DJANGO_HSTS_SECONDS", default=0)
SESSION_COOKIE_SECURE = True
SESSION_COOKIE_NAME = "__Host-sessionid"
CSRF_COOKIE_SECURE = True
CSRF_COOKIE_NAME = "__Host-csrftoken"

STORAGES = {
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.ManifestStaticFilesStorage",
    },
}
