"""The public PWA bundle is a closed set, independent of every private directory."""

import hashlib
import json
from functools import lru_cache
from pathlib import Path

from fastapi import HTTPException, Response

SHARED = """
agenda-absences.js agenda-day.js agenda-display.js agenda-grid.js agenda-link.js
agenda-openings.js agenda-review.js agenda-sequence.js agenda-team.js agenda-visit.js
agenda.js crm-forms.js agenda-team.css agenda.css visit-summary.js design.css access.css google.js
brand/app-180.png brand/app-192.png brand/app-512.png
brand/dm-sans-LICENSE.txt brand/newsreader-LICENSE.txt
brand/dm-sans-latin-wght-normal.woff2 brand/newsreader-latin-standard-normal.woff2
brand/newsreader-latin-standard-italic.woff2
"""
TRIBEL = """
app.js ui.js login.js workspace.js setup.js people.js tasks.js reports.js messages.js
admin.js offers.js design-v7.css operations.css studio-v7.css calendar-v7.css care-v7.css
home.js routine.css month.js guide.js guide.css service-sheet.js setup-lines.js
"""
TYPES = {
    ".html": "text/html",
    ".js": "text/javascript",
    ".css": "text/css",
    ".woff2": "font/woff2",
    ".png": "image/png",
    ".txt": "text/plain",
    ".webmanifest": "application/manifest+json",
}


@lru_cache(maxsize=1)
def bundle():
    base = Path(__file__).resolve().parents[3] / "preview"
    app = base / "tribel"
    shared = base / "pilot"
    files = {name: (shared / name).read_bytes() for name in SHARED.split()}
    files.update({name: (app / name).read_bytes() for name in TRIBEL.split()})
    templates = {
        name: (app / file).read_bytes()
        for name, file in {
            "/": "index.html",
            "/sw.js": "sw.js",
            "/manifest.webmanifest": "manifest.webmanifest",
            "/entrar/google": "google.html",
            "/offline": "offline.html",
        }.items()
    }
    digest = hashlib.sha256()
    for name, content in sorted({**files, **templates}.items()):
        digest.update(name.encode())
        digest.update(hashlib.sha256(content).digest())
    version = digest.hexdigest()[:24]
    prefix = "/assets/" + version + "/"
    assets = {prefix + name: body for name, body in files.items()}
    manifest = json.dumps(
        sorted(p for p in assets if not p.endswith(".txt")) + ["/offline"]
    ).encode()
    direct = {
        path: body.replace(b"__BUILD__", version.encode()).replace(b"__ASSETS__", manifest)
        for path, body in templates.items()
    }
    return version, assets, direct


def install(app):
    version, assets, direct = bundle()

    @app.api_route("/assets/{build}/{name:path}", methods=["GET", "HEAD"])
    def resource(build: str, name: str):
        content = assets.get("/assets/" + build + "/" + name)
        if build != version or content is None:
            raise HTTPException(404, "Arquivo indisponível.")
        return Response(
            content,
            media_type=TYPES[Path(name).suffix],
            headers={"Cache-Control": "public, max-age=31536000, immutable"},
        )

    def page(path):
        def get():
            return Response(
                direct[path],
                media_type=TYPES[Path(path).suffix or ".html"],
                headers={"X-Tribel-Build": version},
            )

        app.add_api_route(path, get, methods=["GET", "HEAD"])

    for path in direct:
        page(path)
