"""Declaración de acceso de cada vista. AccessMiddleware la hace cumplir."""

from django.core.exceptions import PermissionDenied

from . import permissions

PUBLIC = "public"
AUTHENTICATED = "authenticated"


def _declare(access):
    def decorator(view):
        view.access = access
        return view

    return decorator


public = _declare(PUBLIC)
authenticated = _declare(AUTHENTICATED)


def requires(codename: str):
    if codename not in permissions.ALL:
        raise ValueError(f"Permiso desconocido: {codename}")
    return _declare(codename)


def authorize(actor, codename: str) -> None:
    """Segunda comprobación, en la capa de servicios."""
    if not actor.can(codename):
        raise PermissionDenied


def client_ip(request) -> str:
    return request.META["REMOTE_ADDR"]
