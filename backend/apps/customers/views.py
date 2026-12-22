from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import F, Prefetch
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST, require_safe

from apps.accounts.access import requires
from apps.audit.services import record
from apps.core.http import PAGE_SIZE, run_action

from . import services
from .models import Card, Customer


@requires("customers.view")
@require_safe
def customer_list(request):
    # El número completo de la tarjeta no sale de la base de datos.
    cards = Prefetch("cards", Card.objects.defer("number"))
    # Primero, quienes esperan verificación.
    customers = Customer.objects.prefetch_related(cards).order_by(
        F("verified_at").asc(nulls_first=True), "name", "pk"
    )
    page = Paginator(customers, PAGE_SIZE).get_page(request.GET.get("page"))
    record("customers.viewed", actor=request.user, rows=len(page.object_list))
    return render(request, "customers/customer_list.html", {"page": page})


@requires("customers.grant_access")
@require_POST
def customer_access(request, customer_id):
    customer = get_object_or_404(Customer, pk=customer_id)
    try:
        user, code = services.grant_access(request.user, customer)
    except ValidationError as error:
        messages.error(request, " ".join(error.messages))
        return redirect("customer-list")
    return render(request, "accounts/code_issued.html", {"account": user, "code": code})


@requires("customers.verify")
@require_POST
def customer_verify(request, customer_id):
    customer = get_object_or_404(Customer, pk=customer_id)
    return run_action(
        request,
        lambda: services.verify_identity(request.user, customer),
        "Identidad verificada.",
        "customer-list",
    )
