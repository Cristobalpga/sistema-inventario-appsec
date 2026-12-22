"""Piezas comunes de las vistas con formularios."""

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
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


def handle_form(request, form, save, *, template, context, success, to):
    """Muestra un formulario y, si es válido, guarda con el servicio indicado."""
    if request.method == "POST" and form.is_valid():
        try:
            result = save(form.cleaned_data)
        except ValidationError as error:
            form.add_error(None, error.messages)
        else:
            messages.success(request, success)
            return to(result)
    return render(request, template, {"form": form, **context}, status=form_status(form))
