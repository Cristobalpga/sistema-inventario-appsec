import logging
from datetime import timedelta

from django.db import DatabaseError, connection
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_safe

from apps.accounts.access import authenticated, public
from apps.audit.models import AuditEvent
from apps.audit.services import Outcome
from apps.inventory.models import AdjustmentRequest, Stock

logger = logging.getLogger(__name__)


@authenticated
@require_safe
def home(request):
    context = {}
    if request.user.can("movements.view"):
        context["low_stock"] = Stock.objects.low().count()
    if request.user.can("adjustments.approve"):
        pending = AdjustmentRequest.objects.filter(status=AdjustmentRequest.Status.PENDING)
        # Las propias no cuentan: tiene que resolverlas otra persona.
        context["pending_adjustments"] = pending.exclude(requested_by=request.user).count()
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
