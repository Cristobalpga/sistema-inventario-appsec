"""Espera el análisis de SonarQube y falla si no se cumple alguna de estas condiciones:

- El umbral de calidad, que solo mira el código nuevo. En el primer análisis todavía no existe.
- Ningún fallo ni punto de seguridad sin resolver en todo el código. No se aplica a los pull
  requests, donde solo cuenta lo que cambia.

Uso, después del análisis: python deploy/scripts/sonar_gate.py [.scannerwork/report-task.txt]
Lee SONAR_HOST_URL y SONAR_TOKEN.
"""

import json
import os
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

TIMEOUT = 300
METRICS = {
    "vulnerabilities": "Vulnerabilidades",
    "bugs": "Errores",
    "security_hotspots": "Puntos de seguridad por revisar",
}


def api(path: str, **query) -> dict:
    # El token solo se envía al servidor configurado, nunca a una dirección leída del informe.
    host = os.environ["SONAR_HOST_URL"].rstrip("/")
    if not host.startswith(("https://", "http://")):
        raise SystemExit("SONAR_HOST_URL debe empezar por https:// o http://")
    request = urllib.request.Request(
        f"{host}/api/{path}?{urllib.parse.urlencode(query)}",
        headers={"Authorization": f"Bearer {os.environ['SONAR_TOKEN']}"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:  # nosec B310
        return json.load(response)


def finished_task(task_id: str) -> dict:
    deadline = time.monotonic() + TIMEOUT
    while time.monotonic() < deadline:
        task = api("ce/task", id=task_id)["task"]
        if task["status"] == "SUCCESS":
            return task
        if task["status"] not in {"PENDING", "IN_PROGRESS"}:
            raise SystemExit(f"SonarQube no terminó el análisis: {task['status']}")
        time.sleep(3)
    raise SystemExit("SonarQube no terminó el análisis a tiempo.")


def gate_failures(status: str) -> list[str]:
    return [] if status in {"OK", "NONE"} else [f"Umbral de calidad: {status}"]


def failures(measures: list[dict]) -> list[str]:
    values = {measure["metric"]: int(measure["value"]) for measure in measures}
    if missing := METRICS.keys() - values.keys():
        return [f"SonarQube no devolvió: {', '.join(sorted(missing))}"]
    return [f"{label}: {values[name]}" for name, label in METRICS.items() if values[name]]


def main() -> int:
    path = Path(sys.argv[1] if len(sys.argv) > 1 else ".scannerwork/report-task.txt")
    lines = path.read_text(encoding="utf-8").splitlines()
    report = dict(line.split("=", 1) for line in lines if "=" in line)
    task = finished_task(report["ceTaskId"])
    gate = api("qualitygates/project_status", analysisId=task["analysisId"])["projectStatus"]
    print(f"Umbral de calidad: {gate['status']}")
    found = gate_failures(gate["status"])
    if "pullRequest" not in task:
        branch = {"branch": task["branch"]} if "branch" in task else {}
        found += failures(
            api(
                "measures/component",
                component=report["projectKey"],
                metricKeys=",".join(METRICS),
                **branch,
            )["component"]["measures"]
        )
    print("\n".join(found) or "Sin fallos ni puntos de seguridad pendientes.")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
