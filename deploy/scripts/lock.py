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
    for index, (source, output) in enumerate(TARGETS.items()):
        command = [
            sys.executable, "-m", "uv", "pip", "compile", source,
            "--universal", "--python-version", "3.13", "--generate-hashes",
            "--custom-compile-command", "python deploy/scripts/lock.py",
            "--output-file", output, "--quiet", *sys.argv[1:],
        ]  # fmt: skip
        if index:
            # El bloqueo de ejecución usa exactamente las versiones ya probadas.
            command += ["--constraint", "Requirements.txt"]
        subprocess.run(command, cwd=ROOT, check=True)  # nosec B603  # nosemgrep
    return 0


if __name__ == "__main__":
    sys.exit(main())
