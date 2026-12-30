"""One staff-owned workspace across disconnect, model-tool turns and a human correction."""

import os
import secrets

import pytest

pytest.importorskip("psycopg")
from test_agenda52 import SERVICES, request, setup, tomorrow, trace
from test_agenda_chat import Reception
from test_agenda_interruption53 import INTRO, NAME, YES, Pair, accepted, count, one, tasks
from test_agenda_pg import PRO, login, post
from test_agenda_team53 import DESK, grant, panel
from test_agenda_team53 import fresh as isolated
from test_luna_review52 import reading, vote

from rj_studio_ai.livia_pg.agenda import clock

fresh = isolated
pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="isolated PG only")
MANAGER = "recepcao@local.test"
TOOL_TURN = ["reading52", "audit52", "answer52", "audit52"]


def staff_access(c, key, root, credentials):
    login(c, *(root / "admin.txt").read_text().splitlines())
    for email in [DESK, PRO]:
        c.post(
            "/api/admin/user",
            json=dict(
                email=email, password=credentials[email], company=key, role="operator", active=True
            ),
        ).raise_for_status()
    login(c, MANAGER, credentials[MANAGER])
    staff = {s["name"]: s["id"] for s in c.get("/api/agenda").json()["staff"]}
    grant(c, DESK, list(staff.values()))
    grant(c, PRO, [staff["Helena Lima"]])
    return staff["Oriana Melo"]


def same_card(d, ref, visit):
    (person,) = d.client.get("/api/crm").json()["customers"]
    assert person["conversation"] == ref and person["name"] == NAME
    assert person["id"] == visit["customer"] and not person["provisional"]
    assert sorted((lead["service"], lead["stage"], lead["visit"]) for lead in person["leads"]) == [
        (service, "booked", visit["id"]) for service in SERVICES
    ]
    assert d.state()["queue"]["crm"]["customers"] == [person]


