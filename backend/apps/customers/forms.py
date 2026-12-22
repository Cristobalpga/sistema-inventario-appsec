import re

from django import forms
from django.core.validators import RegexValidator

from apps.accounts.forms import PASSWORD_MAX_LENGTH, NewPasswordForm
from apps.accounts.models import User

from .national_id import validate_national_id

_validate_phone = RegexValidator(
    re.compile(r"\A\+?[0-9][0-9 -]{6,19}\Z", re.ASCII),
    "Usa entre 7 y 20 números, espacios o guiones. Puede empezar con +.",
)


class ContactFields(forms.Form):
    phone = forms.CharField(
        label="Teléfono",
        max_length=21,
        validators=[_validate_phone],
        widget=forms.TextInput(attrs={"autocomplete": "tel", "inputmode": "tel"}),
    )
    address = forms.CharField(
        label="Dirección",
        min_length=5,
        max_length=200,
        widget=forms.TextInput(attrs={"autocomplete": "street-address"}),
    )


class ContactForm(ContactFields):
    current_password = forms.CharField(
        label="Contraseña actual",
        max_length=PASSWORD_MAX_LENGTH,
        strip=False,
        help_text="Confirma que eres tú.",
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
    )


class RegistrationForm(ContactFields, NewPasswordForm):
    name = forms.CharField(
        label="Nombre completo",
        max_length=100,
        widget=forms.TextInput(attrs={"autocomplete": "name"}),
    )
    username = forms.CharField(
        label="Usuario",
        max_length=50,
        validators=User._meta.get_field("username").validators,
        help_text="Minúsculas sin acentos, números, puntos o guiones.",
        widget=forms.TextInput(attrs={"autocomplete": "username"}),
    )
    national_id = forms.CharField(
        label="Cédula",
        max_length=16,
        validators=[validate_national_id],
        help_text="Con guiones, por ejemplo 0-900-0001.",
        widget=forms.TextInput(attrs={"autocomplete": "off"}),
    )
    field_order = [
        "name",
        "username",
        "national_id",
        "phone",
        "address",
        "new_password",
        "confirmation",
    ]
