"""Synthetic ingress, true PG transactions and deliberate interruptions around both Lunas."""

import json
import os
import secrets
import time
from threading import Event
from uuid import uuid4

import pytest

pytest.importorskip("psycopg")
from test_agenda52 import SERVICES, event, request, setup, tomorrow, trace
from test_agenda_chat import Reception
from test_agenda_pg import client, post
from test_luna_review52 import reading, scripted_booking, vote

from rj_studio_ai.livia_pg.simulation import Simulator

pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="isolated PG only")

NAME = "Viviane Ramos"
YES = "Pode reservar as duas. Sou Viviane Ramos."
INTRO = event("introduction", YES, value=NAME)


def wait_for(fn):
    until = time.monotonic() + 28
    while time.monotonic() < until:
        if result := fn():
            return result
        time.sleep(0.1)
    pytest.fail(f"Timed out waiting for {fn}")


class Pair:
    """The test controls the moment of interception, never the contents of ingress."""

    def __init__(self, monkeypatch):
        self.calls = []
        self.first = Event()
        self.release = Event()
        self.override = {}
        self.stop = None
        self.plan = reading("Entendido.", agenda=None)
        self.reply = "Ficou marcado."
        self.before = {}

        def exchange(provider, req):
            provider.store.reserve()
            w = json.loads(req.content)
            stage = w["text"]["format"]["name"]
            data = json.loads(w["input"][0]["content"])
            self.calls.append((stage, data, w["input"][1:]))
            count = len(self.calls)
            ids = [item["id"] for item in data.get("result", {}).get("options", [])]
            candidate = {
                "reading52": self.plan,
                "audit52": vote("customer", *(["result"] if data.get("result") else [])),
                "answer52": dict(message=self.reply, shown=ids[:1]),
            }[stage]
            if count == self.stop:
                self.first.set()
                if not self.release.wait(40):
                    raise RuntimeError("Test did not release programmed model")
            if count in self.before:
                self.before[count]()
            response = self.override.get(count, candidate)
            decisions = w["text"]["format"]["schema"]["properties"].get("decisions")
            if decisions and "decisions" not in response:
                response = dict(
                    response,
                    decisions={
                        k: "end_interest"
                        if "end_interest" in decisions["properties"][k]["enum"]
                        else "customer_decision"
                        for k in decisions["required"]
                    },
                )
            return provider.response(json.dumps(scripted_booking(w, response)))

        monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
        monkeypatch.setattr(Simulator, "exchange", exchange)

    def offer(self, d):
        self.plan = reading(agenda=request("slots", day=tomorrow(d), start="14:00"))
        self.reply = "Consigo às 14h."
        ref, _ = d.send("Tem tempo pras duas amanhã às duas?")
        (choice,) = trace(d)[-1][1]["shown"]
        self.calls.clear()
        self.plan = reading(
            agenda=request("book", services=[], consent=YES, offer=choice), events=[INTRO]
        )
        self.reply = "Ficou marcado."
        return ref


def inject(d, text, ref=None):
    command = dict(
        action="customer",
        text=text,
        id=ref,
        operation=uuid4().hex,
        admission=d.state()["admission"],
    )
    return d.post("action", **command)["opened"], command


def count(d, query, params=()):
    with d.store._connect() as db:
        return db.execute(query, params).fetchall()


def accepted(d):
    return count(
        d,
        """SELECT o.body FROM messages o JOIN outbound_deliveries a
      ON a.outbound_message_id=o.id WHERE a.state='accepted' ORDER BY o.id""",
    )


def tasks(d):
    return [
        t
        for t in d.state()["queue"]["items"]
        if t["kind"] == "communication" and t["status"] == "open"
    ]


def one(d):
    (visit,) = d.agenda()["visits"]
    assert [i["service"] for i in visit["items"]] == SERVICES
    assert count(
        d, "SELECT count(*) FROM agenda_receipts WHERE operation LIKE 'agenda:%:visit'"
    ) == [(1,)]
    return visit


