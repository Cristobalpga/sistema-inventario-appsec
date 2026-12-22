import logging
from datetime import timedelta
from decimal import Decimal

from django.db import DatabaseError, connection
from django.db.models import Count, Sum
from django.db.models.functions import Coalesce
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_safe

from apps.accounts.access import authenticated, public
from apps.audit.models import AuditEvent
from apps.audit.services import Outcome
from apps.customers.models import Customer
from apps.inventory.models import AdjustmentRequest, Stock
from apps.sales.services import visible_sales

logger = logging.getLogger(__name__)


@authenticated
@require_safe
def home(request):
    if request.user.can("portal.view"):
        return redirect("purchase-list")
    context = {}
    if request.user.can("sales.view_own"):
        midnight = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
        sales = visible_sales(request.user)
        valid = sales.filter(created_at__gte=midnight, void=None)
        context["today"] = valid.aggregate(
            total=Coalesce(Sum("total"), Decimal(0)), count=Count("pk")
        )
        context["recent_sales"] = sales.select_related("cashier", "void").order_by("-pk")[:5]
        context["sees_all"] = request.user.can("sales.view_all")
    if request.user.can("movements.view"):
        context["low_stock"] = Stock.objects.low().count()
    if request.user.can("adjustments.approve"):
        pending = AdjustmentRequest.objects.filter(status=AdjustmentRequest.Status.PENDING)
        # Las propias no cuentan: tiene que resolverlas otra persona.
        context["pending_adjustments"] = pending.exclude(requested_by=request.user).count()
    if request.user.can("customers.verify"):
        context["unverified"] = Customer.objects.filter(verified_at=None).count()
    if request.user.can("audit.view"):
        since = timezone.now() - timedelta(days=1)
        recent = AuditEvent.objects.filter(created_at__gte=since)
        context["failures"] = recent.filter(outcome=Outcome.FAILURE).count()
        context["denials"] = recent.filter(outcome=Outcome.DENIED).count()
    return render(request, "home.html", context)


@public
@require_safe
def live(request):
    return JsonResponse({"status": "ok"})


@public
@require_safe
def ready(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except DatabaseError:
        logger.exception("La base de datos no responde")
        return JsonResponse({"status": "unavailable"}, status=503)
    return JsonResponse({"status": "ok"})
