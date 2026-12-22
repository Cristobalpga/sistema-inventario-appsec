"""Crea .env desde .env.example con secretos aleatorios. Con --dev crea .env.dev.

Si el archivo ya existe, solo añade las variables que falten; nunca cambia las que tiene.
"""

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


def names(content: str) -> set[str]:
    lines = (line.strip() for line in content.splitlines())
    return {line.split("=", 1)[0] for line in lines if "=" in line and not line.startswith("#")}


def add_missing(path: Path, content: str) -> int:
    current = path.read_text(encoding="utf-8")
    known = names(current)
    missing = [line for line in content.splitlines() if names(line) - known]
    if not missing:
        print(f"{path.name} ya existe y está completo; no se modificó.", file=sys.stderr)
        return 1
    with path.open("a", encoding="utf-8", newline="\n") as target:
        separator = "" if current.endswith("\n") else "\n"
        target.write(separator + "\n".join(missing) + "\n")
    print(f"Variables añadidas a {path.name}: " + ", ".join(sorted(names("\n".join(missing)))))
    return 0


def main(arguments: list[str]) -> int:
    path = ROOT / (".env.dev" if "--dev" in arguments else ".env")
    content = render((ROOT / ".env.example").read_text(encoding="utf-8"))
    try:
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return add_missing(path, content)
    with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as target:
        target.write(content)
    print(f"{path.name} creado con secretos aleatorios.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
