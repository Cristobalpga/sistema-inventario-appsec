"""Piezas comunes de las vistas con formularios."""

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import redirect
from django.views.decorators.http import require_http_methods

PAGE_SIZE = 25

form_view = require_http_methods(["GET", "HEAD", "POST"])


def form_status(form) -> int:
    return 400 if form.is_bound and form.errors else 200


def run_action(request, action, success: str, *destination):
    """Ejecuta una operación y redirige con el resultado."""
    try:
        action()
    except ValidationError as error:
        messages.error(request, " ".join(error.messages))
    else:
        messages.success(request, success)
    return redirect(*destination)
