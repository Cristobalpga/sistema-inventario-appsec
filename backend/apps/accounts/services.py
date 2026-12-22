"""Reglas de cuentas. Cada operación y su evento de auditoría comparten transacción."""

import hashlib
import secrets

from axes.utils import reset as reset_lockouts
from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from apps.audit.services import Outcome, record
from apps.core.db import save_unique

from . import permissions
from .access import authorize
from .models import OneTimeCode, Role, RolePermission, User, UserSession

DUPLICATE_USER = "Ya existe un usuario con ese nombre o correo."
INVALID_CODE = "El código no es válido o ha caducado."


def _digest(code: str) -> str:
    # El código tiene 192 bits aleatorios: una huella rápida basta, no es una contraseña.
    return hashlib.sha256(code.encode()).hexdigest()


def _lock(user: User) -> User:
    return User.objects.select_for_update().get(pk=user.pk)


def _reject_self(actor: User, user: User) -> None:
    if actor.pk == user.pk:
        raise PermissionDenied


def _reject_customer_role(*roles: str) -> None:
    """Una cuenta de cliente nace vinculada a su ficha y nunca pasa a ser del personal."""
    if permissions.CUSTOMER in roles:
        raise ValidationError("Las cuentas de clientes no pueden cambiar de rol.")


def _keep_an_admin(user: User) -> None:
    """Bloquea a todos los administradores, para que dos retiros simultáneos se serialicen."""
    admins = list(User.objects.select_for_update().filter(role_id=permissions.ADMIN).order_by("pk"))
    if not any(admin.is_active and admin.pk != user.pk for admin in admins):
        raise ValidationError("Debe quedar al menos un administrador activo.")


def revoke_sessions(user: User, *, keep: str | None = None) -> None:
    UserSession.objects.filter(user=user).exclude(session_key=keep).delete()


def _expire_codes(user: User) -> None:
    now = timezone.now()
    OneTimeCode.objects.filter(user=user, used_at=None, expires_at__gt=now).update(expires_at=now)


def _issue_code(user: User, issued_by: User | None) -> str:
    code = secrets.token_urlsafe(24)
    # Emitir un código invalida los anteriores.
    _expire_codes(user)
    OneTimeCode.objects.create(
        user=user,
        digest=_digest(code),
        issued_by=issued_by,
        expires_at=timezone.now() + settings.ONE_TIME_CODE_LIFETIME,
    )
    return code


def _create(username, display_name, email, role, actor) -> tuple[User, str]:
    user = User(username=username, display_name=display_name, email=email or None, role=role)
    user.set_unusable_password()
    user.full_clean(exclude=["password"])
    save_unique(user, DUPLICATE_USER, force_insert=True)
    record("users.created", actor=actor, resource=user, role=role.pk)
    return user, _issue_code(user, actor)


@transaction.atomic
def create_user(actor, *, username, display_name, email, role) -> tuple[User, str]:
    authorize(actor, "users.create")
    _reject_customer_role(role.pk)
    return _create(username, display_name, email, role, actor)


@transaction.atomic
def create_customer_account(actor, username: str, display_name: str) -> tuple[User, str]:
    """Solo la usa el módulo de clientes, que vincula la cuenta en la misma transacción."""
    authorize(actor, "customers.grant_access")
    role = Role.objects.get(pk=permissions.CUSTOMER)
    return _create(username, display_name, None, role, actor)


@transaction.atomic
def register_customer_account(username: str, display_name: str, password: str, *, taken) -> User:
    """Alta pública. El rol está fijado aquí: no depende de la solicitud."""
    role = Role.objects.get(pk=permissions.CUSTOMER)
    user = User(username=username, display_name=display_name, role=role)
    validate_password(password, user)
    user.set_password(password)
    user.full_clean(validate_unique=False, validate_constraints=False)
    save_unique(user, taken, force_insert=True)
    return user


@transaction.atomic
def create_admin_from_console(username: str, display_name: str) -> tuple[User, str]:
    """Primer administrador, o recuperación si se perdió el acceso de todos."""
    role = Role.objects.get(pk=permissions.ADMIN)
    return _create(username, display_name, None, role, None)


@transaction.atomic
def update_profile(actor, user, *, display_name, email) -> None:
    authorize(actor, "users.update")
    user = _lock(user)
    values = {"display_name": display_name, "email": email or None}
    changed = [name for name, value in values.items() if getattr(user, name) != value]
    if not changed:
        return
    for name in changed:
        setattr(user, name, values[name])
    user.full_clean(exclude=["password"])
    save_unique(user, DUPLICATE_USER, update_fields=changed)
    record("users.updated", actor=actor, resource=user, fields=changed)


