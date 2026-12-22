"""Regenera los archivos de bloqueo de Python a partir de los archivos .in.

Uso: python deploy/scripts/lock.py [--upgrade]
"""

import subprocess  # nosec B404
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TARGETS = {
    "backend/requirements-dev.in": "Requirements.txt",
    "backend/requirements.in": "backend/requirements.lock",
}


def main() -> int:
    # Los argumentos nunca llegan al comando: solo deciden si se añade una opción fija.
    upgrade = sys.argv[1:] == ["--upgrade"]
    if sys.argv[1:] and not upgrade:
        raise SystemExit("Uso: python deploy/scripts/lock.py [--upgrade]")
    for index, (source, output) in enumerate(TARGETS.items()):
        command = [
            sys.executable, "-m", "uv", "pip", "compile", source,
            "--universal", "--python-version", "3.13", "--generate-hashes",
            "--custom-compile-command", "python deploy/scripts/lock.py",
            "--output-file", output, "--quiet",
        ]  # fmt: skip
        if index:
            # El bloqueo de ejecución usa exactamente las versiones ya probadas.
            command += ["--constraint", "Requirements.txt"]
        if upgrade:
            command.append("--upgrade")
        subprocess.run(command, cwd=ROOT, check=True)  # nosec B603
    return 0


if __name__ == "__main__":
    sys.exit(main())
