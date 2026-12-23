import logging
import time

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST, require_safe

from apps.audit.services import Outcome, record
from apps.core.forms import StateForm
from apps.core.http import PAGE_SIZE, form_status, form_view, run_action

from . import permissions, services
from .access import authenticated, public, requires
from .confirmation import confirm_password
from .forms import (
    ChangePasswordForm,
    CreateUserForm,
    LoginForm,
    ProfileForm,
    RedeemCodeForm,
    RoleDiscountForm,
    RoleForm,
    RolePermissionsForm,
    UserFilterForm,
)
from .middleware import STARTED_AT
from .models import Role, User, UserSession

logger = logging.getLogger(__name__)

# Un solo mensaje para cuenta inexistente, inactiva, contraseña errónea y bloqueo.
LOGIN_ERROR = (
    "No se pudo iniciar sesión. Revisa los datos. "
    "Tras varios intentos fallidos, espera 15 minutos o avisa a un administrador."
)


def _safe_next(request) -> str:
    target = request.POST.get("next") or request.GET.get("next") or ""
    allowed = url_has_allowed_host_and_scheme(
        target, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    )
    return target if allowed else ""


@public
@form_view
def login_view(request):
    if request.user.is_authenticated:
        return redirect("home")
    form = LoginForm(request.POST or None)
    status = 200
    if request.method == "POST" and form.is_valid():
        identifier = form.cleaned_data["identifier"].lower()
        account = User.objects.filter(Q(username=identifier) | Q(email__iexact=identifier)).first()
        # El bloqueo cuenta igual si alguien alterna entre usuario y correo.
        user = authenticate(
            request,
            username=account.username if account else identifier,
            password=form.cleaned_data["password"],
        )
        if user is not None:
            _start_session(request, user)
            return redirect(_safe_next(request) or "home")
        locked = bool(getattr(request, "axes_locked_out", False))
        record("auth.login_failed", outcome=Outcome.FAILURE, resource=account, locked=locked)
        # No incluir usuario, contraseña, cookie ni datos de formularios.
        logger.warning("auth.login_failed locked=%s", locked)
        form.add_error(None, LOGIN_ERROR)
        status = 429 if locked else 400
    return render(
        request,
        "accounts/login.html",
        {"form": form, "next": _safe_next(request), "ended": "sesion" in request.GET},
        status=status,
    )


@transaction.atomic
def _start_session(request, user):
    """Una sola sesión por persona: entrar cierra la que estuviera abierta en otro equipo."""
    # Con la cuenta bloqueada, dos accesos a la vez se atienden de uno en uno.
    User.objects.select_for_update().get(pk=user.pk)
    login(request, user)
    request.session[STARTED_AT] = time.time()
    UserSession.objects.filter(expire_date__lt=timezone.now()).delete()
    replaced, _ = UserSession.objects.filter(user=user).delete()
    if replaced:
        record("auth.session_replaced", actor=user, resource=user)
    # Se guarda aquí, y no al responder, para que el siguiente acceso ya la encuentre.
    request.session.save()
    record("auth.login", actor=user, resource=user)


@authenticated
@require_POST
def logout_view(request):
    record("auth.logout", actor=request.user, resource=request.user)
    logout(request)
    return redirect("login")


@public
@form_view
def redeem_code(request):
    form = RedeemCodeForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            services.redeem_code(form.cleaned_data["code"], form.cleaned_data["new_password"])
        except ValidationError as error:
            form.add_error(None, error)
        else:
            return render(request, "accounts/code_redeemed.html")
    return render(request, "accounts/redeem_code.html", {"form": form}, status=form_status(form))


@authenticated
@form_view
def change_password(request):
    form = ChangePasswordForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        if not confirm_password(
            request, form.cleaned_data["current_password"], action="auth.password_change_failed"
        ):
            if not request.user.is_authenticated:
                return redirect("login")
            form.add_error("current_password", "La contraseña actual no es correcta.")
        else:
            try:
                with transaction.atomic():
                    services.change_own_password(
                        request.user,
                        form.cleaned_data["new_password"],
                        session_key=request.session.session_key,
                    )
                    update_session_auth_hash(request, request.user)
            except ValidationError as error:
                form.add_error("new_password", error)
            else:
                messages.success(request, "Contraseña actualizada. Se cerraron las demás sesiones.")
                return redirect("home")
    return render(
        request, "accounts/change_password.html", {"form": form}, status=form_status(form)
    )


