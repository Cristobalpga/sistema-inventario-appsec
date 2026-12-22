import time

from django.conf import settings
from django.contrib.auth import logout
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect

from apps.audit.services import Outcome, record

from . import access

STARTED_AT = "started_at"


class SessionLifetimeMiddleware:
    """Cierra las sesiones que superan su duración absoluta, aunque sigan en uso."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            started = request.session.get(STARTED_AT, 0)
            if time.time() - started > settings.SESSION_ABSOLUTE_AGE:
                record("auth.session_expired", actor=request.user, resource=request.user)
                logout(request)
        return self.get_response(request)


class AccessMiddleware:
    """Único punto de control de acceso por rol. Una vista sin declaración queda cerrada."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view, args, kwargs):
        required = getattr(view, "access", None)
        if required == access.PUBLIC:
            return None
        if not request.user.is_authenticated:
            if request.method == "GET":
                return redirect_to_login(request.get_full_path())
            return redirect(settings.LOGIN_URL)
        if required == access.AUTHENTICATED:
            return None
        if required is None or not request.user.can(required):
            self._record_denial(request, required)
            raise PermissionDenied
        return None

    def process_exception(self, request, exception):
        # Reglas por objeto rechazadas en un servicio. Su transacción ya se revirtió, así
        # que el evento se guarda aparte y no se pierde.
        if isinstance(exception, PermissionDenied):
            self._record_denial(request, getattr(request.resolver_match.func, "access", None))

    @staticmethod
    def _record_denial(request, required):
        user = request.user if request.user.is_authenticated else None
        record(
            "access.denied",
            actor=user,
            outcome=Outcome.DENIED,
            required=required,
            route=request.resolver_match.view_name,
            method=request.method,
            target={name: str(value) for name, value in request.resolver_match.kwargs.items()},
        )
