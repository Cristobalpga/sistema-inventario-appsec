"""Settings for the single image deployed to Render; Compose keeps settings.prod."""

from django.core.exceptions import ImproperlyConfigured

from config import env

from .prod import *  # noqa: F403
from .prod import ALLOWED_HOSTS, DATABASES, MIDDLEWARE

if not all(host.endswith(".onrender.com") for host in ALLOWED_HOSTS):
    raise ImproperlyConfigured("Render requires an explicit .onrender.com host.")

# Render terminates TLS. Do not trust arbitrary client-provided X-Forwarded-For
# without verifying the platform's proxy chain. The socket IP is conservative but
# may group clients behind a proxy; document this limitation and test the lockout.
TRUST_PROXY_HEADERS = False

MIDDLEWARE = list(MIDDLEWARE)
MIDDLEWARE.insert(
    MIDDLEWARE.index("django.middleware.security.SecurityMiddleware") + 1,
    "whitenoise.middleware.WhiteNoiseMiddleware",
)
# collectstatic already builds a manifest inside the web image.
CSRF_TRUSTED_ORIGINS = [f"https://{host}" for host in ALLOWED_HOSTS]
SECURE_HSTS_SECONDS = env.integer("DJANGO_HSTS_SECONDS", default=31536000)
DATABASES["default"]["OPTIONS"]["sslmode"] = "require"
