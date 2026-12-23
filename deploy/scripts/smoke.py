"""Verifica desde fuera un entorno local ya iniciado con Docker Compose.

Uso: python deploy/scripts/smoke.py [https://localhost:8443]
"""

import re
import ssl
import sys
import urllib.error
import urllib.request
from urllib.parse import urlsplit


def local_origin(value: str) -> str:
    parsed = urlsplit(value)
    if (
        parsed.scheme != "https"
        or parsed.hostname not in {"localhost", "127.0.0.1", "::1"}
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path not in {"", "/"}
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("smoke.py admite únicamente orígenes HTTPS de loopback.")
    if parsed.port is None:
        raise ValueError("Indica el puerto local explícito.")
    return f"https://{parsed.netloc}"


class LocalRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        source, target = urlsplit(req.full_url), urlsplit(newurl)
        if (source.scheme, source.netloc) != (target.scheme, target.netloc):
            return None
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(base, path, **headers):
    # Certificado autofirmado admitido exclusivamente en el origen local validado.
    context = ssl._create_unverified_context()  # noqa: S323  # nosec B323
    request = urllib.request.Request(local_origin(base) + path, headers=headers)
    opener = urllib.request.build_opener(
        LocalRedirect(), urllib.request.HTTPSHandler(context=context)
    )
    try:
        response = opener.open(request, timeout=10)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        return response.status, response.headers, response.read().decode()


def main() -> int:
    base = local_origin(sys.argv[1] if len(sys.argv) > 1 else "https://localhost:8443")
    status, headers, body = fetch(base, "/")
    stylesheet = re.search(r'href="(/static/[^"]+\.css)"', body)
    forged = "f" * 32
    checks = {
        "La página inicial responde 200": status == 200,
        "CSP presente": "default-src 'none'" in headers.get("Content-Security-Policy", ""),
        "Nginx no revela su versión": headers.get("Server") == "nginx",
        "Los archivos estáticos se sirven": bool(stylesheet)
        and fetch(base, stylesheet[1])[0] == 200,
        "La salud interna no se publica": fetch(base, "/healthz/ready")[0] == 404,
        "La salud pública mínima responde": fetch(base, "/health")[0] == 200,
        "Un Host desconocido se rechaza": fetch(base, "/", Host="malicioso.example")[0] == 400,
        "El ID de correlación externo se ignora": fetch(base, "/", **{"X-Request-ID": forged})[1][
            "X-Request-ID"
        ]
        != forged,
    }
    for name, passed in checks.items():
        print(("OK    " if passed else "FALLO ") + name)
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
