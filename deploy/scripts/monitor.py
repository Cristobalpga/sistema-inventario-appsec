"""Check the team's approved HTTPS service without credentials or external dependencies."""

import json
import os
import ssl
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, HTTPSHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None


def app_url(value: str) -> str:
    parsed = urlsplit(value)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or not parsed.hostname.endswith(".onrender.com")
        or parsed.netloc != parsed.hostname
        or parsed.path not in ("", "/")
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("APP_URL must be the exact HTTPS .onrender.com origin.")
    return f"https://{parsed.hostname}"


def probe(origin: str) -> None:
    context = ssl.create_default_context(purpose=ssl.Purpose.SERVER_AUTH)
    context.verify_mode = ssl.CERT_REQUIRED
    context.check_hostname = True
    opener = build_opener(NoRedirect(), HTTPSHandler(context=context))
    with opener.open(Request(f"{origin}/health"), timeout=45) as response:
        if response.status != 200 or json.load(response) != {"status": "ok"}:
            raise ValueError("Health check failed.")
    with opener.open(Request(f"{origin}/entrar/"), timeout=45) as response:
        headers = response.headers
        required = {
            "Content-Security-Policy": "default-src 'none'",
            "Strict-Transport-Security": "max-age=",
            "X-Frame-Options": "DENY",
            "X-Content-Type-Options": "nosniff",
        }
        for name, expected in required.items():
            if expected.lower() not in headers.get(name, "").lower():
                raise ValueError(f"Missing or invalid security header: {name}.")
        if response.status != 200:
            raise ValueError("Login page unavailable.")
        if "max-age=0" in headers["Strict-Transport-Security"].lower():
            raise ValueError("HSTS is disabled.")
    print("HTTPS verified; health=200; security headers present.")


def main() -> int:
    origin = app_url(os.environ["APP_URL"])
    if os.environ.get("TEST_ALERT", "false").lower() == "true":
        print("Controlled alert test requested.")
        return 1
    # A Render free service can be asleep. Allow a modest retry interval.
    for attempt in range(3):
        try:
            probe(origin)
            return 0
        except (HTTPError, URLError, TimeoutError, ValueError) as exc:
            print(f"Probe {attempt + 1}/3 failed: {type(exc).__name__}")
            if attempt < 2:
                time.sleep(20)
    return 1


if __name__ == "__main__":
    sys.exit(main())
