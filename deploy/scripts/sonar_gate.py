"""Falla si SonarQube tiene algún fallo o punto de seguridad sin resolver en todo el código.

El umbral por defecto de SonarQube solo mira el código nuevo: el primer análisis lo supera
siempre, aunque haya vulnerabilidades.

Uso, después del análisis: python deploy/scripts/sonar_gate.py
Lee SONAR_HOST_URL, SONAR_TOKEN y, si hace falta, SONAR_PROJECT_KEY.
"""

import json
import os
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
METRICS = {
    "vulnerabilities": "Vulnerabilidades",
    "bugs": "Errores",
    "security_hotspots": "Puntos de seguridad por revisar",
}


def project_key() -> str:
    properties = (ROOT / "sonar-project.properties").read_text(encoding="utf-8")
    declared = re.search(r"^sonar\.projectKey=(.+)$", properties, re.M)[1].strip()
    return os.environ.get("SONAR_PROJECT_KEY") or declared


def failures(measures: list[dict]) -> list[str]:
    values = {measure["metric"]: int(measure["value"]) for measure in measures}
    if missing := METRICS.keys() - values.keys():
        return [f"SonarQube no devolvió: {', '.join(sorted(missing))}"]
    return [f"{label}: {values[name]}" for name, label in METRICS.items() if values[name]]


def main() -> int:
    host = os.environ["SONAR_HOST_URL"].rstrip("/")
    if not host.startswith(("https://", "http://")):
        raise SystemExit("SONAR_HOST_URL debe empezar por https:// o http://")
    query = urllib.parse.urlencode({"component": project_key(), "metricKeys": ",".join(METRICS)})
    request = urllib.request.Request(
        f"{host}/api/measures/component?{query}",
        headers={"Authorization": f"Bearer {os.environ['SONAR_TOKEN']}"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:  # nosec B310
        found = failures(json.load(response)["component"]["measures"])
    print("\n".join(found) or "Sin fallos ni puntos de seguridad pendientes.")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
