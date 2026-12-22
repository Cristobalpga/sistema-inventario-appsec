import json

import pytest
from django.http import HttpResponse
from django.test import Client
from django.urls import path

from apps.core.logging import JsonFormatter


def explode(request):
    raise RuntimeError("SELECT secreto FROM tabla_interna")


def accept(request):
    return HttpResponse("ok")


urlpatterns = [path("falla", explode), path("accion", accept)]


@pytest.mark.parametrize("url", ["/", "/no-existe"])
def test_security_headers(client, url):
    headers = client.get(url).headers
    assert "default-src 'none'" in headers["Content-Security-Policy"]
    assert "unsafe" not in headers["Content-Security-Policy"]
    assert headers["X-Frame-Options"] == "DENY"
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["Cache-Control"] == "no-store"
    assert len(headers["X-Request-ID"]) == 32


def test_error_logs_keep_the_request_id(client, caplog):
    request_id = client.get("/no-existe").headers["X-Request-ID"]
    record = next(r for r in caplog.records if "Not Found" in r.getMessage())
    assert json.loads(JsonFormatter().format(record))["request_id"] == request_id


def test_unknown_host_is_rejected(client):
    assert client.get("/", headers={"host": "malicioso.example"}).status_code == 400


@pytest.mark.urls(__name__)
def test_errors_do_not_reveal_internals():
    response = Client(raise_request_exception=False).get("/falla")
    assert response.status_code == 500
    body = response.content.decode()
    assert "Error interno" in body
    for leak in ("secreto", "Traceback", "RuntimeError", "/backend/"):
        assert leak not in body


@pytest.mark.urls(__name__)
def test_post_without_csrf_token_is_rejected():
    response = Client(enforce_csrf_checks=True).post("/accion")
    assert response.status_code == 403
    assert "CSRF" not in response.content.decode()