def test_veto_after_commit_and_restart(tmp_path, monkeypatch):
    pair = Pair(monkeypatch)
    root = tmp_path / "restart"
    password = secrets.token_urlsafe(24)
    with client(root) as c:
        d = setup(c, root, password)
        ref = pair.offer(d)
        pair.override[4] = vote("result", issue="Conclusão contradiz o recibo")
        _, command = inject(d, YES, ref)
        wait_for(lambda: len(trace(d)) == 2)
        row = trace(d)[-1][0]
        assert row["status"] == "review" and not row["final"]
        saved = one(d)
        assert len(accepted(d)) == 1
        (task,) = tasks(d)
        assert task["visit"] == saved["id"] and task["owner"] and "retida" in task["action"]
        assert c.post("/api/action", json=command).status_code == 409
        assert one(d) == saved
    with client(root) as c:
        d = Reception(c)
        d.login("recepcao@local.test", password)
        d.store = next(iter(c.app.state.pumps.values())).store
        assert one(d) == saved and tasks(d)[0]["id"] == task["id"]
        (chat,) = d.state()["chats"]
        assert chat["pending"]
        for expected in ("take", "resolve", "release"):
            (chat,) = d.state()["chats"]
            assert chat["action"] == expected
            d.post(
                "action",
                action=expected,
                id=ref,
                review=chat["review"],
                operation=uuid4().hex,
                confirmed=True,
            )
        pair.plan = reading("Os dois serviços constam para amanhã às 14h.", agenda=None)
        pair.override.clear()
        pair.override[2] = vote("agenda", claims=[("operation", "agenda")])
        pair.calls.clear()
        inject(d, "Chegou a marcar mesmo?", ref)
        wait_for(lambda: len(accepted(d)) == 2)
        assert one(d) == saved
        assert pair.calls[0][1]["agenda"]["visits"][0]["stages"][0]["at"] == "14:00"
        prior = pair.calls[0][1]["agenda"].get("last_operation")
        assert prior and prior["completed"] == "book" and not prior["delivery_confirmed"]


@pytest.mark.parametrize("stage", [1, 2])
def test_newer_message_wins_before_commit(tmp_path, monkeypatch, stage):
    pair = Pair(monkeypatch)
    root = tmp_path / "latest"
    with client(root) as c:
        d = setup(c, root)
        ref = pair.offer(d)
        pair.stop = stage
        try:
            inject(d, YES, ref)
            assert pair.first.wait(15)
            correction = "Pera! Só quero a segunda e não marca ainda."
            inject(d, correction, ref)
            pair.plan = reading("Vou aguardar.", agenda=None)
        finally:
            pair.release.set()
        wait_for(lambda: len(trace(d)) >= 3)
        assert not d.agenda()["visits"]
        assert [r[0]["status"] for r in trace(d)] == ["approved", "superseded", "approved"]
        assert len(accepted(d)) == 2
        last = next(t for k, _, t in reversed(pair.calls) if k == "reading52")
        assert [m["content"] for m in last[-2:]] == [YES, correction]


