"""Piezas comunes: qué es un reporte y cómo se convierte en tabla o en CSV."""

import csv
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from io import StringIO

from django.http import HttpResponse
from django.utils import timezone
from django.utils.formats import date_format, number_format

from apps.core.templatetags.money import money

MAX_EXPORT_ROWS = 50_000
FORMULA_START = ("=", "+", "-", "@", "＝", "＋", "－", "＠")


class TooManyRows(Exception):
    pass


@dataclass(frozen=True)
class Column:
    label: str
    value: str | Callable
    is_money: bool = False
    is_number: bool = False

    def read(self, row):
        if callable(self.value):
            return self.value(row)
        return row[self.value] if isinstance(row, dict) else getattr(row, self.value)

    @property
    def css(self) -> str:
        return "number" if self.is_money or self.is_number else ""

    def display(self, row) -> str:
        value = self.read(row)
        if self.is_money:
            return money(value)
        if isinstance(value, datetime):
            return date_format(timezone.localtime(value), "SHORT_DATETIME_FORMAT")
        if isinstance(value, date):
            return date_format(value, "SHORT_DATE_FORMAT")
        return number_format(value) if isinstance(value, int) else str(value)


@dataclass(frozen=True)
class Report:
    columns: list[Column]
    rows: Iterable  # Lista o consulta: se pagina y se recorta sin leerla entera.
    totals: list[tuple[str, str]] = ()

    def cells(self, rows):
        return [[(c.display(row), c.css) for c in self.columns] for row in rows]


def csv_cell(value) -> str:
    """Los números salen con coma decimal. Un texto nunca puede ejecutarse como fórmula."""
    if isinstance(value, datetime):
        return timezone.localtime(value).strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(value, Decimal):
        return format(value, "f").replace(".", ",")
    if isinstance(value, int | date):
        return str(value)
    text = str(value)
    risky = text.lstrip().startswith(FORMULA_START) or text.startswith(("\t", "\r", "\n"))
    return f"'{text}" if risky else text


def csv_response(report: Report, filename: str) -> tuple[HttpResponse, int]:
    rows = list(report.rows[: MAX_EXPORT_ROWS + 1])
    if len(rows) > MAX_EXPORT_ROWS:
        raise TooManyRows
    output = StringIO()
    writer = csv.writer(output, delimiter=";")
    writer.writerow(column.label for column in report.columns)
    writer.writerows([csv_cell(c.read(row)) for c in report.columns] for row in rows)
    # La marca BOM hace que Excel reconozca los acentos.
    response = HttpResponse("\ufeff" + output.getvalue(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response, len(rows)
