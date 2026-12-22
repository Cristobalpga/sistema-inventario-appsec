from apps.core.context import current_ip, current_request_id

from .actions import ACTIONS
from .models import AuditEvent

Outcome = AuditEvent.Outcome


def record(action, *, actor=None, outcome=Outcome.SUCCESS, resource=None, **details):
    """Guarda un evento en la transacción en curso.

    `details` nunca debe contener contraseñas, códigos, identificadores de sesión ni el texto
    que alguien tecleó sin haberse autenticado.
    """
    if action not in ACTIONS:
        raise ValueError(f"Acción de auditoría desconocida: {action}")
    return AuditEvent.objects.create(
        actor=actor,
        action=action,
        outcome=outcome,
        resource_type=resource._meta.model_name if resource is not None else "",
        resource_id=str(resource.pk) if resource is not None else "",
        ip_address=current_ip.get(),
        request_id=current_request_id.get(),
        details=details,
    )
