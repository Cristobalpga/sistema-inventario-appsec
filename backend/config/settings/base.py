"""Configuración común. Los valores propios de cada entorno llegan por variables de entorno."""

from datetime import timedelta
from pathlib import Path

from config import env

BACKEND_DIR = Path(__file__).resolve().parents[2]
ROOT_DIR = BACKEND_DIR.parent
FRONTEND_DIR = ROOT_DIR / "frontend"

SECRET_KEY = env.text("DJANGO_SECRET_KEY")
# Solo la necesita el servicio web; se comprueba al cifrar o descifrar.
FIELD_ENCRYPTION_KEY = env.text("FIELD_ENCRYPTION_KEY", default="")
DEBUG = False
ALLOWED_HOSTS = env.items("DJANGO_ALLOWED_HOSTS")

INSTALLED_APPS = [
    # Axes y los backends de autenticación necesitan "auth" y "contenttypes". Las tablas de
    # grupos y permisos de Django no se usan: los permisos están en apps.accounts.
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "axes",
    "apps.core",
    "apps.audit",
    "apps.accounts",
    "apps.catalog",
    "apps.customers",
    "apps.inventory",
    "apps.sales",
    "apps.reports",
]

MIDDLEWARE = [
    "apps.core.middleware.RequestContextMiddleware",
    "apps.core.middleware.SecurityHeadersMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "apps.accounts.middleware.SessionLifetimeMiddleware",
    "apps.accounts.middleware.AccessMiddleware",
    "apps.core.middleware.DatabaseBusyMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [FRONTEND_DIR / "templates"],
        "APP_DIRS": False,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env.text("DB_NAME"),
        "USER": env.text("DB_USER"),
        "PASSWORD": env.text("DB_PASSWORD"),
        "HOST": env.text("DB_HOST"),
        "PORT": env.integer("DB_PORT", default=5432),
        "CONN_MAX_AGE": 60,
        "CONN_HEALTH_CHECKS": True,
        "OPTIONS": {"connect_timeout": 5},
    }
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Autenticación
AUTH_USER_MODEL = "accounts.User"
AUTHENTICATION_BACKENDS = [
    "axes.backends.AxesStandaloneBackend",
    "django.contrib.auth.backends.ModelBackend",
]
PASSWORD_HASHERS = ["django.contrib.auth.hashers.Argon2PasswordHasher"]
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 12},
    },
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
        "OPTIONS": {"user_attributes": ("username", "display_name", "email")},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "home"
ONE_TIME_CODE_LIFETIME = timedelta(minutes=30)

# Bloqueo temporal por combinación de usuario e IP: un tercero no puede dejar sin acceso
# a un cajero que se conecta desde otra dirección.
AXES_FAILURE_LIMIT = 5
AXES_COOLOFF_TIME = timedelta(minutes=15)
AXES_LOCKOUT_PARAMETERS = [["username", "ip_address"]]
AXES_RESET_ON_SUCCESS = True
AXES_RESET_COOL_OFF_ON_FAILURE_DURING_LOCKOUT = False
AXES_DISABLE_ACCESS_LOG = True  # La auditoría propia ya registra los accesos.
AXES_CLIENT_IP_CALLABLE = "apps.accounts.access.client_ip"
AXES_ENABLE_ADMIN = False
# Su middleware mostraría una respuesta distinta al bloquear; la vista usa el mensaje genérico.
SILENCED_SYSTEM_CHECKS = ["axes.W002"]

# Sesiones: en servidor, con caducidad por inactividad y caducidad absoluta.
SESSION_ENGINE = "apps.accounts.session_store"
SESSION_COOKIE_AGE = 30 * 60
SESSION_ABSOLUTE_AGE = 10 * 60 * 60
SESSION_SAVE_EVERY_REQUEST = True
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Strict"
MESSAGE_STORAGE = "django.contrib.messages.storage.session.SessionStorage"

# Solo se activa detrás de Nginx, que sobrescribe estas cabeceras.
TRUST_PROXY_HEADERS = False

LANGUAGE_CODE = "es"
TIME_ZONE = env.text("DJANGO_TIME_ZONE", default="UTC")
USE_I18N = True
USE_TZ = True

# Plazo aprobado. La purga la ejecuta `purge_audit`, con la cuenta propietaria.
AUDIT_RETENTION_MONTHS = 12

# Una sola moneda en todo el sistema.
CURRENCY_SYMBOL = env.text("CURRENCY_SYMBOL", default="$")

STATIC_URL = "/static/"
STATIC_ROOT = BACKEND_DIR / "staticfiles"
STATICFILES_DIRS = [FRONTEND_DIR / "static"]

DATA_UPLOAD_MAX_MEMORY_SIZE = 1024 * 1024
DATA_UPLOAD_MAX_NUMBER_FIELDS = 500

X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"
CSRF_COOKIE_HTTPONLY = True
CSRF_COOKIE_SAMESITE = "Strict"

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"json": {"()": "apps.core.logging.JsonFormatter"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "json"}},
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {
        "django": {"handlers": ["console"], "level": "INFO", "propagate": False},
        # Axes escribe en el registro el texto tecleado como usuario, que puede ser una contraseña.
        "axes": {"handlers": ["console"], "level": "ERROR", "propagate": False},
    },
}
