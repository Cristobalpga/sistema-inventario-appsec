import csv
import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from io import StringIO

import pytest
from django.core.management import CommandError, call_command
from django.db import connection
from django.utils import timezone

from apps.accounts.models import User
from apps.audit.management.commands.purge_audit import cutoff
from apps.audit.models import AuditEvent
from apps.audit.services import record
from apps.inventory import services as inventory
from apps.inventory.models import Stock
from apps.reports.engine import csv_cell
from apps.sales.services import void_sale

pytestmark = pytest.mark.django_db


@pytest.fixture
def at(monkeypatch):
    """Hace que lo siguiente ocurra en otra fecha."""

    def travel(*moment):
        monkeypatch.setattr(timezone, "now", lambda: datetime(*moment, tzinfo=UTC))

    yield travel
    monkeypatch.undo()


@pytest.fixture
def supervisor(make_user):
    return make_user("supervisor")


@pytest.fixture
def client(supervisor, sign_in, monkeypatch):
    return sign_in(supervisor)


def rows(response):
    return [[text for text, _ in row] for row in response.context["cells"]]


def exported(response):
    assert response.status_code == 200
    assert response["Content-Type"] == "text/csv; charset=utf-8"
    return list(csv.reader(StringIO(response.content.decode("utf-8-sig")), delimiter=";"))


MAY = {"since": "2026-05-01", "until": "2026-05-31"}


@pytest.fixture
def history(at, make_product, make_sale, make_user, sign_in, supervisor):
    coffee = make_product(sku="CAF", name="Café", price="4.50", tax_rate="10", quantity=100)
    rice = make_product(sku="ARR", name="Arroz", price="2.00", tax_rate="0", quantity=100)
    ana, luis = make_user(username="ana"), make_user(username="luis")
    at(2026, 4, 30, 23, 59)
    make_sale(coffee, 50, ana)
    at(2026, 5, 1, 0, 0)
    make_sale(coffee, 3, ana, Decimal(5))
    at(2026, 5, 1, 18)
    make_sale(rice, 10, luis)
    void_sale(supervisor, make_sale(rice, 20, luis), reason="Error")
    at(2026, 5, 31, 23, 59)
    make_sale(coffee, 1, luis)
    at(2026, 6, 1, 0, 0)
    make_sale(rice, 30, ana)
    client = sign_in(supervisor)
    return {"coffee": coffee, "rice": rice, "ana": ana, "client": client}


def test_sales_by_day(history):
    response = history["client"].get("/reportes/ventas/", MAY)
    # 13,50 − 0,68 = 12,82; impuesto 1,28. La venta anulada solo figura como anulada.
    assert rows(response) == [
        ["01/05/2026", "2", "$ 0,68", "$ 32,82", "$ 1,28", "$ 34,10", "1", "$ 40,00"],
        ["31/05/2026", "1", "$ 0,00", "$ 4,50", "$ 0,45", "$ 4,95", "0", "$ 0,00"],
    ]
    assert dict(response.context["report"].totals)["Total"] == "$ 39,05"


def test_sales_filters_and_months(history):
    client = history["client"]
    ana = client.get("/reportes/ventas/", MAY | {"cashier": history["ana"].pk})
    assert [row[1] for row in rows(ana)] == ["1"]
    year = {"since": "2026-01-01", "until": "2026-12-31", "group": "month"}
    months = rows(client.get("/reportes/ventas/", year))
    assert [(row[0], row[1]) for row in months] == [
        ("2026-04", "1"),
        ("2026-05", "3"),
        ("2026-06", "1"),
    ]


def test_days_follow_the_local_time_zone(history):
    with timezone.override("America/Mexico_City"):
        response = history["client"].get("/reportes/ventas/", MAY)
    # A las 00:00 UTC del 1 de mayo todavía es 30 de abril; la del 1 de junio pasa a mayo.
    assert [(row[0], row[1]) for row in rows(response)] == [
        ("01/05/2026", "1"),
        ("31/05/2026", "2"),
    ]


def test_top_products(history):
    client = history["client"]
    by_units = rows(client.get("/reportes/productos/", MAY))
    assert [(r[0], r[3], r[4], r[5]) for r in by_units] == [
        ("ARR", "10", "1", "$ 20,00"),
        ("CAF", "4", "2", "$ 17,32"),
    ]
    everything = {"since": "2026-04-01", "until": "2026-06-30"}
    by_amount = rows(client.get("/reportes/productos/", everything | {"order": "amount"}))
    assert [row[0] for row in by_amount] == ["CAF", "ARR"]
    category = {"category": history["rice"].category_id}
    assert [r[0] for r in rows(client.get("/reportes/productos/", MAY | category))] == ["ARR"]


def test_inventory_report(at, history, make_user, make_adjustment, make_product):
    keeper, coffee = make_user("inventario"), history["coffee"]
    at(2026, 5, 10)
    for kind, reason, quantity in (("entry", "purchase", 7), ("exit", "damaged", 2)):
        inventory.register_movement(
            keeper, coffee, kind=kind, reason=reason, quantity=quantity, request_key=uuid.uuid4()
        )
    inventory.approve_adjustment(make_user("admin"), make_adjustment(coffee, keeper, -1))
    Stock.objects.filter(product=coffee).update(minimum=60)
    make_product(sku="OCULTO", is_active=False)
    client = history["client"]
    assert rows(client.get("/reportes/inventario/", MAY)) == [
        ["ARR", "Arroz", "Cat 2", "0", "0", "0", "-30", "20", "60", "0", ""],
        ["CAF", "Café", "Cat 1", "7", "-2", "-1", "-4", "0", "50", "60", "Bajo"],
    ]
    low = rows(client.get("/reportes/inventario/", MAY | {"low": "on"}))
    assert [row[0] for row in low] == ["CAF"]


