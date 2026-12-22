"""Navegador real contra la aplicación. Requiere `playwright install chromium`."""

import os
from pathlib import Path

import pytest
from django.db import connection
from playwright.sync_api import sync_playwright

from conftest import PASSWORD


@pytest.fixture(scope="session")
def browser(django_db_setup, django_db_blocker):
    # Playwright mantiene un bucle asíncrono en el hilo de la prueba; Django lo rechazaría.
    os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = "1"
    initial_data = getattr(connection, "_test_serialized_contents", None)
    with sync_playwright() as playwright:
        # Con ese bucle activo, Django abre otra conexión que no conoce los datos iniciales.
        if initial_data is not None:
            connection._test_serialized_contents = initial_data
        if not Path(playwright.chromium.executable_path).exists() and not os.environ.get("CI"):
            pytest.skip("Falta el navegador: playwright install chromium")
        browser = playwright.chromium.launch()
        yield browser
        browser.close()


@pytest.fixture
def open_page(browser, live_server):
    """Abre páginas aisladas y falla si alguna muestra errores de consola o de CSP."""
    contexts, problems = [], []

    def create(**options):
        context = browser.new_context(base_url=live_server.url, locale="es-ES", **options)
        context.set_default_timeout(10_000)
        contexts.append(context)
        page = context.new_page()
        page.on("pageerror", lambda error: problems.append(str(error)))
        page.on(
            "console",
            lambda message: message.type in {"error", "warning"} and problems.append(message.text),
        )
        page.on("dialog", lambda dialog: (problems.append("diálogo"), dialog.dismiss()))
        return page

    create.problems = problems
    yield create
    for context in contexts:
        context.close()
    assert problems == []


@pytest.fixture
def enter(open_page):
    def sign_in(user, password=PASSWORD, **options):
        page = open_page(**options)
        page.goto("/entrar/")
        page.get_by_label("Usuario o correo").fill(user.username)
        page.get_by_label("Contraseña").fill(password)
        page.get_by_role("button", name="Entrar").click()
        page.get_by_role("heading", name="Hola").wait_for()
        return page

    return sign_in
