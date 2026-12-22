from django.db.models import Prefetch
from django.shortcuts import render
from django.views.decorators.http import require_safe

from apps.accounts.access import requires
from apps.audit.services import record

from .models import Card, Customer


@requires("customers.view")
@require_safe
def customer_list(request):
    # El número completo de la tarjeta no sale de la base de datos.
    cards = Prefetch("cards", Card.objects.defer("number"))
    customers = list(Customer.objects.prefetch_related(cards)[:100])
    record("customers.viewed", actor=request.user, rows=len(customers))
    return render(request, "customers/customer_list.html", {"customers": customers})
