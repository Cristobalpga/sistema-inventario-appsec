"""Verifica desde fuera un entorno local ya iniciado con Docker Compose.

Uso: python deploy/scripts/smoke.py [https://localhost:8443]
"""

import re
import ssl
import sys
import urllib.error
import urllib.request

BASE = sys.argv[1] if len(sys.argv) > 1 else "https://localhost:8443"
# El certificado local es autofirmado; este script no debe usarse contra producción.
CONTEXT = ssl._create_unverified_context()  # noqa: S323  # nosec B323  # nosemgrep


def fetch(path, **headers):
    request = urllib.request.Request(BASE + path, headers=headers)
    try:
        response = urllib.request.urlopen(request, timeout=10, context=CONTEXT)  # nosec B310
    except urllib.error.HTTPError as error:
        response = error
    with response:
        return response.status, response.headers, response.read().decode()


def main() -> int:
    status, headers, body = fetch("/")
    stylesheet = re.search(r'href="(/static/[^"]+\.css)"', body)
    forged = "f" * 32
    checks = {
        "La página inicial responde 200": status == 200,
        "CSP presente": "default-src 'none'" in headers.get("Content-Security-Policy", ""),
        "Nginx no revela su versión": headers.get("Server") == "nginx",
        "Los archivos estáticos se sirven": bool(stylesheet) and fetch(stylesheet[1])[0] == 200,
        "La salud interna no se publica": fetch("/healthz/ready")[0] == 404,
        "Un Host desconocido se rechaza": fetch("/", Host="malicioso.example")[0] == 400,
        "El ID de correlación externo se ignora": fetch("/", **{"X-Request-ID": forged})[1][
            "X-Request-ID"
        ]
        != forged,
    }
    for name, passed in checks.items():
        print(("OK    " if passed else "FALLO ") + name)
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
