import json
import logging

import pytest

from apps.core import context
from apps.core.logging import JsonFormatter
from init_env import render
from sonar_gate import METRICS, failures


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
