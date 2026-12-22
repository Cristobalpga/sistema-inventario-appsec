from django import forms

from . import permissions
from .models import Role, User

PASSWORD_MAX_LENGTH = 128


def staff_roles():
    return Role.objects.exclude(pk=permissions.CUSTOMER)


class LoginForm(forms.Form):
    identifier = forms.CharField(
        label="Usuario o correo",
        max_length=254,
        widget=forms.TextInput(attrs={"autocomplete": "username", "autofocus": True}),
    )
    password = forms.CharField(
        label="Contraseña",
        max_length=PASSWORD_MAX_LENGTH,
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
    )


class NewPasswordForm(forms.Form):
    new_password = forms.CharField(
        label="Contraseña nueva",
        max_length=PASSWORD_MAX_LENGTH,
        strip=False,
        help_text="Al menos 12 caracteres. Evita contraseñas comunes o parecidas a tu nombre.",
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )
    confirmation = forms.CharField(
        label="Repite la contraseña nueva",
        max_length=PASSWORD_MAX_LENGTH,
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    def clean(self):
        data = super().clean()
        if data.get("new_password") != data.get("confirmation"):
            self.add_error("confirmation", "Las contraseñas no coinciden.")
        return data


class RedeemCodeForm(NewPasswordForm):
    code = forms.CharField(
        label="Código de un solo uso",
        max_length=64,
        widget=forms.TextInput(attrs={"autocomplete": "one-time-code", "spellcheck": "false"}),
    )
    field_order = ["code", "new_password", "confirmation"]


class ChangePasswordForm(NewPasswordForm):
    current_password = forms.CharField(
        label="Contraseña actual",
        max_length=PASSWORD_MAX_LENGTH,
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
    )
    field_order = ["current_password", "new_password", "confirmation"]


class ProfileForm(forms.ModelForm):
    """Campos enumerados: rol y estado solo cambian mediante su propia operación."""

    class Meta:
        model = User
        fields = ["display_name", "email"]


class CreateUserForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["username", "display_name", "email", "role"]
        help_texts = {
            "username": "Minúsculas sin acentos, números, puntos o guiones. No se puede cambiar.",
            "email": "Opcional. También sirve para iniciar sesión.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["role"].queryset = staff_roles()


class RoleForm(forms.Form):
    role = forms.ModelChoiceField(staff_roles(), label="Rol", empty_label=None)


class UserFilterForm(forms.Form):
    q = forms.CharField(label="Buscar", max_length=100, required=False)
    role = forms.ModelChoiceField(
        Role.objects.all(), label="Rol", required=False, empty_label="Todos"
    )
    active = forms.ChoiceField(
        label="Estado",
        required=False,
        choices=[("", "Todos"), ("1", "Activos"), ("0", "Inactivos")],
    )


class RoleDiscountForm(forms.ModelForm):
    class Meta:
        model = Role
        fields = ["max_discount"]


class RolePermissionsForm(forms.Form):
    codenames = forms.MultipleChoiceField(
        label="Permisos",
        required=False,
        choices=list(permissions.DELEGABLE.items()),
        widget=forms.CheckboxSelectMultiple,
    )
