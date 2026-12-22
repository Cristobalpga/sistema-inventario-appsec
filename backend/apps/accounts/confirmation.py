from django.conf import settings
from django.contrib.auth import logout

from apps.audit.services import Outcome, record

FAILED_CONFIRMATIONS = "failed_changes"


def confirm_password(request, password: str, *, action: str) -> bool:
    """Pide de nuevo la contraseña antes de un cambio sensible.

    Quien se siente ante una sesión ajena no puede probar contraseñas sin límite: al llegar al
    máximo la sesión se cierra, y quien llama debe comprobar `request.user`.
    """
    if request.user.check_password(password):
        request.session.pop(FAILED_CONFIRMATIONS, None)
        return True
    record(action, actor=request.user, outcome=Outcome.FAILURE, resource=request.user)
    failures = request.session.get(FAILED_CONFIRMATIONS, 0) + 1
    if failures >= settings.AXES_FAILURE_LIMIT:
        record("auth.session_revoked", actor=request.user, resource=request.user)
        logout(request)
    else:
        request.session[FAILED_CONFIRMATIONS] = failures
    return False
