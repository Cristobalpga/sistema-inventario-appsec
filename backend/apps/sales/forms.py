import uuid
from decimal import Decimal

from django import forms
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, RegexValidator
from django.utils.formats import number_format

from apps.accounts.models import User
from apps.core.forms import RangeForm
from apps.customers.models import Customer
from apps.inventory.forms import MAX_QUANTITY

from .models import Sale

QUANTITY_PREFIX = "quantity-"
_quantity = forms.IntegerField(min_value=0, max_value=MAX_QUANTITY)


def read_quantities(data) -> tuple[dict, list[str]]:
    """Lee {id de producto: cantidad} de la solicitud. Una cantidad 0 quita el producto."""
    quantities, problems = {}, []
    for name in data:
        if not name.startswith(QUANTITY_PREFIX):
            continue
        try:
            product_id = uuid.UUID(name.removeprefix(QUANTITY_PREFIX))
        except ValueError:
            problems.append("La solicitud contiene un producto no válido.")
            continue
        try:
            quantity = _quantity.clean(data[name])
        except ValidationError:
            problems.append("Había una cantidad no válida y se cambió por 1. Revísala.")
            quantity = 1
        if quantity:
            quantities[product_id] = quantity
    return quantities, problems


class SaleForm(forms.Form):
    """Datos generales de la venta. Los importes se muestran, pero nunca se leen de aquí."""

    search = forms.CharField(max_length=150, required=False)
    pick = forms.UUIDField(required=False)
    discount_rate = forms.DecimalField(
        label="Descuento (%)", decimal_places=2, min_value=0, initial=0, required=False
    )
    customer = forms.CharField(
        label="Usuario del cliente (opcional)",
        max_length=50,
        required=False,
        help_text="La compra aparecerá en su cuenta.",
        widget=forms.TextInput(attrs={"autocomplete": "off"}),
    )
    transfer_number = forms.CharField(
        label="Número de transferencia (opcional)",
        max_length=40,
        required=False,
        validators=[RegexValidator(r"\A[A-Za-z0-9-]+\Z", "Usa solo letras, números y guiones.")],
        widget=forms.TextInput(attrs={"autocomplete": "off"}),
    )
    expected_total = forms.DecimalField(max_digits=20, decimal_places=2, required=False)
    request_key = forms.UUIDField(
        error_messages={
            "required": "Abre una venta nueva.",
            "invalid": "Abre una venta nueva.",
        }
    )

    def __init__(self, *args, max_discount, **kwargs):
        super().__init__(*args, **kwargs)
        field = self.fields["discount_rate"]
        field.max_value = max_discount
        field.validators.append(MaxValueValidator(max_discount))
        field.widget.attrs["max"] = max_discount
        field.help_text = f"Máximo para tu rol: {number_format(max_discount)} %."

    def clean_discount_rate(self):
        return self.cleaned_data["discount_rate"] or Decimal(0)

    def clean_customer(self):
        username = self.cleaned_data["customer"].lower()
        if not username:
            return None
        # Quien cobra solo sabe si el usuario existe; no recibe sus datos.
        customer = Customer.objects.only("username").filter(username=username).first()
        if customer is None:
            raise ValidationError("No hay ningún cliente con ese usuario.")
        return customer


class VoidForm(forms.Form):
    reason = forms.CharField(max_length=500)


class SaleFilterForm(RangeForm):
    number = forms.IntegerField(label="Número", min_value=1, max_value=2**63 - 1, required=False)
    status = forms.ChoiceField(
        label="Estado",
        required=False,
        choices=[("", "Todas"), ("valid", "Vigentes"), ("void", "Anuladas")],
    )
    cashier = forms.ModelChoiceField(
        User.objects.none(), label="Persona", required=False, empty_label="Todas"
    )

    def __init__(self, *args, sees_all, **kwargs):
        super().__init__(*args, **kwargs)
        if sees_all:
            sellers = User.objects.filter(pk__in=Sale.objects.values("cashier"))
            self.fields["cashier"].queryset = sellers
        else:
            del self.fields["cashier"]
