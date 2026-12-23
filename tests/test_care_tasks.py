"""The same authorization, queue and calendar as the Mac reception."""

import os
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from uuid import uuid4

import pytest
from test_agenda_pg import CLIENT, MANAGER, OTHER, PRO, READER, client, login, post
from test_agenda_pg import company as isolated_company

pytest.importorskip("psycopg")
company = isolated_company
pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="local PG only")


def test_team_queue_and_recovery(company):
    root, pwd, staff, day, key = company
    with client(root) as c:
        login(c, MANAGER, pwd)
        cid = post(c, "customer", **CLIENT)["result"]["id"]

        def queue():
            data = c.get("/api/state").json()
            assert data["counts"]["pending"] == data["queue"]["count"]
            return data["queue"]

        def change(op, **kw):
            cmd = dict(op=op, key=uuid4().hex, **kw)
            result = c.post("/api/tasks", json=cmd)
            assert result.status_code == 200, result.text[:160]
            assert c.post("/api/tasks", json=cmd).status_code == 200
            return cmd

        today = queue()["today"]
        change("create", customer=cid, reason="Avaliar mechas", due=today)
        change("create", customer=cid, reason="Conferir com Bia", due=today, urgent=True)
        q = queue()
        assert q["count"] == 1 and len(q["items"]) == 2
        urgent, other = q["items"]
        assert urgent["urgent"] and not other["urgent"]

        def claim(owner):
            return c.post(
                "/api/tasks",
                json=dict(op="assign", id=urgent["id"], version=1, key=uuid4().hex, owner=owner),
            ).status_code

        with ThreadPoolExecutor(2) as pool:
            assert sorted(pool.map(claim, ["Recepção", "Gerência"])) == [200, 409]
        change("later", id=urgent["id"], version=2, due=day)
        command = change("done", id=other["id"], version=1)
        assert queue()["count"] == 0
        assert c.post("/api/tasks", json=dict(command, id=urgent["id"])).status_code == 409
        for email in (READER, PRO):
            login(c, email, pwd)
            assert "queue" not in c.get("/api/state").json()
            assert c.post("/api/tasks", json=command).status_code == 403
        login(c, OTHER, pwd)
        post(c, "customer", **CLIENT)
        assert not queue()["items"]
        assert c.post("/api/tasks", json=command).status_code == 409
    with client(root) as c:
        login(c, MANAGER, pwd)
        rows = c.get("/api/state").json()["queue"]["items"]
        assert len(rows) == 2 and sorted(len(r["history"]) for r in rows) == [2, 3]
        assert {r["status"] for r in rows} == {"open", "done"}


def test_lead_appointment_and_photo(company):
    from rj_studio_ai.livia_pg import assist

    root, pwd, staff, day, key = company
    with client(root) as c:
        login(c, MANAGER, pwd)
        store = c.app.state.pumps[key].store
        ref = assist.seed(store, "[Foto] Dá para clarear?", since=18)

        def queue():
            return c.get("/api/state").json()["queue"]

        (row,) = queue()["items"]
        assert row["kind"] == "photo" and queue()["items"] == [row]
        cid = post(c, "customer", **CLIENT)["result"]["id"]
        today = (date.fromisoformat(day) - timedelta(days=1)).isoformat()
        lead = dict(op="lead", customer=cid, stage="quoted", service="cut", key=uuid4().hex)
        c.post("/api/crm", json=lead).raise_for_status()
        assert queue()["items"] == [row]
        item = next(p for p in queue()["crm"]["customers"] if p["id"] == cid)["leads"][0]
        c.post(
            "/api/crm",
            json=dict(
                lead, id=item["id"], version=1, action="Conferir corte", due=today, key=uuid4().hex
            ),
        ).raise_for_status()
        assert queue()["count"] == 2
        post(
            c,
            "visit",
            customer=cid,
            day=day,
            items=[dict(service="cut", start=600, staff=staff[0])],
        )
        assert queue()["count"] == 1
        assert queue()["items"][-1]["status"] == "cancelled"
        chat = next(chat for chat in c.get("/api/state").json()["chats"] if chat["id"] == ref)
        assert not chat["suggestion"]
        for action in ("take", "resolve"):
            result = c.post(
                "/api/action",
                json=dict(action=action, id=ref, operation=uuid4().hex, review=chat["review"]),
            )
            assert result.status_code == 200, result.text[:120]
            chat = result.json()["chats"][0]
        assert chat["control"] == "human" and queue()["count"] == 0
