"""Deploy the exact verified web digest; success requires Render live and HTTPS health."""

import json
import os
import re
import ssl
import sys
import time
from urllib.error import HTTPError
from urllib.request import HTTPSHandler, Request, build_opener

from monitor import NoRedirect, app_url, probe

API = "https://api.render.com/v1"


def api(path: str, payload: dict | None = None) -> dict:
    context = ssl.create_default_context(purpose=ssl.Purpose.SERVER_AUTH)
    context.verify_mode = ssl.CERT_REQUIRED
    context.check_hostname = True
    opener = build_opener(NoRedirect(), HTTPSHandler(context=context))
    request = Request(
        f"{API}{path}",
        data=json.dumps(payload).encode() if payload is not None else None,
        headers={
            "Authorization": f"Bearer {os.environ['RENDER_API_KEY']}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST" if payload is not None else "GET",
    )
    try:
        with opener.open(request, timeout=30) as response:
            return json.load(response)
    except HTTPError as exc:
        detail = exc.read(4096).decode("utf-8", errors="replace")
        token = os.environ.get("RENDER_API_KEY", "")
        if token:
            detail = detail.replace(token, "[REDACTED]")
        raise SystemExit(f"Render API HTTP {exc.code}: {detail!r}") from None


def main() -> int:
    image = os.environ["WEB_IMAGE"]
    service = os.environ["RENDER_SERVICE_ID"]
    origin = app_url(os.environ["APP_URL"])
    if not re.fullmatch(
        r"ghcr\.io/cristobalpga/sistema-inventario-appsec/web@sha256:[0-9a-f]{64}", image
    ):
        raise SystemExit("Expected the verified GHCR web image by SHA256 digest.")
    if not re.fullmatch(r"srv-[a-zA-Z0-9]+", service):
        raise SystemExit("Invalid Render service ID.")
    deploy = api(f"/services/{service}/deploys", {"imageUrl": image})
    deploy_id = deploy["id"]
    if not re.fullmatch(r"dep-[a-zA-Z0-9]+", deploy_id):
        raise SystemExit("Invalid deploy identifier from Render.")
    print(f"Requested {image}; deploy {deploy_id}.")
    deadline = time.monotonic() + 900
    while time.monotonic() < deadline:
        state = api(f"/services/{service}/deploys/{deploy_id}")
        status = state["status"]
        if status == "live":
            # API confirmation is tied to the deployment ID requested for this exact digest.
            # If returned, the image SHA must agree. Dashboard evidence still required.
            image_data = state.get("image") or {}
            digest = image_data.get("sha")
            if digest and digest not in (image.split("@")[1], image.split(":")[-1]):
                raise SystemExit("Render reported a different image digest.")
            probe(origin)
            print(f"Render deployment {deploy_id} is live; public health verified.")
            return 0
        if status in {
            "build_failed",
            "update_failed",
            "pre_deploy_failed",
            "canceled",
            "deactivated",
        }:
            raise SystemExit(f"Render deployment failed: {status}")
        time.sleep(15)
    raise SystemExit("Render did not reach live before the deadline.")


if __name__ == "__main__":
    sys.exit(main())
