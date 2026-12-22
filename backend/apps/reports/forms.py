from datetime import date, datetime, time, timedelta

from django import forms
from django.core.validators import MaxValueValidator, MinValueValidator
from django.utils import timezone

from apps.accounts.models import User
from apps.audit.actions import ACTIONS
from apps.audit.models import AuditEvent
from apps.catalog.services import visible_categories
from apps.core.forms import RangeForm
from apps.inventory.models import StockMovement
from apps.sales.services import visible_sales

DEFAULT_DAYS = 30
MAX_DAYS = 366
_reasonable = [MinValueValidator(date(2000, 1, 1)), MaxValueValidator(date(2100, 12, 31))]


def _category():
    return forms.ModelChoiceField(None, label="Categoría", required=False, empty_label="Todas")


def _person():
    return forms.ModelChoiceField(None, label="Persona", required=False, empty_label="Todas")


def _start(day: date) -> datetime:
    return timezone.make_aware(datetime.combine(day, time.min))


class PeriodForm(RangeForm):
    """Todo reporte se limita a un periodo. Sin fechas, muestra los últimos 30 días."""

    def __init__(self, data, *, user):
        data, today = data.copy(), timezone.localdate()
        data.setdefault("since", str(today - timedelta(days=DEFAULT_DAYS - 1)))
        data.setdefault("until", str(today))
        super().__init__(data)
        self.user = user
        for name in ("since", "until"):
            self.fields[name].required = True
            self.fields[name].validators += _reasonable
        if "category" in self.fields:
            self.fields["category"].queryset = visible_categories(user)

    def clean(self):
        data = super().clean()
        since, until = data.get("since"), data.get("until")
        if since and until and (until - since).days >= MAX_DAYS:
            self.add_error("until", f"El periodo no puede superar {MAX_DAYS} días.")
        return data

    def period(self, field="created_at") -> dict:
        """Filtro por fechas locales que aprovecha el índice de la columna."""
        return {
            f"{field}__gte": _start(self.cleaned_data["since"]),
            f"{field}__lt": _start(self.cleaned_data["until"] + timedelta(days=1)),
        }


class SalesForm(PeriodForm):
    group = forms.ChoiceField(
        label="Agrupar por", required=False, choices=[("day", "Día"), ("month", "Mes")]
    )
    cashier = _person()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Solo se ofrecen personas cuyas ventas ya puede consultar.
        sellers = visible_sales(self.user).values("cashier")
        self.fields["cashier"].queryset = User.objects.filter(pk__in=sellers)


class TopProductsForm(PeriodForm):
    category = _category()
    order = forms.ChoiceField(
        label="Ordenar por",
        required=False,
        choices=[("quantity", "Unidades"), ("amount", "Importe")],
    )


class InventoryForm(PeriodForm):
    category = _category()
    low = forms.BooleanField(label="Solo inventario bajo", required=False)


class MovementsForm(PeriodForm):
    q = forms.CharField(label="Nombre o SKU", max_length=100, required=False)
    kind = forms.ChoiceField(
        label="Tipo", required=False, choices=[("", "Todos"), *StockMovement.Kind.choices]
    )


class AuditForm(PeriodForm):
    actor = _person()
    action = forms.ChoiceField(
        label="Acción",
        required=False,
        choices=[("", "Todas"), *sorted(ACTIONS.items(), key=lambda item: item[1])],
    )
    outcome = forms.ChoiceField(
        label="Resultado", required=False, choices=[("", "Todos"), *AuditEvent.Outcome.choices]
    )
    reference = forms.CharField(
        label="ID del recurso o de correlación", max_length=64, required=False
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["actor"].queryset = User.objects.all()
