from collections.abc import Callable
from dataclasses import dataclass
from functools import wraps

from django.core.paginator import Paginator
from django.db import OperationalError, connection, transaction
from django.shortcuts import render
from django.views.decorators.http import require_safe
from psycopg.errors import QueryCanceled

from apps.accounts.access import requires
from apps.audit.services import record
from apps.core.http import PAGE_SIZE, form_status

from . import forms, queries
from .engine import MAX_EXPORT_ROWS, TooManyRows, csv_response

TIMEOUT = "5s"


@dataclass(frozen=True)
class Spec:
    slug: str
    title: str
    area: str  # Prefijo de sus permisos: «area.view» y «area.export».
    form: type[forms.PeriodForm]
    build: Callable

    @property
    def view_name(self) -> str:
        return f"report-{self.slug}"

    @property
    def export_name(self) -> str:
        return f"report-{self.slug}-export"


REPORTS = [
    Spec("ventas", "Ventas por periodo", "reports_sales", forms.SalesForm, queries.sales_by_period),
    Spec("productos", "Más vendidos", "reports_sales", forms.TopProductsForm, queries.top_products),
    Spec("inventario", "Inventario", "reports_inventory", forms.InventoryForm, queries.inventory),
    Spec("movimientos", "Movimientos", "reports_inventory", forms.MovementsForm, queries.movements),
]
AUDIT = Spec("auditoria", "Auditoría", "audit", forms.AuditForm, queries.audit)


def bounded(view):
    """Un reporte costoso se cancela antes de estorbar a las cajas."""

    @wraps(view)
    def wrapper(request):
        try:
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute("SELECT set_config('statement_timeout', %s, true)", [TIMEOUT])
                return view(request)
        except OperationalError as error:
            if not isinstance(error.__cause__, QueryCanceled):
                raise
            return render(request, "reports/timeout.html", status=503)

    return wrapper


def _export(request, spec, form, report):
    data = form.cleaned_data
    filename = f"{spec.slug}-{data['since']}-{data['until']}.csv"
    response, rows = csv_response(report, filename)
    filters = {name: str(value) for name, value in data.items() if value}
    record("reports.exported", actor=request.user, report=spec.slug, rows=rows, filters=filters)
    return response


def _view(spec: Spec, *, export: bool):
    @require_safe
    @bounded
    def view(request):
        form = spec.form(request.GET, user=request.user)
        report = spec.build(form) if form.is_valid() else None
        if export and report:
            try:
                return _export(request, spec, form, report)
            except TooManyRows:
                limit = f"{MAX_EXPORT_ROWS:,}".replace(",", " ")
                form.add_error(None, f"Son más de {limit} filas. Acota el periodo o los filtros.")
        context = {
            "spec": spec,
            "form": form,
            "report": report,
            "tabs": [r for r in REPORTS if request.user.can(f"{r.area}.view")],
            "can_export": request.user.can(f"{spec.area}.export"),
        }
        if report:
            context["page"] = Paginator(report.rows, PAGE_SIZE).get_page(request.GET.get("page"))
            context["cells"] = report.cells(context["page"])
        return render(request, "reports/report.html", context, status=form_status(form))

    return requires(f"{spec.area}.{'export' if export else 'view'}")(view)


VIEWS = [(spec, _view(spec, export=False), _view(spec, export=True)) for spec in [*REPORTS, AUDIT]]
