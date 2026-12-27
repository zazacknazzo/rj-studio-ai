"""Moving an urgent task onto today's queue keeps its identity and audit trail."""

import os
from datetime import date, timedelta
from uuid import uuid4

import pytest
from test_agenda_pg import CLIENT, MANAGER, client, login, post
from test_agenda_pg import company as isolated_company

pytest.importorskip("psycopg")
company = isolated_company
pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="local PG only")


def test_move_future_urgent_task_to_today(company):
    root, pwd, _, _, _ = company
    with client(root) as c:
        login(c, MANAGER, pwd)
        cid = post(c, "customer", **CLIENT)["result"]["id"]

        def queue():
            return c.get("/api/state").json()["queue"]

        today = date.fromisoformat(queue()["today"])
        tomorrow = (today + timedelta(days=1)).isoformat()
        yesterday = (today - timedelta(days=1)).isoformat()
        cmd = dict(
            op="create",
            reason="Separar ficha",
            customer=cid,
            due=tomorrow,
            urgent=True,
            owner="Gerência",
            key=uuid4().hex,
        )
        c.post("/api/tasks", json=cmd).raise_for_status()
        first = queue()
        assert first["count"] == 0
        (item,) = first["items"]
        cmd = dict(op="later", id=item["id"], version=item["version"], key=uuid4().hex)
        assert c.post("/api/tasks", json=dict(cmd, due=yesterday)).status_code == 422
        cmd["due"] = today.isoformat()
        for _ in range(2):
            c.post("/api/tasks", json=cmd).raise_for_status()
        current = queue()
        assert current["count"] == 1
        (moved,) = current["items"]
        assert moved["urgent"] and moved["owner"] == "Gerência"
        assert moved["id"] == item["id"] and moved["due"] == today.isoformat()
        assert moved["version"] == item["version"] + 1
        assert moved["history"][:-1] == item["history"]
        assert moved["history"][-1]["event"] == "Antecipada para " + today.strftime("%d/%m/%Y")
        cmd = dict(op="done", id=moved["id"], version=moved["version"], key=uuid4().hex)
        for _ in range(2):
            c.post("/api/tasks", json=cmd).raise_for_status()
        final = queue()
        assert final["count"] == 0
        (closed,) = final["items"]
        assert closed["status"] == "done"
        assert closed["history"][:-1] == moved["history"]
