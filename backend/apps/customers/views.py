from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST, require_safe

from apps.accounts.access import requires
from apps.audit.services import record

from . import services
from .models import Card, Customer


@requires("customers.view")
@require_safe
def customer_list(request):
    # El número completo de la tarjeta no sale de la base de datos.
    cards = Prefetch("cards", Card.objects.defer("number"))
    customers = list(Customer.objects.prefetch_related(cards)[:100])
    record("customers.viewed", actor=request.user, rows=len(customers))
    return render(request, "customers/customer_list.html", {"customers": customers})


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
