import uuid
from decimal import Decimal
from functools import cached_property

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.sessions.base_session import AbstractBaseSession
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.db.models.functions import Lower

from . import permissions


class Role(models.Model):
    code = models.CharField(primary_key=True, max_length=20)
    name = models.CharField("nombre", max_length=50, unique=True)
    max_discount = models.DecimalField(
        "descuento máximo (%)",
        max_digits=5,
        decimal_places=2,
        default=Decimal(0),
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="Se aplica a cada venta que registren las personas con este rol.",
    )

    class Meta:
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(max_discount__gte=0, max_discount__lte=100),
                name="role_max_discount_valid",
            )
        ]

    def __str__(self):
        return self.name

    @cached_property
    def codenames(self) -> frozenset[str]:
        if self.code == permissions.ADMIN:
            return permissions.ADMIN_PERMISSIONS
        granted = self.grants.values_list("codename", flat=True)
        # Una fila insertada a mano no puede convertir a otro rol en administrador.
        return frozenset(granted) & permissions.DELEGABLE.keys()


class RolePermission(models.Model):
    role = models.ForeignKey(Role, on_delete=models.PROTECT, related_name="grants")
    codename = models.CharField(max_length=50)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["role", "codename"], name="role_permission_unique")
        ]

    def __str__(self):
        return f"{self.role_id}: {self.codename}"


class UserManager(BaseUserManager):
    def get_by_natural_key(self, username):
        return self.select_related("role").get(username=username.lower())


class User(AbstractBaseUser):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    username = models.CharField(
        "usuario",
        max_length=50,
        unique=True,  # El validador solo admite minúsculas: no hay variantes.
        error_messages={"unique": "Ya existe un usuario con ese nombre."},
        validators=[
            RegexValidator(
                r"\A[a-z0-9][a-z0-9._-]{2,49}\Z",
                "Usa entre 3 y 50 letras minúsculas sin acentos, números, puntos o guiones.",
            )
        ],
    )
    display_name = models.CharField("nombre", max_length=100)
    # NULL y no texto vacío: así varias cuentas sin correo no chocan con la unicidad.
    email = models.EmailField("correo", null=True, blank=True)  # noqa: DJ001
    role = models.ForeignKey(Role, verbose_name="rol", on_delete=models.PROTECT)
    is_active = models.BooleanField("activo", default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = UserManager()

    USERNAME_FIELD = "username"
    EMAIL_FIELD = "email"

    class Meta:
        ordering = ["username"]
        constraints = [
            models.UniqueConstraint(
                Lower("email"),
                name="user_email_unique",
                violation_error_message="Ya existe un usuario con ese correo.",
            ),
        ]

    def __str__(self):
        return self.username

    def can(self, codename: str) -> bool:
        if codename not in permissions.ALL:
            raise ValueError(f"Permiso desconocido: {codename}")
        return self.is_active and codename in self.role.codenames


class UserSession(AbstractBaseSession):
    """Sesión asociada a su usuario, para poder revocarlas todas de inmediato."""

    user = models.ForeignKey(User, null=True, on_delete=models.CASCADE, related_name="sessions")

    class Meta(AbstractBaseSession.Meta):
        abstract = False

    @classmethod
    def get_session_store_class(cls):
        from .session_store import SessionStore

        return SessionStore


class OneTimeCode(models.Model):
    """Código para fijar la contraseña. Solo se guarda su huella."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="codes")
    digest = models.CharField(max_length=64, unique=True)
    issued_by = models.ForeignKey(User, null=True, on_delete=models.PROTECT, related_name="+")
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True)

    def __str__(self):
        return f"Código de {self.user_id}"
