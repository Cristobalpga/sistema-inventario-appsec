import pytest
from django.core.management import call_command
from django.db import OperationalError, connection, transaction
from django.db.utils import ProgrammingError

pytestmark = pytest.mark.django_db


def test_ready_uses_the_database(client):
    assert client.get("/healthz/ready").json() == {"status": "ok"}


def test_ready_reports_failure_without_details(client, monkeypatch):
    def fail():
        raise OperationalError("host=interno password=x")

    monkeypatch.setattr(connection, "cursor", fail)
    response = client.get("/healthz/ready")
    assert response.status_code == 503
    assert response.json() == {"status": "unavailable"}


def test_models_match_migrations():
    call_command("makemigrations", check=True, dry_run=True)


def test_app_role_can_only_read_and_insert_by_default():
    with connection.cursor() as cursor:
        cursor.execute("RESET ROLE")
        cursor.execute("CREATE TABLE muestra (id int)")
        cursor.execute("SET LOCAL ROLE inventario_app")
        cursor.execute("INSERT INTO muestra VALUES (1)")
        cursor.execute("SELECT count(*) FROM muestra")
        assert cursor.fetchone() == (1,)
        for statement in (
            "UPDATE muestra SET id = 2",
            "DELETE FROM muestra",
            "TRUNCATE muestra",
            "DROP TABLE muestra",
            "CREATE TABLE otra (id int)",
            "DELETE FROM django_migrations",
        ):
            with pytest.raises(ProgrammingError), transaction.atomic():
                cursor.execute(statement)


def test_public_health_endpoint(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["Cache-Control"] == "no-store"
