import logging

from django.db import DatabaseError, connection
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_safe

from apps.accounts.access import authenticated, public

logger = logging.getLogger(__name__)


@authenticated
@require_safe
def home(request):
    return render(request, "home.html")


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