def test_three_fragments_and_supersession_before_delivery(tmp_path, monkeypatch):
    from datetime import UTC, datetime

    from rj_studio_ai.livia_local import pipeline

    pair = Pair(monkeypatch)
    root = tmp_path / "fragments"
    with client(root) as c:
        d = setup(c, root)
        fragments = ["Quero pé e mão", "amanhã", "às duas"]
        correction = "Corrigindo, somente pé."
        pair.plan = reading("Posso consultar as duas.", agenda=None)
        original = d.store.authorize_delivery_submission
        hit = []

        def last_moment(**args):
            if not hit:
                hit.append(True)
                pair.plan = reading("Só a pedicure, entendido.", agenda=None)
                pipeline.receive(
                    d.store,
                    pipeline.Command(
                        action="customer", operation=uuid4().hex, id=ref, text=correction
                    ),
                    datetime.now(UTC),
                )
            return original(**args)

        monkeypatch.setattr(d.store, "authorize_delivery_submission", last_moment)
        ref, _ = inject(d, fragments[0])
        for text in fragments[1:]:
            inject(d, text, ref)
        wait_for(lambda: len(accepted(d)) == 1)
        assert pair.calls[0][2][-1]["content"] == "\n".join(fragments)
        latest = next(t for k, _, t in reversed(pair.calls) if k == "reading52")
        assert [m["content"] for m in latest] == ["\n".join(fragments), correction]
        assert accepted(d) == [(pair.plan["message"],)]
        assert count(d, "SELECT state FROM outbound_deliveries ORDER BY id") == [
            ("cancelled",),
            ("accepted",),
        ]
        assert not d.agenda()["visits"]


def test_staff_blocks_during_audit(tmp_path, monkeypatch):
    pair = Pair(monkeypatch)
    root = tmp_path / "conflict"
    with client(root) as c:
        d = setup(c, root)
        ref = pair.offer(d)
        pair.stop = 2
        try:
            inject(d, YES, ref)
            assert pair.first.wait(15)
            staff = next(t["id"] for t in d.agenda()["staff"] if t["name"] == "Oriana Melo")
            post(c, "block", staff=staff, day=tomorrow(d), start=840, end=900, reason="Reunião")
            pair.reply = "Esse horário ficou indisponível. Quer outra opção?"
            pair.override[3] = dict(message=pair.reply, shown=[])
        finally:
            pair.release.set()
        wait_for(lambda: len(accepted(d)) == 2)
        assert not d.agenda()["visits"]
        proof = trace(d)[-1][0]["evidence"]["agenda_proof"]
        assert pair.calls[1][1]["agenda"]["offers"]
        for _, state, _ in pair.calls[2:]:
            assert state["result"]["conflict"]
            assert not state["agenda"]["offers"] and not state["agenda"]["last_shown"]
            assert not state["agenda"]["pending_name"]
        assert proof["conflict"] and all(o["stages"][0]["at"] != "14:00" for o in proof["options"])
        assert not count(d, "SELECT 1 FROM agenda_receipts WHERE operation LIKE 'agenda:%'")


def test_staff_moves_during_reaudit(tmp_path, monkeypatch):
    pair = Pair(monkeypatch)
    root = tmp_path / "move"
    with client(root) as c:
        d = setup(c, root)
        ref = pair.offer(d)
        pair.stop = 4
        try:
            inject(d, YES, ref)
            assert pair.first.wait(15)
            saved = one(d)
            items = [
                dict(start=i["start"] + 120, staff=i["staff"], service=i["service"])
                for i in saved["items"]
            ]
            post(
                c,
                "visit",
                id=saved["id"],
                version=saved["version"],
                day=saved["day"],
                customer=saved["customer"],
                items=items,
            )
        finally:
            pair.release.set()
        wait_for(lambda: len(trace(d)) >= 2)
        wait_for(
            lambda: (
                not count(
                    d, "SELECT 1 FROM outbound_deliveries WHERE state IN ('pending','sending')"
                )
            )
        )
        assert len(accepted(d)) == 1
        assert one(d)["start"] == 960
        assert "alterada" in tasks(d)[0]["action"]
        pair.plan = reading("Agora consta às 16h.", agenda=None)
        inject(d, "Como ficou?", ref)
        wait_for(lambda: len(accepted(d)) == 2)
        fresh = next(data["agenda"] for k, data, _ in reversed(pair.calls) if k == "reading52")
        assert fresh["visits"][0]["stages"][0]["at"] == "16:00" and not fresh.get("last_operation")


