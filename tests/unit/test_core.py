import json
import logging

import pytest

from apps.core import context
from apps.core.logging import JsonFormatter
from init_env import render
from smoke import local_origin
from sonar_gate import METRICS, failures, gate_failures


def test_request_id_accepts_proxy_format():
    assert context.resolve("a" * 32) == "a" * 32


@pytest.mark.parametrize("value", [None, "", "a" * 31, "A" * 32, "a" * 32 + "\n", "x\ny"])
def test_request_id_replaces_untrusted_values(value):
    resolved = context.resolve(value)
    assert resolved != value
    assert len(resolved) == 32


def test_log_entry_is_one_json_line():
    record = logging.LogRecord("t", logging.INFO, "", 0, "línea 1\nlínea 2", None, None)
    output = JsonFormatter().format(record)
    assert "\n" not in output
    assert json.loads(output)["message"] == "línea 1\nlínea 2"


def test_generated_env_has_distinct_secrets_and_no_placeholders():
    content = render("# X=REEMPLAZAR\nA=REEMPLAZAR\nB=REEMPLAZAR\nC=fijo\n")
    values = dict(line.split("=", 1) for line in content.splitlines() if line[0] != "#")
    assert values["C"] == "fijo"
    assert values["A"] != values["B"]
    assert min(len(values["A"]), len(values["B"])) >= 50


def test_sonar_gate_blocks_any_open_finding():
    def measured(**values):
        return [{"metric": name, "value": str(values.get(name, 0))} for name in METRICS]

    assert failures(measured()) == []
    assert failures(measured(vulnerabilities=2)) == ["Vulnerabilidades: 2"]
    assert failures(measured(security_hotspots=1))
    # Una respuesta incompleta no cuenta como aprobada.
    assert failures([])


@pytest.mark.parametrize("status", ["NONE", "ERROR", "WARN", "UNKNOWN"])
def test_sonar_quality_gate_fails_closed(status):
    assert gate_failures(status)


def test_sonar_quality_gate_requires_ok():
    assert gate_failures("OK") == []


@pytest.mark.parametrize(
    "value",
    [
        "https://example.org:8443",
        "https://localhost@example.org:8443",
        "http://localhost:8443",
        "https://localhost:8443/path",
        "https://localhost:8443?key=1",
        "https://localhost",
    ],
)
def test_local_smoke_rejects_non_loopback_origin(value):
    with pytest.raises(ValueError):
        local_origin(value)


def test_local_smoke_accepts_compose_ports():
    assert local_origin("https://localhost:8443") == "https://localhost:8443"
    assert local_origin("https://localhost:9443") == "https://localhost:9443"