def test_movements_report(history):
    client = history["client"]
    listed = rows(client.get("/reportes/movimientos/", MAY | {"q": "arr"}))
    assert [(row[3], row[4]) for row in listed] == [
        ("Anulación", "20"),
        ("Venta", "-20"),
        ("Venta", "-10"),
    ]
    assert listed[0][7].startswith("Venta ")
    assert len(rows(client.get("/reportes/movimientos/", MAY | {"kind": "void"}))) == 1


def test_export_matches_the_page_and_is_audited(history, supervisor):
    table = exported(history["client"].get("/reportes/ventas/exportar/", MAY))
    assert table[0][:2] == ["Periodo", "Ventas"]
    assert table[1:] == [
        ["2026-05-01", "2", "0,68", "32,82", "1,28", "34,10", "1", "40,00"],
        ["2026-05-31", "1", "0,00", "4,50", "0,45", "4,95", "0", "0,00"],
    ]
    event = AuditEvent.objects.get(action="reports.exported")
    assert event.actor == supervisor
    assert event.details == {"report": "ventas", "rows": 2, "filters": MAY}


def test_export_is_not_limited_to_one_page(make_product, make_sale, client):
    product = make_product(quantity=100)
    for _ in range(30):
        make_sale(product, cashier=User.objects.filter(role="cajero").first())
    page = client.get("/reportes/movimientos/")
    assert (len(page.context["cells"]), page.context["page"].paginator.num_pages) == (25, 2)
    assert len(exported(client.get("/reportes/movimientos/exportar/"))) == 31


def test_default_period_is_thirty_days(client):
    form = client.get("/reportes/ventas/").context["form"]
    today = timezone.localdate()
    assert (form.cleaned_data["since"], form.cleaned_data["until"]) == (
        today - timedelta(29),
        today,
    )


def test_every_report_works_without_data(client, admin_client):
    for name in ("ventas", "productos", "inventario", "movimientos"):
        assert "No hay datos" in client.get(f"/reportes/{name}/").content.decode()
        assert len(exported(client.get(f"/reportes/{name}/exportar/"))) == 1


def test_unknown_actions_are_not_recorded():
    with pytest.raises(ValueError, match="desconocida"):
        record("ventas.inventada")


def test_audit_view(admin, admin_client, make_user):
    user = make_user()
    admin_client.post(f"/usuarios/{user.pk}/rol/", {"role": "supervisor"})
    event = AuditEvent.objects.get(action="users.role_changed")

    def listed(**query):
        return rows(admin_client.get("/auditoria/", query))

    row = listed(action="users.role_changed")[0]
    assert row[1:4] == [admin.username, "Rol de usuario modificado", "Correcto"]
    assert row[5] == "antes: cajero; después: supervisor"
    assert len(listed(reference=str(user.pk))) == 1
    assert row in listed(reference=event.request_id)
    assert listed(actor=user.pk) == listed(outcome="failure") == []
    assert len(exported(admin_client.get("/auditoria/exportar/"))) > 1


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("=1+1", "'=1+1"),
        ("+54", "'+54"),
        ("-x", "'-x"),
        ("@SUM(A1)", "'@SUM(A1)"),
        ("  =1", "'  =1"),
        ("\t=1", "'\t=1"),
        ("\r1", "'\r1"),
        ("＝1", "'＝1"),
        ("", ""),
        ("Café; 1 kg", "Café; 1 kg"),
        (-3, "-3"),
        (Decimal("-1234.50"), "-1234,50"),
        (date(2026, 5, 1), "2026-05-01"),
    ],
)
def test_csv_cells(value, expected):
    assert csv_cell(value) == expected


# Retención


@pytest.mark.parametrize(
    ("now", "limit"),
    [
        ((2026, 12, 22), (2025, 12, 22)),
        ((2028, 2, 29), (2027, 2, 28)),
        ((2026, 1, 31), (2025, 1, 28)),
    ],
)
def test_cutoff(now, limit):
    assert cutoff(datetime(*now), 12) == datetime(*limit)


@pytest.fixture
def old_events(at, admin):
    for moment in ((2024, 1, 1), (2025, 12, 21), (2025, 12, 23)):
        at(*moment)
        record("auth.login", actor=admin)
    at(2026, 12, 22)


def test_purge_only_counts_by_default(old_events, capsys):
    call_command("purge_audit")
    assert "2 eventos" in capsys.readouterr().out
    assert AuditEvent.objects.count() == 3


def test_application_account_cannot_purge(old_events):
    with pytest.raises(CommandError):
        call_command("purge_audit", apply=True)
    assert AuditEvent.objects.count() == 3


def test_owner_purges_only_expired_events(old_events, capsys):
    with connection.cursor() as cursor:
        cursor.execute("RESET ROLE")
        cursor.execute("SET LOCAL ROLE inventario_owner")
        cursor.execute("SELECT tableowner FROM pg_tables WHERE tablename = 'audit_auditevent'")
        if cursor.fetchone() != ("inventario_owner",):
            # En la base de pruebas las tablas pertenecen al superusuario que la crea.
            cursor.execute("RESET ROLE")
    call_command("purge_audit", apply=True)
    purge, kept = AuditEvent.objects.all()
    assert (purge.action, purge.details["deleted"]) == ("audit.purged", 2)
    assert kept.created_at.date() == date(2025, 12, 23)
    call_command("purge_audit", apply=True)
    assert AuditEvent.objects.count() == 2