@requires("users.view")
@require_safe
def user_list(request):
    users = User.objects.select_related("role")
    filters = UserFilterForm(request.GET)
    if filters.is_valid():
        data = filters.cleaned_data
        if data["q"]:
            users = users.filter(
                Q(username__icontains=data["q"])
                | Q(display_name__icontains=data["q"])
                | Q(email__icontains=data["q"])
            )
        if data["role"]:
            users = users.filter(role=data["role"])
        if data["active"]:
            users = users.filter(is_active=data["active"] == "1")
    else:
        users = users.none()
    page = Paginator(users, PAGE_SIZE).get_page(request.GET.get("page"))
    return render(request, "accounts/user_list.html", {"filters": filters, "page": page})


@requires("users.create")
@form_view
def user_create(request):
    form = CreateUserForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            user, code = services.create_user(request.user, **form.cleaned_data)
        except ValidationError as error:
            form.add_error(None, error.messages)
        else:
            return render(request, "accounts/code_issued.html", {"account": user, "code": code})
    return render(request, "accounts/user_create.html", {"form": form}, status=form_status(form))


@requires("users.update")
@form_view
def user_detail(request, user_id):
    account = get_object_or_404(User.objects.select_related("role"), pk=user_id)
    form = ProfileForm(request.POST or None, instance=account)
    if request.method == "POST" and form.is_valid():
        try:
            services.update_profile(request.user, account, **form.cleaned_data)
        except ValidationError as error:
            form.add_error(None, error.messages)
        else:
            messages.success(request, "Datos guardados.")
            return redirect("user-detail", user_id)
    context = {
        "account": account,
        "form": form,
        "role_form": RoleForm(initial={"role": account.role_id}),
        "is_self": account.pk == request.user.pk,
        "is_customer": account.role_id == permissions.CUSTOMER,
    }
    return render(request, "accounts/user_detail.html", context, status=form_status(form))


@requires("users.update")
@require_POST
def user_role(request, user_id):
    account = get_object_or_404(User, pk=user_id)
    form = RoleForm(request.POST)

    def action():
        if not form.is_valid():
            raise ValidationError("Elige un rol válido.")
        services.change_role(request.user, account, form.cleaned_data["role"])

    return run_action(request, action, "Rol guardado.", "user-detail", user_id)


@requires("users.deactivate")
@require_POST
def user_state(request, user_id):
    account = get_object_or_404(User, pk=user_id)
    form = StateForm(request.POST)
    return run_action(
        request,
        lambda: services.set_active(request.user, account, form.value()),
        "Estado guardado.",
        "user-detail",
        user_id,
    )


@requires("users.update")
@require_POST
def user_unlock(request, user_id):
    account = get_object_or_404(User, pk=user_id)
    return run_action(
        request,
        lambda: services.unlock(request.user, account),
        "Bloqueo por intentos fallidos retirado.",
        "user-detail",
        user_id,
    )


@requires("users.update")
@require_POST
def user_code(request, user_id):
    account = get_object_or_404(User, pk=user_id)
    try:
        code = services.issue_code(request.user, account)
    except ValidationError as error:
        messages.error(request, " ".join(error.messages))
        return redirect("user-detail", user_id)
    return render(request, "accounts/code_issued.html", {"account": account, "code": code})


@requires("roles.view")
@require_safe
def role_list(request):
    return render(request, "accounts/role_list.html", {"roles": Role.objects.all()})


@requires("roles.update")
@form_view
def role_detail(request, code):
    role = get_object_or_404(Role, pk=code)
    editable = role.pk not in permissions.FIXED
    # El widget solo reconoce listas: con otro tipo de colección no marcaría ninguna casilla.
    form = RolePermissionsForm(initial={"codenames": list(role.codenames)})
    if request.method == "POST":
        form = RolePermissionsForm(request.POST)
        if form.is_valid():
            services.set_role_permissions(request.user, role, set(form.cleaned_data["codenames"]))
            messages.success(request, "Permisos guardados.")
            return redirect("role-list")
    granted = [label for name, label in permissions.ALL.items() if name in role.codenames]
    context = {
        "role": role,
        "form": form,
        "discount_form": RoleDiscountForm(instance=role),
        "editable": editable,
        "granted": granted,
    }
    return render(request, "accounts/role_detail.html", context, status=form_status(form))


@requires("roles.update")
@require_POST
def role_discount(request, code):
    role = get_object_or_404(Role, pk=code)
    form = RoleDiscountForm(request.POST)

    def action():
        if not form.is_valid():
            raise ValidationError("Indica un porcentaje entre 0 y 100, con dos decimales.")
        services.set_role_discount(request.user, role, form.cleaned_data["max_discount"])

    return run_action(request, action, "Descuento máximo guardado.", "role-detail", code)