def crash_between_commit_and_reply(root, password):
    """Invoked only inside the dedicated child process. Skip all application cleanup."""
    pair = Pair(pytest.MonkeyPatch())
    with client(root) as c:
        d = setup(c, root, password)
        ref = pair.offer(d)

        def abort():
            # The service transaction must be complete and visible before narration.
            if count(
                d, "SELECT count(*) FROM agenda_dialog WHERE state->>'receipt' IS NOT NULL"
            ) == [(1,)]:
                os._exit(73)

        pair.before[3] = abort
        inject(d, YES, ref)
        time.sleep(30)


def test_process_loss_before_narration(tmp_path, monkeypatch):
    import subprocess
    import sys
    from pathlib import Path

    root = tmp_path / "crash"
    password = secrets.token_urlsafe(24)
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    script = """
import sys
from pathlib import Path
from test_agenda_interruption53 import crash_between_commit_and_reply
crash_between_commit_and_reply(Path(sys.argv[1]),sys.stdin.read())
"""
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join([str(Path(__file__).resolve().parent), *sys.path])
    result = subprocess.run(
        [sys.executable, "-c", script, str(root)], input=password, text=True, env=env, timeout=120
    )
    assert result.returncode == 73
    with client(root) as c:
        d = Reception(c)
        d.login("recepcao@local.test", password)
        d.store = next(iter(c.app.state.pumps.values())).store
        visit = one(d)
        assert len(accepted(d)) == 1
        (task,) = tasks(d)
        assert task["visit"] == visit["id"] and task["urgent"]
        assert count(d, "SELECT count(*) FROM private_turns") == [(1,)]


def test_unknown_capture_blocks_even_after_restart(tmp_path, monkeypatch):
    from rj_studio_ai.livia_local.company_store import CompanyCapture
    from rj_studio_ai.providers.base import OutboundOutcomeUnknown

    pair = Pair(monkeypatch)
    root = tmp_path / "unknown"
    password = secrets.token_urlsafe(24)
    attempts = []

    def interrupt(self, message, *, timeout_seconds):
        attempts.append(message.body)
        raise OutboundOutcomeUnknown("ambiguous_capture")

    with client(root) as c:
        d = setup(c, root, password)
        ref = pair.offer(d)
        monkeypatch.setattr(CompanyCapture, "send", interrupt)
        inject(d, YES, ref)
        wait_for(lambda: count(d, "SELECT id FROM outbound_deliveries WHERE state='unknown'"))
        saved = one(d)
        assert "incerto" in tasks(d)[0]["action"] and len(attempts) == 1
        assert len(accepted(d)) == 1
    with client(root) as c:
        d = Reception(c)
        d.login("recepcao@local.test", password)
        d.store = next(iter(c.app.state.pumps.values())).store
        assert not d.state()["chats"][0]["can_reply"]
        assert one(d) == saved and "incerto" in tasks(d)[0]["action"]
        assert len(accepted(d)) == len(attempts) == 1


def test_degradation_does_not_disable_staff(tmp_path, monkeypatch):
    import httpx

    pair = Pair(monkeypatch)
    root = tmp_path / "degraded"
    with client(root) as c:
        d = setup(c, root)

        def interrupt():
            raise httpx.ConnectError("synthetic_generation_error")

        pair.before[1] = interrupt
        inject(d, "Me dá uma informação?")
        wait_for(lambda: len(trace(d)) == 1)
        assert trace(d)[0][0]["status"] == "technical"
        staff = next(t["id"] for t in d.agenda()["staff"] if t["name"] == "Oriana Melo")
        day = tomorrow(d)

        def block(at):
            post(c, "block", staff=staff, day=day, start=at, end=at + 30, reason="Cobertura")

        block(600)
        d.store.pause(True, d.store.admission())
        inject(d, "Manhã")
        block(720)
        d.store.pause(False, d.store.admission())
        monkeypatch.setattr(
            d.store, "settings", d.store.settings.model_copy(update={"limit": d.store.used})
        )
        assert not d.store.available() and d.store.used == d.store.settings.limit
        inject(d, "Tarde")
        block(870)
        assert len(d.agenda()["blocks"]) == 3
        assert not accepted(d) and len(pair.calls) == 1


