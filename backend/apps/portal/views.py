"""Portal de clientes. Solo consulta, y siempre a partir de la cuenta que inició sesión.

Ninguna vista recibe el identificador de un cliente: no hay nada que se pueda cambiar por otro.
"""

from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_safe

from apps.accounts.access import requires
from apps.audit.services import record
from apps.core.http import PAGE_SIZE
from apps.customers.models import Customer
from apps.sales.models import Sale


def _purchases(user):
    return Sale.objects.filter(customer__user=user).select_related("void")


@requires("portal.view")
@require_safe
def purchase_list(request):
    page = Paginator(_purchases(request.user), PAGE_SIZE).get_page(request.GET.get("page"))
    return render(request, "portal/purchase_list.html", {"page": page})


@requires("portal.view")
@require_safe
def purchase_detail(request, sale_id):
    # Una compra ajena responde igual que una inexistente.
    sale = get_object_or_404(_purchases(request.user), public_id=sale_id)
    return render(request, "portal/purchase_detail.html", {"sale": sale, "lines": sale.lines.all()})


@requires("portal.view")
@require_safe
def own_profile(request):
    customer = get_object_or_404(Customer, user=request.user)
    # El número completo de la tarjeta no sale de la base de datos.
    cards = list(customer.cards.defer("number"))
    record("customers.own_data_viewed", actor=request.user, resource=customer)
    return render(request, "portal/profile.html", {"customer": customer, "cards": cards})