@pytest.mark.parametrize("until,moved", [(900, 960), (877, 978)])
def test_shared_book_with_staff_and_programmed_pair(fresh, monkeypatch, until, moved):
    root = fresh("team")
    users = {email: secrets.token_urlsafe(24) for email in (MANAGER, DESK, PRO)}
    with panel(root) as c:
        d = setup(c, root, users[MANAGER])
        (key,) = c.app.state.pumps
        database = count(d, "SELECT current_database()")
        assert d.store.manual_only and not d.store.running and not d.store.agenda_demo
        staff = staff_access(c, key, root, users)
        login(c, DESK, users[DESK])
        day = tomorrow(d)
        block = post(
            c, "block", staff=staff, day=day, start=840, end=until, reason="Acerto de material"
        )["result"]["id"]
        assert not d.agenda()["visits"] and not d.store.used
        assert d.state()["team"] and not d.state()["capture"]

    pair = Pair(monkeypatch)
    with panel(root, capture=True) as c:
        d = Reception(c)
        d.store = c.app.state.pumps[key].store
        assert count(d, "SELECT current_database()") == database
        manager = login(c, MANAGER, users[MANAGER])
        assert d.state()["capture"] and not d.store.agenda_demo
        assert d.agenda()["blocks"][0]["id"] == block
        text = "Quero pedicure e manicure amanhã às duas da tarde. Se precisar pode ser depois."
        pair.plan = reading(
            agenda=request("slots", day=day, start="14:00", earliest="14:00"),
        )
        pair.reply = f"Nesse horário não consigo. Pode ser às {clock(until)} com a Oriana?"
        pair.override[4] = vote("result", claims=[("availability", "result")])
        ref, delivered = d.send(text)
        assert delivered == pair.reply
        row, state, *_ = trace(d)[-1]
        proof = row["evidence"]["agenda_proof"]
        assert proof["kind"] == "options" and not proof["exact"]
        assert all(
            o["day"] == day and o["stages"][0]["at"] >= clock(until) for o in proof["options"]
        )
        first = proof["options"][0]
        assert first["stages"][0]["at"] == clock(until)
        assert first["finish"] == clock(until + 75)
        assert state["shown"] == [first["id"]] and not d.agenda()["visits"]
        assert accepted(d) == [(delivered,)]
        (card,) = c.get("/api/crm").json()["customers"]
        assert card["conversation"] == ref
        assert sorted(lead["service"] for lead in card["leads"]) == SERVICES
        assert not any(lead["visit"] for lead in card["leads"])
        assert [s for s, *_ in pair.calls] == TOOL_TURN

        pair.calls.clear()
        pair.plan = reading(
            agenda=request("book", services=[], consent=YES, offer=first["id"]), events=[INTRO]
        )
        pair.reply = f"Reservei as duas para amanhã às {clock(until)} com a Oriana."
        pair.override[4] = vote("result", claims=[("operation", "result")])
        assert d.send(YES, ref) == (ref, pair.reply)
        assert [s for s, *_ in pair.calls] == TOOL_TURN
        assert pair.calls[0][1]["agenda"]["offers"] == [first]
        saved = one(d)
        assert saved["version"] == 1 and saved["status"] == "confirmed"
        assert saved["history"][0]["actor"] == "Lívia"
        assert saved["day"] == day and saved["end"] == until + 75
        assert [i["start"] for i in saved["items"]] == [until, until + 45]
        assert all(i["staff"] == staff for i in saved["items"])
        assert sum(i["cents"] for i in saved["items"]) == 7500
        proof = trace(d)[-1][0]["evidence"]["agenda_proof"]
        assert proof["saved"] == dict(id=saved["id"], version=1)
        assert not tasks(d)
        assert accepted(d) == [(delivered,), (pair.reply,)]

        login(c, DESK, users[DESK])
        assert one(d) == saved
        same_card(d, ref, saved)
        post(
            c,
            "visit",
            id=saved["id"],
            version=1,
            day=day,
            customer=saved["customer"],
            status="confirmed",
            items=[
                dict(start=i["start"] - until + moved, staff=staff, service=i["service"])
                for i in saved["items"]
            ],
        )
        changed = one(d)
        assert changed["id"] == saved["id"] and changed["version"] == 2
        assert changed["history"][0]["actor"] == DESK
        assert changed["start"] == moved and changed["end"] == moved + 75
        same_card(d, ref, changed)
        c.headers.update(manager)
        pair.calls.clear()
        pair.plan = reading(agenda=request("list", services=[]))
        pair.reply = f"As duas estão marcadas para amanhã às {clock(moved)} com a Oriana."
        pair.override[4] = vote("result", claims=[("fact", "result")])
        assert d.send("A recepção mudou. Me confirma como ficou?", ref) == (ref, pair.reply)
        assert [s for s, *_ in pair.calls] == TOOL_TURN
        current = pair.calls[0][1]["agenda"]
        assert not current.get("last_operation") and not current["offers"]
        (found,) = current["visits"]
        assert found["day"] == day and [s["at"] for s in found["stages"]] == [
            clock(moved),
            clock(moved + 45),
        ]
        assert pair.calls[1][1]["result"]["visits"] == [found]
        assert accepted(d)[-1] == (pair.reply,) and len(accepted(d)) == 3
        assert one(d) == changed and not tasks(d)
        assert all(row["status"] == "approved" for row, *_ in trace(d))
        assert count(
            d, "SELECT count(*) FROM agenda_receipts WHERE result->>'id'=?", (saved["id"],)
        ) == [(2,)]
        inspection = d.post("inspection", conversation=ref)
        (checked,) = inspection["visits"]
        assert (checked["id"], checked["version"], checked["start"]) == (saved["id"], 2, moved)
        assert [(turn["reply"],) for turn in inspection["turns"]] == accepted(d)
        assert not inspection["calls"] and inspection["model"] is None
        used = d.store.used
        assert used == 12

    with panel(root) as c:
        d = Reception(c)
        d.store = c.app.state.pumps[key].store
        assert count(d, "SELECT current_database()") == database
        assert d.store.manual_only and not d.store.running and d.store.used == used
        assert c.get("/api/state", headers=manager).status_code == 401
        login(c, DESK, users[DESK])
        assert one(d) == changed and len(accepted(d)) == 3
        same_card(d, ref, changed)
        assert d.agenda()["blocks"][0]["id"] == block
        login(c, PRO, users[PRO])
        assert not d.agenda()["visits"] and not d.agenda()["blocks"]
        assert not d.agenda()["customers"] and c.get("/api/crm").status_code == 403