def test_accessory_write_cannot_destroy_receipt(tmp_path, monkeypatch):
    from rj_studio_ai.livia_pg import memory

    pair = Pair(monkeypatch)
    root = tmp_path / "accessory"
    with client(root) as c:
        d = setup(c, root)
        ref = pair.offer(d)
        consent = YES + " Prefiro lilás."
        pair.plan["agenda"]["consent"] = consent
        pair.plan["events"].append(dict(event("preference", consent, value="lilás"), field="tom"))
        pair.override[4] = vote("result", claims=[("operation", "result")])
        insert = memory._insert
        attempts = []

        def fail(db, *args, **kw):
            result = insert(db, *args, **kw)
            if kw["kind"] == "preference":
                attempts.append(True)
                db.execute("SELECT 'invalid'::integer")
            return result

        monkeypatch.setattr(memory, "_insert", fail)
        inject(d, consent, ref)
        wait_for(lambda: attempts)
        wait_for(lambda: len(trace(d)) == 2 or not d.store.running)
        visit = one(d)
        assert d.store.running and attempts == [True]
        wait_for(lambda: len(accepted(d)) == 2)
        row = trace(d)[-1][0]
        assert row["crm"]["preference_pending"] and row["crm"]["memory_changes"] == 0
        (task,) = [t for t in d.state()["queue"]["items"] if t["source"].startswith("preference:")]
        assert task["owner"] == "Recepção" and task["status"] == "open" and "lilás" not in str(task)
        assert not count(d, "SELECT 1 FROM care_memory WHERE topic='preference:tom'")
        assert row["evidence"]["agenda_proof"]["saved"]["id"] == visit["id"]


def test_takeover_before_write_prevents_booking(tmp_path, monkeypatch):
    pair = Pair(monkeypatch)
    root = tmp_path / "assumed"
    with client(root) as c:
        d = setup(c, root)
        ref = pair.offer(d)
        pair.stop = 2
        try:
            inject(d, YES, ref)
            assert pair.first.wait(20)
            chat = d.state()["chats"][0]
            d.post("action", action="take", id=ref, review=chat["review"], operation=uuid4().hex)
        finally:
            pair.release.set()
        wait_for(lambda: not d.state()["chats"][0]["processing"])
        assert d.state()["chats"][0]["control"] == "human"
        assert not d.agenda()["visits"] and len(accepted(d)) == 1
        assert len(pair.calls) == 2


@pytest.mark.parametrize("reported", [False, True])
def test_correction_after_write_keeps_visit_without_stale_confirmation(
    tmp_path, monkeypatch, reported
):
    pair = Pair(monkeypatch)
    root = tmp_path / "after"
    with client(root) as c:
        d = setup(c, root)
        ref = pair.offer(d)
        pair.stop = 3
        try:
            inject(d, YES, ref)
            assert pair.first.wait(20)
            saved = one(d)
            (original,) = tasks(d)
            inject(d, "Se já foi, dá para trocar de dia?", ref)
            pair.plan = reading(
                "Consta a reserva de amanhã. Qual outro dia te atenderia?", agenda=None
            )
            pair.override[5] = vote(
                "agenda",
                claims=[("operation" if reported else "visit_status", "agenda")],
                booking_claim="book" if reported else None,
            )
        finally:
            pair.release.set()
        wait_for(lambda: len(accepted(d)) == 2)
        assert one(d) == saved
        assert trace(d)[1][0]["status"] == "superseded"
        assert accepted(d)[-1] == (pair.plan["message"],)
        assert pair.calls[3][1]["agenda"]["last_operation"]["delivery_confirmed"] is False
        assert bool(tasks(d)) is not reported
        pair.calls.clear()
        pair.plan = reading("Por nada!", agenda=None)
        inject(d, "Agradeço!", ref)
        wait_for(lambda: len(accepted(d)) == 3)
        prior = pair.calls[0][1]["agenda"]["last_operation"]
        assert prior["delivery_confirmed"] is reported and prior["receipt_reported"] is reported
        assert not pair.calls[0][1]["agenda"]["offers"] and one(d) == saved
        assert bool(tasks(d)) is not reported
        if reported:
            # A late transport conflict must reopen the very same alert.
            with d.store._connect() as db:
                db.execute(
                    """UPDATE outbound_deliveries SET status_conflict=1
                    WHERE outbound_message_id=(SELECT id FROM messages WHERE body=?)""",
                    ("Consta a reserva de amanhã. Qual outro dia te atenderia?",),
                )
            (task,) = tasks(d)
            assert task["id"] == original["id"] and task["visit"] == saved["id"]
            assert "incerto" in task["action"]


