import uuid

from django import forms

from apps.catalog.models import Category
from apps.core.forms import RangeForm

from .models import MAX_BALANCE, AdjustmentRequest, Stock, StockMovement
from .services import REASONS

MAX_QUANTITY = 1_000_000


class MovementForm(forms.Form):
    quantity = forms.IntegerField(label="Cantidad", min_value=1, max_value=MAX_QUANTITY)
    reason = forms.ChoiceField(label="Motivo")
    reference = forms.CharField(
        label="Referencia",
        max_length=60,
        required=False,
        help_text="Opcional. Por ejemplo, el número de factura o de albarán.",
    )
    note = forms.CharField(
        label="Nota",
        max_length=500,
        required=False,
        help_text="Obligatoria si el motivo es «Otro».",
        widget=forms.Textarea(attrs={"rows": 2}),
    )
    request_key = forms.UUIDField(widget=forms.HiddenInput, initial=uuid.uuid4)

    def __init__(self, *args, kind, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["reason"].choices = [(r.value, r.label) for r in REASONS[kind]]


class MinimumForm(forms.ModelForm):
    class Meta:
        model = Stock
        fields = ["minimum"]
        help_texts = {
            "minimum": "Se avisará cuando las existencias lleguen a esta cantidad o bajen de ella."
        }


class AdjustmentForm(forms.Form):
    expected = forms.IntegerField(min_value=0, max_value=MAX_BALANCE, widget=forms.HiddenInput)
    counted = forms.IntegerField(label="Unidades contadas", min_value=0, max_value=MAX_BALANCE)
    reason = forms.CharField(
        label="Explicación", max_length=500, widget=forms.Textarea(attrs={"rows": 3})
    )


class DecisionForm(forms.Form):
    note = forms.CharField(max_length=500, required=False)


class StockFilterForm(forms.Form):
    q = forms.CharField(label="Nombre o SKU", max_length=100, required=False)
    category = forms.ModelChoiceField(
        Category.objects.none(), label="Categoría", required=False, empty_label="Todas"
    )
    low = forms.BooleanField(label="Solo inventario bajo", required=False)

    def __init__(self, *args, categories, sees_alerts, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = categories
        if not sees_alerts:
            del self.fields["low"]


class MovementFilterForm(RangeForm):
    q = forms.CharField(label="Nombre o SKU", max_length=100, required=False)
    kind = forms.ChoiceField(
        label="Tipo", required=False, choices=[("", "Todos"), *StockMovement.Kind.choices]
    )


class AdjustmentFilterForm(forms.Form):
    status = forms.ChoiceField(
        label="Estado",
        required=False,
        choices=[("", "Todos"), *AdjustmentRequest.Status.choices],
    )
