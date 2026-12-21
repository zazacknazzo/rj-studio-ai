"""Panel contracts on disposable PostgreSQL. The gateway never starts."""

import os
import secrets
from threading import RLock
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

pytest.importorskip("psycopg")
pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="local PG only")


@pytest.fixture
def panel(tmp_path):
    from psycopg import sql

    from rj_studio_ai.livia_pg.cluster import credentials, owner

    yield tmp_path
    # Only the roles provisioned in this test's own private directories.
    with owner() as db:
        for folder in (tmp_path / "accounts", tmp_path / "channels"):
            for entry in folder.glob("db-*"):
                name, _ = credentials(folder, entry.name[3:])
                ident = sql.Identifier(name)
                db.execute(sql.SQL("DROP DATABASE {}").format(ident))
                db.execute(sql.SQL("DROP ROLE {}").format(ident))


def check_entry_points(client, mode):
    context = client.get("/api/context")
    assert context.status_code == 200
    assert context.json() == {"mode": mode}
    assert context.headers["cache-control"] == "no-store"
    assert client.get("/api/context?mode=live").status_code == 403
    assert client.get("/api/context", headers={"Origin": "https://other.test"}).status_code == 403
    assert client.get("/api/state").status_code == 401
    assert client.get("/api/config").status_code == 401
    assert client.post("/api/inbox", json={}).status_code == 401
    private = secrets.token_urlsafe(18)
    invalid = client.post("/api/login", json={"email": "invalid", "password": private})
    assert invalid.status_code == 422 and private not in invalid.text
    for path in (
        "/",
        "/inbox.html",
        "/app.js",
        "/ui.js",
        "/inbox.js",
        "/style.css",
        "/inbox.css",
        "/design.css",
        "/s1/style.css",
    ):
        asset = client.get(path)
        assert asset.status_code == 200
        assert asset.headers["cache-control"] == "no-store"
        if path in ("/", "/inbox.html"):
            assert "default-src 'self'" in asset.text and "design.css" in asset.text


def test_rehearsal_preserves_scope_and_configuration(panel):
    from inbox_lab import attach, login, setup
    from inbox_rehearsal import Rehearsal

    from rj_studio_ai.livia_pg.app import ORIGIN, create_app

    lab = Rehearsal()
    lab.panel = True
    root = panel / "accounts"
    password = secrets.token_urlsafe(25)
    app = create_app(root, rehearsal=lab)
    with TestClient(app, base_url=ORIGIN, headers={"origin": ORIGIN}) as client:
        check_entry_points(client, "demo")
        setup(client, root, password)
        assert client.get("/api/state").status_code == 403
        with attach(app, panel / "channels") as channels:
            lab.prepare(channels["Aurora"])
            login(client, "operator@aurora.test", password)
            state = client.get("/api/state").json()
            assert state["company"] == "Aurora" and state["rehearsal"]
            assert not state["operational"] and "real" not in state
            queue = client.post("/api/inbox", json={"view": "queue"}).json()
            assert queue["lab"] and queue["panel"]
            assert queue["pending"] == queue["total"] == 6
            waiting = [item["since"] for item in queue["items"]]
            assert waiting == sorted(waiting)
            assert client.post("/api/real/inbox/reply", json={}).status_code == 405
            assert client.post("/api/real/resume", json={}).status_code == 409

            version = client.get("/api/config").json()
            draft = version["draft"]
            draft["personality"].update(
                tone="acolhedor", response_mode="llm", price_style="conversational"
            )
            draft["items"] = [
                dict(category="service", topic="Visita", statement="Em domicílio."),
                dict(category="price", topic="Visita", statement="R$ 45,00 na região central."),
            ]
            payload = dict(revision=version["revision"], action="save", document=draft)
            saved = client.post("/api/config", json=payload).json()
            assert saved["draft"] == draft and saved["active"] == version["active"]
            assert client.post("/api/config", json=payload).status_code == 409
            publish = dict(payload, revision=saved["revision"], action="publish")
            published = client.post("/api/config", json=publish).json()
            assert published["versions"][-1]["document"] == draft
            limit = dict(revision=state["budget"]["revision"], brl=18)
            assert client.post("/api/budget", json=limit).json()["budget"]["brl"] == 18

            login(client, "reader@aurora.test", password)
            assert not client.get("/api/state").json()["writable"]
            assert client.post("/api/config", json=payload).status_code == 403
            assert client.post("/api/budget", json=limit).status_code == 403
            login(client, "operator@norte.test", password)
            assert client.get("/api/config").json()["draft"]["items"] == []
            assert client.get("/api/state").json()["budget"]["brl"] is None
            query = {"conversation": queue["items"][0]["id"]}
            assert client.post("/api/inbox", json=query).status_code == 404


def test_operational_context_does_not_imply_availability(panel, monkeypatch):
    from inbox_lab import login, setup

    from rj_studio_ai.livia_pg import app

    root = panel / "accounts"
    password = secrets.token_urlsafe(25)
    original = app.serve_gateway
    monkeypatch.setattr(app, "serve_gateway", lambda folder, pumps: original(None, pumps))
    pilot = app.create_app(root, channels=panel / "offline")
    with TestClient(pilot, base_url=app.ORIGIN, headers={"origin": app.ORIGIN}) as client:
        check_entry_points(client, "live")
        setup(client, root, password)
        login(client, "operator@aurora.test", password)
        state = client.get("/api/state").json()
        assert state["operational"] and not state["rehearsal"] and "real" not in state
        assert not client.post("/api/inbox", json={}).json()["connected"]

        # A monthly reservation is neither a charge nor an indication of an active channel.
        company = next(
            p.store for p in pilot.state.pumps.values() if p.store.profile.name == "Aurora"
        )

        def overview(channel, *, include_messages):
            assert not include_messages
            return dict(active=False, paused=True)

        monkeypatch.setattr(app, "overview", overview)
        monthly = dict(
            period="2026-12",
            valid_until=1798848000000,
            reserved_microbrl=16_000_001,
            limit_microbrl=20_000_000,
            available=True,
            alert_percent=80,
            models_reserved=1,
        )
        journal = SimpleNamespace(
            lock=RLock(),
            refresh=lambda: None,
            monthly_budget_status=lambda: monthly,
            reserved_microusd=0,
            calls=0,
        )
        settings = SimpleNamespace(
            ycloud_operation_mode="continuous", installation_id=None, free_service_verified=True
        )
        store = SimpleNamespace(settings=settings, active=lambda: False)
        channel = SimpleNamespace(
            store=store, journal=journal, account_diagnostics={"account": None}
        )
        company.external_channel = SimpleNamespace(state=channel)
        try:
            real = client.get("/api/state").json()["real"]
            assert not real["active"]
            assert real["monthly"] == dict(
                period="2026-12",
                valid_until=1798848000000,
                reserved=16.000001,
                limit=20,
                available=True,
                alert=80,
            )
            monthly.update(reserved_microbrl=20_000_000, available=False, alert_percent=100)
            assert client.get("/api/state").json()["real"]["monthly"] == dict(
                period="2026-12",
                valid_until=1798848000000,
                reserved=20,
                limit=20,
                available=False,
                alert=100,
            )
        finally:
            company.external_channel = None