@pytest.mark.parametrize("blocked", ["revoke", "refuse", "withdraw", "decline", "uncertain"])
def test_accessory_exception_never_applies_to_protected_changes(blocked):
    from types import SimpleNamespace

    from rj_studio_ai.livia_pg.crm52 import _accessory_only

    def change(kind):
        return SimpleNamespace(kind=kind, subject="self", condition=None)

    ballot = vote("result", claims=[("operation", "result")])
    proof = dict(kind="receipt", saved={"id": "local", "version": 1})
    assert not _accessory_only([change("preference"), change(blocked)], ballot, proof, {})
    assert not _accessory_only([change("preference")], ballot, proof, {"field_updates": {"f": "a"}})


def test_terminal_local_refusal_allows_new_question_without_replaying(tmp_path, monkeypatch):
    from rj_studio_ai.livia_local.company_store import CompanyCapture
    from rj_studio_ai.providers.base import OutboundPermanentError

    pair = Pair(monkeypatch)
    with client(tmp_path / "terminal") as c:
        d = setup(c, tmp_path / "terminal")
        ref = pair.offer(d)
        attempts = []

        def refuse(self, message, *, timeout_seconds):
            attempts.append(message.body)
            raise OutboundPermanentError()

        with monkeypatch.context() as scope:
            scope.setattr(CompanyCapture, "send", refuse)
            inject(d, YES, ref)
            wait_for(lambda: count(d, "SELECT id FROM outbound_deliveries WHERE state='failed'"))
        saved = one(d)
        assert len(attempts) == 1 and len(tasks(d)) == 1
        pair.plan = reading("A reserva consta para as 14h.", agenda=None)
        pair.calls.clear()
        pair.override[2] = vote("agenda", claims=[("operation", "agenda")])
        inject(d, "Deu certo?", ref)
        wait_for(lambda: len(accepted(d)) >= 2)
        assert accepted(d)[1:] == [("A reserva consta para as 14h.",)]
        prior = pair.calls[0][1]["agenda"]["last_operation"]
        assert not prior["delivery_confirmed"] and not prior["receipt_reported"]
        assert one(d) == saved
        assert count(d, "SELECT attempt_count FROM outbound_deliveries WHERE state='failed'") == [
            (1,)
        ]


def test_existing_unlinked_identity_stops_before_the_second_draft(tmp_path, monkeypatch):
    pair = Pair(monkeypatch)
    root = tmp_path / "collision"
    with client(root) as c:
        d = setup(c, root)
        post(c, "customer", name="Outra pessoa", phone=d.store.customer(None))
        ref = pair.offer(d)
        inject(d, YES, ref)
        wait_for(lambda: len(trace(d)) == 2)
        row = trace(d)[-1][0]
        assert row["status"] == "review" and not row.get("final")
        assert row["validation"] == "identity_review" and len(pair.calls) == 2
        assert not d.agenda()["visits"] and len(accepted(d)) == 1