@transaction.atomic
def change_role(actor, user, role: Role) -> None:
    authorize(actor, "users.update")
    _reject_self(actor, user)
    if role.pk != permissions.ADMIN:
        _keep_an_admin(user)
    user = _lock(user)
    _reject_customer_role(role.pk, user.role_id)
    previous = user.role_id
    if previous == role.pk:
        return
    user.role = role
    user.save(update_fields=["role"])
    revoke_sessions(user)
    record("users.role_changed", actor=actor, resource=user, before=previous, after=role.pk)


@transaction.atomic
def set_active(actor, user, active: bool) -> None:
    authorize(actor, "users.deactivate")
    _reject_self(actor, user)
    if not active:
        _keep_an_admin(user)
    user = _lock(user)
    if user.is_active == active:
        return
    user.is_active = active
    user.save(update_fields=["is_active"])
    if not active:
        revoke_sessions(user)
        _expire_codes(user)
    record("users.activated" if active else "users.deactivated", actor=actor, resource=user)


@transaction.atomic
def issue_code(actor, user) -> str:
    authorize(actor, "users.update")
    # Con un código propio se evitaría tener que conocer la contraseña actual.
    _reject_self(actor, user)
    user = _lock(user)
    if not user.is_active:
        raise ValidationError("El usuario está desactivado.")
    code = _issue_code(user, actor)
    record("users.code_issued", actor=actor, resource=user)
    return code


@transaction.atomic
def unlock(actor, user) -> None:
    authorize(actor, "users.update")
    reset_lockouts(username=user.username)
    record("users.unlocked", actor=actor, resource=user)


@transaction.atomic
def change_own_password(user, new_password: str, *, session_key: str) -> None:
    validate_password(new_password, user)
    user.set_password(new_password)
    user.save(update_fields=["password"])
    revoke_sessions(user, keep=session_key)
    # Un código pendiente permitiría deshacer el cambio a quien lo tuviera.
    _expire_codes(user)
    record("auth.password_changed", actor=user, resource=user)


def redeem_code(code: str, new_password: str) -> User:
    user = _redeem(code, new_password)
    if user is None:
        record("auth.code_rejected", outcome=Outcome.FAILURE)
        raise ValidationError(INVALID_CODE)
    return user


@transaction.atomic
def _redeem(code: str, new_password: str) -> User | None:
    entry = (
        OneTimeCode.objects.select_for_update(of=("self",))
        .select_related("user")
        .filter(digest=_digest(code), used_at=None, expires_at__gt=timezone.now())
        .first()
    )
    if entry is None or not entry.user.is_active:
        return None
    # Una contraseña rechazada no gasta el código.
    validate_password(new_password, entry.user)
    entry.used_at = timezone.now()
    entry.save(update_fields=["used_at"])
    entry.user.set_password(new_password)
    entry.user.save(update_fields=["password"])
    revoke_sessions(entry.user)
    reset_lockouts(username=entry.user.username)
    record("auth.code_redeemed", actor=entry.user, resource=entry.user)
    return entry.user


@transaction.atomic
def set_role_permissions(actor, role: Role, codenames: set[str]) -> None:
    authorize(actor, "roles.update")
    if role.pk in permissions.FIXED or not codenames <= permissions.DELEGABLE.keys():
        raise PermissionDenied
    role = Role.objects.select_for_update().get(pk=role.pk)
    current = set(role.grants.values_list("codename", flat=True))
    added, removed = codenames - current, current - codenames
    if not added and not removed:
        return
    role.grants.filter(codename__in=removed).delete()
    RolePermission.objects.bulk_create(RolePermission(role=role, codename=c) for c in added)
    record(
        "roles.permissions_changed",
        actor=actor,
        resource=role,
        added=sorted(added),
        removed=sorted(removed),
    )


@transaction.atomic
def set_role_discount(actor, role: Role, max_discount) -> None:
    authorize(actor, "roles.update")
    if role.pk in permissions.FIXED:
        raise PermissionDenied
    role = Role.objects.select_for_update().get(pk=role.pk)
    before = role.max_discount
    if before == max_discount:
        return
    role.max_discount = max_discount
    role.full_clean()
    role.save(update_fields=["max_discount"])
    record(
        "roles.discount_changed",
        actor=actor,
        resource=role,
        before=str(before),
        after=str(max_discount),
    )
