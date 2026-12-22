from django import forms
from django.core.exceptions import ValidationError


class StateForm(forms.Form):
    active = forms.TypedChoiceField(
        choices=[("1", "Activo"), ("0", "Inactivo")],
        coerce=lambda value: value == "1",
    )

    def value(self) -> bool:
        if not self.is_valid():
            raise ValidationError("Elige un estado válido.")
        return self.cleaned_data["active"]


class RangeForm(forms.Form):
    """Filtro con fecha inicial y final."""

    since = forms.DateField(
        label="Desde", required=False, widget=forms.DateInput(attrs={"type": "date"})
    )
    until = forms.DateField(
        label="Hasta", required=False, widget=forms.DateInput(attrs={"type": "date"})
    )

    def clean(self):
        data = super().clean()
        if data.get("since") and data.get("until") and data["since"] > data["until"]:
            self.add_error("until", "Debe ser igual o posterior a la fecha inicial.")
        return data
