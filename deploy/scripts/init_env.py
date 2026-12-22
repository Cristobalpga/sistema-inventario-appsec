"""Crea .env desde .env.example con secretos aleatorios. Nunca sobrescribe uno existente."""

import os
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PLACEHOLDER = "REEMPLAZAR"


def render(template: str) -> str:
    lines = []
    for line in template.splitlines():
        if not line.startswith("#") and line.endswith(f"={PLACEHOLDER}"):
            line = line.removesuffix(PLACEHOLDER) + secrets.token_urlsafe(48)
        lines.append(line)
    return "\n".join(lines) + "\n"


def main() -> int:
    content = render((ROOT / ".env.example").read_text(encoding="utf-8"))
    try:
        descriptor = os.open(ROOT / ".env", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        print(".env ya existe; no se modificó.", file=sys.stderr)
        return 1
    with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as target:
        target.write(content)
    print(".env creado con secretos aleatorios.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
