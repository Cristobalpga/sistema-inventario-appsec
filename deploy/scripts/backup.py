"""Respaldo cifrado y restauración de la base de datos de Docker Compose.

Uso:
    python deploy/scripts/backup.py create
    python deploy/scripts/backup.py restore backups/inventario-AAAAMMDD-HHMMSS.dump.gpg

Los datos salen del contenedor ya cifrados. El respaldo no incluye sesiones ni intentos de
acceso: quien lo obtuviera no podría suplantar a nadie. Solo se restaura en una base vacía.
"""

import os
import subprocess  # nosec B404
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FOLDER = ROOT / "backups"
PREPARE = """
set -euo pipefail
export GNUPGHOME=/tmp/gnupg
mkdir -p -m 700 "$GNUPGHOME"
IFS= read -r passphrase
gpg_() { gpg --batch --quiet --pinentry-mode loopback --passphrase-fd 3 "$@" 3<<<"$passphrase"; }
"""
CREATE = """
PGPASSWORD="$DB_BACKUP_PASSWORD" pg_dump -h 127.0.0.1 -U inventario_backup -Fc \
    --exclude-table-data=accounts_usersession --exclude-table-data='axes_*' "$POSTGRES_DB" \
    | gpg_ --symmetric --cipher-algo AES256
"""
# Descifra todo sin usarlo: detecta una clave errónea o un archivo alterado antes de restaurar.
VERIFY = "gpg_ --decrypt >/dev/null"
CHECK_EMPTY = """
count=$(psql -U postgres -d "$POSTGRES_DB" -Atc \
    "SELECT count(*) FROM pg_tables WHERE schemaname = 'public'")
[ "$count" = 0 ] || { echo "La base ya contiene tablas; no se modificó." >&2; exit 1; }
"""
RESTORE = """
gpg_ --decrypt | pg_restore -U postgres -d "$POSTGRES_DB" --single-transaction --exit-on-error
"""


def read_passphrase() -> str:
    value = os.environ.get("BACKUP_PASSPHRASE", "")
    env_file = ROOT / ".env"
    if not value and env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            if line.startswith("BACKUP_PASSPHRASE="):
                value = line.split("=", 1)[1]
    if len(value) < 20 or "REEMPLAZAR" in value:
        raise SystemExit("BACKUP_PASSPHRASE debe tener al menos 20 caracteres.")
    return value


def run_in_database(script: str, passphrase: str, source=None, target=None) -> None:
    command = ["docker", "compose", "exec", "-T", "db", "bash", "-c", PREPARE + script]
    process = subprocess.Popen(  # nosec B603  # nosemgrep
        command, cwd=ROOT, stdin=subprocess.PIPE, stdout=target
    )
    try:
        # La clave viaja por la entrada estándar: no aparece en la lista de procesos.
        process.stdin.write(passphrase.encode() + b"\n")
        while source and (chunk := source.read(1 << 20)):
            process.stdin.write(chunk)
        process.stdin.close()
    except BrokenPipeError:
        pass  # El proceso terminó antes; su código de salida explica el motivo.
    if process.wait():
        raise SystemExit("La operación falló; consulta el mensaje anterior.")


def create(passphrase: str) -> None:
    FOLDER.mkdir(mode=0o700, exist_ok=True)
    name = f"inventario-{datetime.now(UTC):%Y%m%d-%H%M%S}.dump.gpg"
    partial, final = FOLDER / f"{name}.partial", FOLDER / name
    descriptor = os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as target:
        run_in_database(CREATE, passphrase, target=target)
    with partial.open("rb") as source:
        run_in_database(VERIFY, passphrase, source=source)
    partial.rename(final)
    print(f"Respaldo cifrado y verificado: {final.relative_to(ROOT)}")


def restore(passphrase: str, path: Path) -> None:
    for script in (CHECK_EMPTY, VERIFY, RESTORE):
        with path.open("rb") as source:
            run_in_database(script, passphrase, source=None if script == CHECK_EMPTY else source)
    print("Base restaurada. Inicia el resto con: docker compose up -d --wait")


def main() -> int:
    match sys.argv[1:]:
        case ["create"]:
            create(read_passphrase())
        case ["restore", path] if Path(path).is_file():
            restore(read_passphrase(), Path(path))
        case _:
            print(__doc__, file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
