"""One read-only sample. Schedule on the host. No API tokens or message contents."""

import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def probe(url, body=None):
    try:
        with build_opener(ProxyHandler({}), NoRedirect()).open(
            Request(
                url,
                data=body,
                headers={
                    "Content-Type": "application/json",
                    "User-Agent": "Livia-Availability/1.0",
                },
            ),
            timeout=7,
        ) as response:
            return response.status
    except HTTPError as error:
        return error.code
    except OSError:
        return 0


def sample(origin):
    parts = urlsplit(origin)
    if parts.scheme != "https" or not parts.hostname or origin != "https://" + parts.hostname:
        raise ValueError("dedicated_https_origin_required")
    checks = dict(
        panel=probe("http://127.0.0.1:4185/"),
        gateway=probe(origin + "/webhooks/ycloud"),
        webhook=probe(origin + "/webhooks/ycloud", b"{}"),
        private=probe(origin + "/api/state"),
    )
    return dict(
        at=datetime.now(UTC).isoformat(),
        ok=checks == dict(panel=200, gateway=405, webhook=403, private=404),
        **checks,
    )


if __name__ == "__main__":
    os.umask(0o077)
    result = sample(sys.argv[1])
    path = Path("availability.json")
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(result))
    tmp.replace(path)
    if not result["ok"]:
        path.with_name("last-failure.json").write_text(json.dumps(result))
        sys.exit(1)
