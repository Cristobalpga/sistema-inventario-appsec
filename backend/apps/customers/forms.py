import re

from django import forms
from django.core.validators import RegexValidator

from apps.accounts.forms import PASSWORD_MAX_LENGTH, NewPasswordForm
from apps.accounts.models import User

from .cards import clean_expiry, clean_number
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


class ConfirmPasswordForm(forms.Form):
    current_password = forms.CharField(
        label="Contraseña actual",
        max_length=PASSWORD_MAX_LENGTH,
        strip=False,
        help_text="Confirma que eres tú.",
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
    )


class ContactForm(ContactFields, ConfirmPasswordForm):
    field_order = ["phone", "address", "current_password"]


class WriteOnlyInput(forms.TextInput):
    """No devuelve a la página lo recibido: el número completo nunca viaja de vuelta."""

    def format_value(self, value):
        return None


class CardForm(ConfirmPasswordForm):
    number = forms.CharField(
        label="Número de tarjeta",
        max_length=24,
        widget=WriteOnlyInput(attrs={"autocomplete": "cc-number", "inputmode": "numeric"}),
    )
    holder = forms.CharField(
        label="Titular",
        max_length=100,
        widget=forms.TextInput(attrs={"autocomplete": "cc-name"}),
    )
    expiry = forms.CharField(
        label="Vencimiento",
        max_length=5,
        help_text="MM/AA",
        widget=forms.TextInput(attrs={"autocomplete": "cc-exp"}),
    )
    field_order = ["number", "holder", "expiry", "current_password"]

    def __init__(self, *args, editing=False, **kwargs):
        super().__init__(*args, **kwargs)
        if editing:
            self.fields["number"].required = False
            self.fields["number"].help_text = "Déjalo vacío para conservar el actual."

    def clean_number(self):
        number = self.cleaned_data["number"]
        return clean_number(number) if number else ""

    def clean_expiry(self):
        return clean_expiry(self.cleaned_data["expiry"])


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
