"""Reglas del repositorio que no deben romperse sin que alguien lo note."""

import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
VALID_ENV = {
    "DJANGO_SECRET_KEY": "x" * 64,
    "DJANGO_ALLOWED_HOSTS": "tienda.example",
    "DB_NAME": "n",
    "DB_USER": "u",
    "DB_PASSWORD": "p",
    "DB_HOST": "h",
}


def load_prod(code="import config.settings.prod", **overrides):
    values = {k: v for k, v in (VALID_ENV | overrides).items() if v is not None}
    inherited = {k: v for k, v in os.environ.items() if not k.startswith(("DB_", "DJANGO_"))}
    return subprocess.run(
        [sys.executable, "-c", code],
        cwd=ROOT / "backend",
        env=inherited | values,
        capture_output=True,
        text=True,
    )


def test_production_accepts_valid_configuration():
    result = load_prod()
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("name", VALID_ENV)
def test_production_requires_each_variable(name):
    result = load_prod(**{name: None})
    assert result.returncode != 0
    assert name in result.stderr


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("DJANGO_SECRET_KEY", "corta"),
        ("DJANGO_SECRET_KEY", "REEMPLAZAR" * 6),
        ("DB_PASSWORD", "REEMPLAZAR"),
        ("DJANGO_ALLOWED_HOSTS", "*"),
    ],
)
def test_production_rejects_unsafe_values(name, value):
    result = load_prod(**{name: value})
    assert "ImproperlyConfigured" in result.stderr


def test_secrets_are_read_literally_and_never_shown():
    """Regresión: un valor que empieza por «$» se tomaba como el nombre de otra variable."""
    code = "import config.settings.prod as s; print(s.DATABASES['default']['PASSWORD'])"
    assert load_prod(code, DB_PASSWORD="$clave$HOME").stdout.strip() == "$clave$HOME"
    result = load_prod(DB_PORT="secreto-mal-colocado")
    assert "DB_PORT" in result.stderr
    assert "secreto-mal-colocado" not in result.stderr


def test_only_the_proxy_publishes_ports_and_only_locally():
    services = yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))["services"]
    published = {name: s["ports"] for name, s in services.items() if "ports" in s}
    assert list(published) == ["proxy"]
    assert all(port.startswith("127.0.0.1:") for port in published["proxy"])


def test_images_are_pinned_by_digest():
    dockerfile = (ROOT / "backend/Dockerfile").read_text(encoding="utf-8")
    bases = re.findall(r"^ARG \w+_IMAGE=(.+)$", dockerfile, re.M)
    assert bases
    assert all("@sha256:" in base for base in bases)
    for name in ("docker-compose.yml", "docker-compose.dev.yml"):
        text = (ROOT / name).read_text(encoding="utf-8")
        for image in re.findall(r"image: (.+)", text):
            assert "@sha256:" in image or image.startswith("inventario-ventas/")


def test_runtime_lock_matches_requirements():
    def pins(path):
        return set(re.findall(r"^[\w.\-]+(?:\[\w+\])?==[^\s;]+", path.read_text(), re.M))

    runtime = pins(ROOT / "backend/requirements.lock")
    assert runtime
    assert runtime <= pins(ROOT / "Requirements.txt")


def test_no_credentials_in_the_code():
    """Ningún ajuste ni archivo de Compose trae escrito el valor de un secreto."""
    names = r"(?:PASSWORD|SECRET_KEY|ENCRYPTION_KEY|PASSPHRASE)"
    compose = re.compile(rf"^\s*\w*{names}: *(?!\$\{{)\S", re.M)
    python = re.compile(rf"{names}\"? *[:=] *f?[\"'][^\"']")
    assert compose.search("  DB_PASSWORD: abc") and python.search('"DB_PASSWORD": "abc"')
    for path in ROOT.glob("docker-compose*.yml"):
        assert not compose.search(path.read_text(encoding="utf-8")), path.name
    for path in (ROOT / "backend").rglob("*.py"):
        assert not python.search(path.read_text(encoding="utf-8")), path.name
    example = (ROOT / ".env.example").read_text(encoding="utf-8")
    assert not re.search(rf"^\w*{names}=(?!REEMPLAZAR$)", example, re.M)


def test_render_settings_require_exact_host_and_secure_configuration():
    code = (
        "import config.settings.render as s; "
        "assert not s.DEBUG and s.SECURE_SSL_REDIRECT; "
        "assert s.SESSION_COOKIE_SECURE and s.CSRF_COOKIE_SECURE; "
        "assert s.DATABASES['default']['OPTIONS']['sslmode']=='require'; "
        "assert 'whitenoise.middleware.WhiteNoiseMiddleware' in s.MIDDLEWARE"
    )
    result = load_prod(code, DJANGO_ALLOWED_HOSTS="demo.onrender.com")
    assert result.returncode == 0, result.stderr
    assert load_prod(code, DJANGO_ALLOWED_HOSTS="*").returncode != 0
    assert load_prod(code, DJANGO_ALLOWED_HOSTS="demo.example").returncode != 0
