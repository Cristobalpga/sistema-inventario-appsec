"""Comprobación de salud del contenedor web, sin depender de curl."""

import os
import sys
import urllib.request

request = urllib.request.Request(
    f"http://127.0.0.1:{int(os.environ.get('PORT', '8000'))}/healthz/ready",
    headers={
        "Host": os.environ["DJANGO_ALLOWED_HOSTS"].split(",")[0],
        "X-Forwarded-Proto": "https",
    },
)
with urllib.request.urlopen(request, timeout=4) as response:  # nosec B310
    sys.exit(0 if response.status == 200 else 1)
