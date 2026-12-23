"""Exige una cobertura de ramas mayor en los módulos críticos.

Uso, después de `pytest --cov`: python deploy/scripts/coverage_gate.py
"""

import json
import subprocess  # nosec B404
import sys
import tempfile
from pathlib import Path

MINIMUM = 95.0
CRITICAL = {
    "ventas": ("backend/apps/sales/",),
    "inventario": ("backend/apps/inventory/",),
    "permisos": (
        "backend/apps/accounts/access.py",
        "backend/apps/accounts/middleware.py",
        "backend/apps/accounts/permissions.py",
    ),
}


def branch_coverage(files: dict, prefixes: tuple[str, ...]) -> float:
    summaries = [
        data["summary"]
        for name, data in files.items()
        if name.replace("\\", "/").startswith(prefixes)
    ]
    total = sum(summary["num_branches"] for summary in summaries)
    if not total:
        raise SystemExit(f"Sin datos de cobertura para {prefixes}.")
    return 100 * sum(summary["covered_branches"] for summary in summaries) / total


def main() -> int:
    with tempfile.TemporaryDirectory() as folder:
        output = Path(folder) / "coverage.json"
        command = [sys.executable, "-m", "coverage", "json", "-q", "--fail-under=0", "-o", output]
        subprocess.run(command, check=True)  # nosec B603
        files = json.loads(output.read_text())["files"]
    results = {name: branch_coverage(files, prefixes) for name, prefixes in CRITICAL.items()}
    for name, value in results.items():
        print(f"{'OK   ' if value >= MINIMUM else 'FALLO'} ramas de {name}: {value:.1f} %")
    return 0 if min(results.values()) >= MINIMUM else 1


if __name__ == "__main__":
    sys.exit(main())
