"""Disposable PostgreSQL only. Verify membership before reads and across restarts."""

import os
import secrets
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

pytest.importorskip("psycopg")
pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="local PG only")


def test_inbox(tmp_path, monkeypatch):
    from inbox_lab import attach, login, setup

    from rj_studio_ai.livia_pg import app
    from rj_studio_ai.livia_pg.app import ORIGIN, create_app
    from rj_studio_ai.livia_pg.cluster import credentials, owner
    from rj_studio_ai.livia_pg.inbox import ReviewedSuggestion, suggestion

    root = tmp_path / "accounts"
    password = secrets.token_urlsafe(24)

    original = app.serve_gateway
    monkeypatch.setattr(app, "serve_gateway", lambda folder, pumps: original(None, pumps))

    def application():
        return TestClient(
            create_app(root, channels=tmp_path / "offline"),
            base_url=ORIGIN,
            headers={"origin": ORIGIN},
        )

    def read(code=200, **query):
        response = client.post("/api/inbox", json=query)
        assert response.status_code == code, response.status_code
        assert response.headers["cache-control"] == "no-store"
        return response.json()

    with application() as client:
        read(401)
        setup(client, root, password)
        read(403)
        login(client, "operator@aurora.test", password)
        # The normal gateway build must not install the synthetic command surface.
        for endpoint in ("control", "receipt"):
            route = "/api/inbox/" + endpoint
            assert all(getattr(r, "path", None) != route for r in client.app.routes)
            assert client.post(route, json={}).status_code == 405
        assert client.post("/api/inbox?q=private", json={}).status_code == 403
        cross = client.post("/api/inbox", json={}, headers={"origin": "https://other.test"})
        assert cross.status_code == 403
        invalid = client.post("/api/inbox", json={"search": "private" * 20})
        assert invalid.status_code == 422 and "private" not in invalid.text
        assert not read()["connected"]
        state = client.get("/api/state").json()
        assert state["operational"] and not state["chats"] and not state["canStart"]
        assert client.get("/inbox.html").status_code == 200
        with attach(client.app, tmp_path / "channels") as channels:
            a = channels["Aurora"].pg.gate.store
            a.external_channel = channels["Norte"]
            read(503)
            a.external_channel = channels["Aurora"]
            read(422, company="Norte")
            data = read()
            assert data["total"] == 36 and data["pending"] == 6
            assert read(cursor=data["cursor"])["unchanged"]
            more = read(cursor=data["cursor"], after=data["next"])
            assert len({r["id"] for r in data["items"] + more["items"]}) == 36
            assert read(view="queue")["total"] == 6
            assert read(view="clients")["total"] == 5
            assert read(view="technical")["total"] == 1
            assert read(view="paused")["total"] == 1
            assert read(view="auto")["total"] == 29
            assert read(search="0000")["total"] == 0
            assert read(search="Norte")["total"] == 0
            ref = data["items"][0]["id"]
            assert read(search="referência 1")["items"][0]["id"] == ref
            history = read(conversation=ref)
            assert {m["author"] for m in history["items"]} == {"Cliente", "Lívia", "Equipe"}
            assert len(read(conversation=ref, search="Referência 15 ")["items"]) == 1
            old = history
            ids = set()
            while True:
                ids.update(m["id"] for m in history["items"])
                if not history["next"]:
                    break
                history = read(conversation=ref, cursor=history["cursor"], after=history["next"])
            assert len(ids) == 120
            with ThreadPoolExecutor(4) as pool:
                list(pool.map(lambda n: channels["Aurora"].incoming(n % 2, "chegou"), range(8)))
            delta = read(
                conversation=ref,
                head=old["items"][0]["id"],
                fingerprint=old["fingerprint"],
                cursor=old["cursor"],
            )
            assert delta["delta"] and len(delta["items"]) == 4
            with channels["Aurora"]._connect() as db:
                db.execute(
                    "INSERT INTO messages(conversation_id,provider,direction,body,"
                    "created_at,recipient_address) SELECT conversation_id,'ycloud',"
                    "'inbound','retroativa','2020-01-01T01:10:00+00:00','test-sender' "
                    "FROM conversation_operation_ids WHERE opaque_id=?",
                    (ref,),
                )
            assert not read(
                conversation=ref,
                head=delta["items"][0]["id"],
                fingerprint=delta["fingerprint"],
                cursor=delta["cursor"],
            )["delta"]
            channels["Aurora"].journal.monthly_budget_status = lambda: dict(available=False)
            assert not read()["active"]
            assert read(view="auto")["total"] == 0
            read(409, cursor=data["cursor"], after=data["next"])
            assert read(cursor=data["cursor"])["cursor"] != data["cursor"]
            assert len(read(conversation=ref, search="chegou")["items"]) == 4
            login(client, "reader@aurora.test", password)
            assert not read()["operator"] and not read(conversation=ref)["suggestion"]
            assert client.post("/api/real/take", json={}).status_code == 403
            login(client, "operator@norte.test", password)
            read(404, conversation=ref)
            assert read(search="Aurora")["total"] == 0
            stale = client.headers["Authorization"]
    with application() as client, attach(client.app, tmp_path / "channels"):
        client.headers["Authorization"] = stale
        read(401)
        login(client, "operator@aurora.test", password)
        assert len(read(conversation=ref, search="chegou")["items"]) == 4
    from psycopg import sql

    with owner() as db:
        for folder in (root, tmp_path / "channels"):
            for entry in folder.glob("db-*"):
                role = sql.Identifier(credentials(folder, entry.name[3:])[0])
                db.execute(sql.SQL("DROP DATABASE {}").format(role))
                db.execute(sql.SQL("DROP ROLE {}").format(role))
    reason = "appointment_change_requested"
    safe = ReviewedSuggestion("rev", "approved", "Dado", "Texto")
    assert suggestion(safe, "rev", reason, False)
    assert not suggestion(safe, "old", reason, False)
    assert not suggestion(safe, "rev", "explicit_human_request", False)
    for veto in ("security_veto", "factual_veto", "unsupported"):
        assert not suggestion(
            ReviewedSuggestion("rev", veto, "Dado", "Texto"), "rev", reason, False
        )
