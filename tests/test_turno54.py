"""Private shift rehearsal. Two disposable installations, no channel and no external calls."""

import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Barrier
from uuid import uuid4

import pytest

pytest.importorskip("psycopg")
import psycopg
from fastapi import HTTPException
from test_agenda_pg import CLIENT, MANAGER, PRO, appointment, get, item, login, post
from test_agenda_team53 import DESK, grant, panel, register, setup
from test_agenda_team53 import fresh as disposable

from checks.livia.transition53 import Entry, Trial, by_staff
from rj_studio_ai.livia_pg import agenda, assist, cluster

fresh = disposable
pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="disposable PG only")


def together(*actions):
    start = Barrier(len(actions))

    def run(action):
        start.wait(timeout=10)
        return action()

    with ThreadPoolExecutor(len(actions)) as pool:
        return list(pool.map(run, actions))


def test_last_slot_lost_ack_restart_and_revoked_replay(fresh):
    root = fresh("shift")
    with panel(root) as c:
        _, key, users = register(c, root)
        hair, nails, day = setup(c, users)
        actors = [MANAGER, DESK]
        sessions = [login(c, email, users[email]) for email in actors]
        commands = [
            dict(
                op="visit",
                key=uuid4().hex,
                day=day,
                customer=dict(CLIENT, name=name),
                items=[item(hair, 810), item(nails, 855, "nail")],
            )
            for name in ("Sofia", "Marina")
        ]

        def compete(i):
            return c.post("/api/agenda", headers=sessions[i], json=commands[i]).status_code

        # Neither client keeps the returned receipt. Reissue both requests on a new process.
        codes = together(lambda: compete(0), lambda: compete(1))
        assert sorted(codes) == [200, 409]
        winner = codes.index(200)
        store = c.app.state.pumps[key].store
        with store._connect() as db:
            assert db.execute(
                "SELECT count(*) FROM agenda_receipts WHERE operation IN (?,?)",
                tuple(cmd["key"] for cmd in commands),
            ).fetchone() == (1,)

    with panel(root) as c:
        assert all(c.get("/api/agenda", headers=h).status_code == 401 for h in sessions)
        sessions = [login(c, email, users[email]) for email in actors]
        assert together(lambda: compete(0), lambda: compete(1)) == codes
        initial = get(c)
        assert len(initial["customers"]) == 1
        (visit,) = initial["visits"]
        assert visit["history"][0]["actor"] == actors[winner]
        assert visit["version"] == 1 and visit["end"] == 885
        # An independent appointment took the intended new slot.
        post(c, "visit", day=day, **appointment(hair, 930, dict(CLIENT, name="Tina")))
        changes = dict(
            key=uuid4().hex,
            id=visit["id"],
            version=1,
            day=day,
            customer=visit["customer"],
            items=[item(hair, 930), item(nails, 975, "nail")],
        )
        assert post(c, "visit", 409, **changes)["detail"]["alternatives"]
        assert get(c)["visits"][0] == visit
        changes["items"] = [item(hair, 990), item(nails, 1035, "nail")]
        moved = post(c, "visit", **changes)["visits"][0]
        assert moved["version"] == 2 and moved["start"] == 990
        professional = login(c, PRO, users[PRO])
        (visible,) = get(c)["visits"]
        assert visible["partial"] and visible["start"] == 1035
        assert visible["items"] == [moved["items"][1]] and not visible["history"]
        assert c.get("/api/crm").status_code == 403
        # The former right to both columns cannot be regained by replaying an old receipt.
        c.headers.update(sessions[0])
        grant(c, DESK, [nails], version=1)
        assert (
            c.post("/api/agenda", headers=sessions[1], json=dict(op="visit", **changes)).status_code
            == 403
        )
        grant(c, PRO, [], version=1)
        assert c.get("/api/agenda", headers=professional).json()["visits"] == []
        post(c, "status", id=moved["id"], version=2, status="cancelled")
        post(c, "block", staff=nails, day=day, start=1035, end=1065, reason="Pausa")
        final = get(c)
    with panel(root) as c:
        login(c, MANAGER, users[MANAGER])
        reloaded = get(c)
        for group in ("visits", "customers", "grants", "blocks", "blockHistory", "revision"):
            assert reloaded[group] == final[group]
        assert reloaded["visits"][0]["status"] == "cancelled"
        assert len(reloaded["visits"][0]["history"]) == 3


def test_rehearsed_second_read_namesakes_removed_stage_and_rollback(fresh):
    root = fresh("return")
    with panel(root) as c:
        _, key, users = register(c, root)
        hair, nails, day = setup(c, users)
        first, second = [post(c, "customer", **CLIENT)["result"]["id"] for _ in range(2)]
        assert first != second
        trial = Trial(c, c.app.state.pumps[key].store)
        cut = (hair, "cut", 480, 525, 9500)
        paint = (nails, "nail", 525, 555, 4000)
        a = Entry(day, first, (cut, paint), "booked", "Conferir sinal")
        b = Entry(day, second, ((hair, "cut", 600, 645, 9500),), "booked", "")
        baseline = {"a": a, "b": b}
        for duplicate in [("a", b), ("c", a)]:
            with pytest.raises(ValueError, match="duplicata"):
                trial.change([*baseline.items(), duplicate])
        trial.change(baseline.items())
        trial.load(baseline)
        trial.keys.clear()
        trial.load(baseline)
        assert trial.snapshot() == baseline
        reviewed = {"a": replace(a, stages=(cut,)), "b": replace(b, status="cancelled")}
        trial.change(reviewed.items())
        trial.freeze()
        with pytest.raises(ValueError, match="Diferenças"):
            trial.release("internal")
        trial.load(baseline)
        trial.load(baseline)
        assert trial.snapshot() == reviewed
        # Equal totals conceal a transposition of two indistinguishable display names.
        trial.source = {
            "a": replace(reviewed["a"], customer=second),
            "b": replace(reviewed["b"], customer=first),
        }
        assert by_staff(trial.source) == by_staff(trial.snapshot())
        with pytest.raises(ValueError, match="Diferenças"):
            trial.release("internal")
        trial.source = reviewed
        trial.release("internal")
        # A new reservation uses the stage that the first guest relinquished.
        after = replace(a, customer=second, stages=(paint,), note="Novo compromisso")
        trial.write(uuid4().hex, **after.command())
        trial.freeze()
        with pytest.raises(PermissionError, match="desatualizada"):
            trial.return_changes(reviewed)
        with pytest.raises(ValueError, match="Diferenças"):
            trial.release("source")
        current = trial.snapshot()
        assert trial.return_changes(current) == 1
        assert trial.return_changes(current) == 0
        trial.release("source")
        assert trial.source == current and after in current.values()
        assert current["b"].status == "cancelled" and len(current) == 3
        post(c, "visit", 409, day=day, **appointment(hair, 900))


