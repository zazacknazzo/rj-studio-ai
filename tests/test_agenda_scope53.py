"""A front desk CRM grant must never widen the employee's agenda grant."""

import os
from datetime import date, timedelta

import pytest

pytest.importorskip("psycopg")
from test_agenda_pg import CLIENT, get, item, login, post
from test_agenda_team53 import DESK, grant, panel, register, setup
from test_agenda_team53 import fresh as fresh
from test_crm import read, write

from rj_studio_ai.knowledge_versions import canonical
from rj_studio_ai.livia_pg import memory

pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="local PostgreSQL only")


def test_revoke_partial_visit_hides_memory_and_shortcuts(fresh):  # noqa: F811
    root = fresh("scope")
    with panel(root) as c:
        _, key, users = register(c, root)
        hair, nails, day = setup(c, users)
        manager = c.headers["Authorization"]
        customer = post(c, "customer", **CLIENT)["result"]["id"]
        for service in ("cut", "nail"):
            write(c, "lead", customer=customer, service=service, stage="quoted", cents=5000)
        (visit,) = post(
            c,
            "visit",
            day=day,
            customer=customer,
            items=[item(hair, 780), item(nails, 825, "nail")],
        )["visits"]
        # Project a synthetic completed appointment, preserving the same links.
        visit.update(day=(date.today() - timedelta(days=3)).isoformat(), status="done")
        with c.app.state.pumps[key].store._connect() as db:
            db.execute(
                "UPDATE agenda_records SET body=?::jsonb WHERE kind='visits' AND id=?",
                (canonical(visit), visit["id"]),
            )
            uid = memory.seed(
                db, customer, "Evento", "Trança para cerimônia", visit=visit["id"], days_ago=3
            )
            memory.seed(db, customer, "Preferência", "Esmalte rosa", kind="preference")

        def search():
            response = c.post("/api/memory/search", json=dict(customer=customer, query="cerimônia"))
            response.raise_for_status()
            return response.json()["results"]

        def profile():
            response = c.get("/api/memory/" + customer)
            response.raise_for_status()
            return response.json()["memories"]

        def linked():
            return [lead["service"] for lead in read(c)["customers"][0]["leads"] if lead["visit"]]

        login(c, DESK, users[DESK])
        assert search()[0]["visit"]["services"] == ["Corte", "Unhas"]
        assert set(linked()) == {"cut", "nail"}
        c.headers["Authorization"] = manager
        grant(c, DESK, [nails], version=1)
        login(c, DESK, users[DESK])
        assert get(c)["visits"][0]["partial"]
        assert linked() == ["nail"]
        assert [m["value"] for m in profile()] == ["Esmalte rosa"]
        assert all(hit["id"] != uid for hit in search())
        assert (
            c.post(
                "/api/memory", json=dict(customer=customer, id=uid, version=1, action="delete")
            ).status_code
            == 403
        )
        c.headers["Authorization"] = manager
        grant(c, DESK, [], version=2)
        login(c, DESK, users[DESK])
        assert not linked() and not get(c)["visits"]
        assert visit["id"] not in str(c.get("/api/state").json()["queue"]["crm"])
        c.headers["Authorization"] = manager
        assert set(linked()) == {"cut", "nail"}
        assert search()[0]["id"] == uid
