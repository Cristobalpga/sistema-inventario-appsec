"""Portal de clientes. Cada vista parte de la cuenta que inició sesión.

Ninguna recibe el identificador de un cliente: no hay nada que se pueda cambiar por otro.
"""

from datetime import timedelta

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_safe

from apps.accounts.access import public, requires
from apps.accounts.confirmation import confirm_password
from apps.audit.actions import ACTIONS
from apps.audit.models import AuditEvent
from apps.audit.services import Outcome, record
from apps.core.context import current_ip
from apps.core.http import PAGE_SIZE, form_status, form_view
from apps.customers import services
from apps.customers.forms import CardForm, ConfirmPasswordForm, ContactForm, RegistrationForm
from apps.customers.models import Card, Customer
from apps.sales.models import Sale

REGISTRATIONS_PER_HOUR = 10
RECENT_ACTIVITY = 20
OWN_CHANGES = [
    "customers.contact_changed",
    "customers.card_added",
    "customers.card_updated",
    "customers.card_deleted",
]


def _purchases(user):
    return Sale.objects.filter(customer__user=user).select_related("void")


def _too_many_registrations() -> bool:
    """Frena altas masivas y la búsqueda de usuarios existentes desde una misma dirección."""
    recent = AuditEvent.objects.filter(
        action__in=["customers.registered", "customers.registration_failed"],
        ip_address=current_ip.get(),
        created_at__gte=timezone.now() - timedelta(hours=1),
    )
    return recent.count() >= REGISTRATIONS_PER_HOUR


@public
@form_view
def register(request):
    if request.user.is_authenticated:
        return redirect("home")
    form = RegistrationForm(request.POST or None)
    status = 200
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        if _too_many_registrations():
            form.add_error(None, "Se crearon demasiadas cuentas. Inténtalo dentro de una hora.")
            status = 429
        else:
            data["password"] = data.pop("new_password")
            data.pop("confirmation")
            try:
                services.register(**data)
            except ValidationError as error:
                # Sin el usuario intentado: quien lo escribió no se ha identificado.
                record("customers.registration_failed", outcome=Outcome.FAILURE)
                form.add_error(None, error.messages)
            else:
                return render(request, "portal/registered.html")
    if status == 200:
        status = form_status(form)
    return render(request, "portal/register.html", {"form": form}, status=status)


@requires("portal.view")
@require_safe
def purchase_list(request):
    page = Paginator(_purchases(request.user), PAGE_SIZE).get_page(request.GET.get("page"))
    verified = Customer.objects.filter(user=request.user, verified_at__isnull=False).exists()
    return render(request, "portal/purchase_list.html", {"page": page, "verified": verified})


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
    context = {
        "customer": customer,
        "cards": cards,
        "can_add_card": len(cards) < services.MAX_CARDS,
        "verified": customer.verified_at,
    }
    return render(request, "portal/profile.html", context)


def _confirmed_change(request, form, save, *, template, context, success):
    """Aplica un cambio en los datos propios si la contraseña es correcta."""
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        password = data.pop("current_password")
        if confirm_password(request, password, action="auth.password_confirmation_failed"):
            try:
                save(data)
            except ValidationError as error:
                form.add_error(None, error.messages)
            else:
                messages.success(request, success)
                return redirect("own-profile")
        elif not request.user.is_authenticated:
            return redirect("login")
        else:
            form.add_error("current_password", "La contraseña actual no es correcta.")
    return render(request, template, {"form": form, **context}, status=form_status(form))


@requires("portal.update")
@form_view
def edit_contact(request):
    customer = get_object_or_404(Customer, user=request.user)
    initial = {"phone": customer.phone, "address": customer.address}
    form = ContactForm(request.POST or None, initial=initial)
    return _confirmed_change(
        request,
        form,
        lambda data: services.update_contact(request.user, **data),
        template="portal/contact_form.html",
        context={},
        success="Datos guardados.",
    )


def _own_card(user, card_id):
    # Una tarjeta ajena responde igual que una inexistente. El número completo no se carga.
    return get_object_or_404(Card.objects.defer("number"), pk=card_id, customer__user=user)


@requires("portal.update")
@form_view
def card_create(request):
    return _confirmed_change(
        request,
        CardForm(request.POST or None),
        lambda data: services.add_card(request.user, **data),
        template="portal/card_form.html",
        context={"heading": "Agregar tarjeta"},
        success="Tarjeta guardada.",
    )


@requires("portal.update")
@form_view
def card_edit(request, card_id):
    card = _own_card(request.user, card_id)
    initial = {"holder": card.holder, "expiry": card.expiry}
    return _confirmed_change(
        request,
        CardForm(request.POST or None, initial=initial, editing=True),
        lambda data: services.update_card(request.user, card.pk, **data),
        template="portal/card_form.html",
        context={"heading": "Editar tarjeta", "card": card},
        success="Tarjeta guardada.",
    )


@requires("portal.update")
@form_view
def card_delete(request, card_id):
    card = _own_card(request.user, card_id)
    return _confirmed_change(
        request,
        ConfirmPasswordForm(request.POST or None),
        lambda data: services.delete_card(request.user, card.pk),
        template="portal/card_delete.html",
        context={"card": card},
        success="Tarjeta eliminada.",
    )


@requires("portal.view")
@require_safe
def activity(request):
    mine = Q(actor=request.user) | Q(resource_type="user", resource_id=str(request.user.pk))
    relevant = Q(action__startswith="auth.") | Q(action__in=OWN_CHANGES)
    events = list(AuditEvent.objects.filter(mine & relevant)[:RECENT_ACTIVITY])
    for event in events:
        event.label = ACTIONS[event.action]
    return render(request, "portal/activity.html", {"events": events})