def test_two_roots_competing_in_parallel_are_disjoint(fresh):
    team, lab = fresh("team"), fresh("lab")
    with panel(team) as c, panel(lab, capture=True) as other:
        _, key, users = register(c, team)
        _, lab_key, lab_users = register(other, lab)
        hair, _, day = setup(c, users)
        fake, _, _ = setup(other, lab_users)
        production = c.app.state.pumps[key].store
        isolated = other.app.state.pumps[lab_key].store
        assert production.manual_only and not production.local_capture
        assert isolated.local_capture and not isolated.manual_only
        assert (
            c.get(
                "/api/agenda", headers={"Authorization": other.headers["Authorization"]}
            ).status_code
            == 401
        )
        # Exercise the database grants with PG's native permission catalog in both directions.
        for source, name, target, foreign in [(team, key, lab, lab_key), (lab, lab_key, team, key)]:
            for account in ("control", name):
                with psycopg.connect(cluster.dsn_for(source, account)) as db:
                    for database in ("control", foreign):
                        assert db.execute(
                            "SELECT has_database_privilege(%s,'CONNECT')",
                            (cluster.credentials(target, database)[0],),
                        ).fetchone() == (False,)
        ref = assist.seed(isolated, "Agendar")
        customer = post(other, "customer", conversation=ref, **dict(CLIENT, name="Ensaio"))[
            "result"
        ]["id"]
        request = dict(
            op="visit",
            key=uuid4().hex,
            day=day,
            conversation=ref,
            **appointment(fake, 900, customer),
        )
        with pytest.raises(HTTPException) as denied:
            agenda.execute(production, None, request, ai=True)
        assert denied.value.status_code == 403
        login(c, DESK, users[DESK])
        queue = c.get("/api/state").json()["queue"]["items"]
        team_result, ai_result = together(
            lambda: post(c, "visit", day=day, **appointment(hair, 900)),
            lambda: agenda.execute(isolated, None, request, ai=True),
        )
        team_id, fake_id = team_result["result"]["id"], ai_result["result"]["id"]
        assert team_id != fake_id
        assert [v["id"] for v in get(c)["visits"]] == [team_id]
        assert [v["id"] for v in get(other)["visits"]] == [fake_id]
        assert "Ensaio" not in str(c.get("/api/crm").json())
        assert c.get("/api/state").json()["queue"]["items"] == queue
        assert [p["name"] for p in get(c)["customers"]] == [CLIENT["name"]]
    with panel(team) as c:
        login(c, DESK, users[DESK])
        assert [v["id"] for v in get(c)["visits"]] == [team_id]
        assert len(post(c, "visit", day=day, **appointment(hair, 990))["visits"]) == 2


def test_conditional_poll_still_checks_identity_and_permissions(fresh, monkeypatch):
    from datetime import datetime

    class Frozen(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 5, 4, 8, 20, tzinfo=tz)

    # Keep the wall-clock minute fixed so the conditional GET is deterministic.
    monkeypatch.setattr(agenda, "datetime", Frozen)
    root = fresh("conditional")
    with panel(root) as c:
        admin, _, users = register(c, root)
        hair, nails, day = setup(c, users)
        manager = c.headers["Authorization"]
        session = login(c, DESK, users[DESK])

        def read(headers, tag=None):
            if tag:
                headers = {**headers, "If-None-Match": tag}
            return c.get("/api/agenda", headers=headers)

        first = read(session)
        tag = first.headers["etag"]
        assert first.headers["cache-control"] == "no-store"
        unchanged = read(session, tag)
        assert unchanged.status_code == 304 and unchanged.content == b""
        assert unchanged.headers["etag"] == tag
        assert unchanged.headers["cache-control"] == "no-store"
        assert read({"Authorization": "Bearer " + "x" * 43}, tag).status_code == 401
        post(c, "visit", day=day, **appointment(hair, 960))
        booked = read(session, tag)
        assert booked.status_code == 200 and len(booked.json()["visits"]) == 1
        assert booked.headers["etag"] != tag
        c.headers["Authorization"] = manager
        grant(c, DESK, [nails], version=1)
        reduced = read(session, booked.headers["etag"])
        assert reduced.status_code == 200 and reduced.json()["visits"] == []
        assert reduced.headers["etag"] != booked.headers["etag"]
        c.headers.update(admin)
        directory = c.get("/api/admin").json()["users"]
        account = next(row for row in directory if row["email"] == DESK)
        c.post("/api/admin/user", json=dict(account, active=False)).raise_for_status()
        assert read(session, reduced.headers["etag"]).status_code == 401
