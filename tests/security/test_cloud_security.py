import runpy
import ssl
import sys
from types import ModuleType

import pytest
from django.core.exceptions import ImproperlyConfigured

import alert_email
import monitor
import render_deploy


@pytest.fixture
def isolated_prod(monkeypatch):
    prod = ModuleType("config.settings.prod")
    prod.ALLOWED_HOSTS = ["demo.onrender.com"]
    prod.DATABASES = {"default": {"OPTIONS": {}}}
    prod.MIDDLEWARE = ["django.middleware.security.SecurityMiddleware"]
    monkeypatch.setitem(sys.modules, "config.settings.prod", prod)
    monkeypatch.setenv("DJANGO_HSTS_SECONDS", "31536000")
    return prod


def test_render_settings_enable_cloud_controls(isolated_prod):
    values = runpy.run_module("config.settings.render")
    assert values["TRUST_PROXY_HEADERS"] is False
    assert values["CSRF_TRUSTED_ORIGINS"] == ["https://demo.onrender.com"]
    assert values["DATABASES"]["default"]["OPTIONS"]["sslmode"] == "require"
    assert values["SECURE_HSTS_SECONDS"] == 31536000
    assert values["MIDDLEWARE"][1] == "whitenoise.middleware.WhiteNoiseMiddleware"


@pytest.mark.parametrize("host", ["localhost", "demo.example", "*"])
def test_render_settings_reject_invalid_hosts(isolated_prod, host):
    isolated_prod.ALLOWED_HOSTS = [host]
    with pytest.raises(ImproperlyConfigured, match="explicit"):
        runpy.run_module("config.settings.render")


def assert_verified(context):
    assert context.verify_mode == ssl.CERT_REQUIRED
    assert context.check_hostname is True
    assert context.cert_store_stats()["x509_ca"] > 0


@pytest.mark.parametrize(
    ("module", "operation"),
    [
        (monitor, lambda: monitor.probe("https://demo.onrender.com")),
        (render_deploy, lambda: render_deploy.api("/test")),
    ],
)
def test_https_client_requires_verified_tls(monkeypatch, module, operation):
    def inspect_context(*, context):
        assert_verified(context)
        raise RuntimeError("TLS verified without network")

    monkeypatch.setattr(module, "HTTPSHandler", inspect_context)
    with pytest.raises(RuntimeError, match="TLS verified without network"):
        operation()


def test_smtp_client_requires_verified_tls(monkeypatch):
    for key, value in {
        "SMTP_HOST": "mail.example",
        "SMTP_USER": "demo@example.test",
        "ALERT_TO": "demo@example.test",
        "GITHUB_REPOSITORY": "example/demo",
        "GITHUB_RUN_ID": "1",
    }.items():
        monkeypatch.setenv(key, value)

    def inspect_context(*args, context, **kwargs):
        assert_verified(context)
        raise RuntimeError("TLS verified without network")

    monkeypatch.setattr(alert_email.smtplib, "SMTP_SSL", inspect_context)
    with pytest.raises(RuntimeError, match="TLS verified without network"):
        alert_email.main()
