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
