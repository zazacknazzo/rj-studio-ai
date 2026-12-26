"""Admission has one owner and must still be valid at the calendar commit."""

import json
import os
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

pytest.importorskip("psycopg")
from test_agenda52 import event, request, trace
from test_agenda_interruption53 import Pair, accepted, wait_for
from test_agenda_pg import MANAGER, get, login
from test_agenda_team53 import fresh as isolated  # noqa: F401
from test_agenda_team53 import panel, register, setup
from test_luna_review52 import reading

from rj_studio_ai.livia_pg import app, interactive
from rj_studio_ai.livia_pg.simulation import Simulator

pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="disposable PG only")


@pytest.fixture
def lab(isolated, monkeypatch):  # noqa: F811
    pair = Pair(monkeypatch)
    root = isolated("admission")
    with panel(root) as c:
        _, company, users = register(c, root)
        _, _, day = setup(c, users)

    class Offline:
        def __init__(self, api_key):
            assert api_key == "synthetic"

        def infer(self, wire, remaining_budget):
            # The interactive wrapper already reserved this attempt.
            proxy = SimpleNamespace(
                response=Simulator.response, store=SimpleNamespace(reserve=lambda: None)
            )
            body = Simulator.exchange(proxy, SimpleNamespace(content=json.dumps(wire)))
            return body.json()["output"][0]["content"][0]["text"], None

    monkeypatch.setattr(interactive, "OpenAIReplyGenerator", Offline)
    access = interactive.InteractiveAccess(
        company,
        MANAGER,
        lambda: "synthetic",
        limit_brl=2,
        expires_at=datetime.now(UTC) + timedelta(minutes=10),
    )
    with TestClient(
        app.create_app(root, team=True, capture=True, interactive=access),
        base_url=app.ORIGIN,
        headers={"Origin": app.ORIGIN},
    ) as c:
        login(c, MANAGER, users[MANAGER])
        pump = c.app.state.pumps[company]
        try:
            yield c, pump, access, pair, day, users[MANAGER]
        finally:
            pair.release.set()


def inspect(c):
    r = c.post("/api/inspection", json={"conversation": None})
    r.raise_for_status()
    return r.json()


def inbound(c, text, ref=None):
    return dict(
        action="customer",
        text=text,
        operation=uuid4().hex,
        id=ref,
        admission=inspect(c)["admission"],
        confirmed=True,
    )


def test_rejected_action_never_activates_a_session(lab):
    c, _, access, pair, _, _ = lab
    command = inbound(c, "Olá!")
    stale = dict(command, admission="0" * 64)
    assert c.post("/api/action", json=stale).status_code == 409
    assert not inspect(c)["admitted"]
    assert c.post("/api/action", json=dict(command, confirmed=False)).status_code == 409
    assert not access.pending and not pair.calls


def test_replay_does_not_cancel_the_original_or_confirm_another_session(lab):
    c, pump, access, pair, _, password = lab
    command = inbound(c, "Oi, pode me ajudar?")
    pair.stop = 1
    opened = c.post("/api/action", json=command)
    assert opened.status_code == 200
    assert pair.first.wait(12)
    original = c.headers["Authorization"]
    try:
        assert c.post("/api/action", json=command).status_code == 409
        assert access.pending == {command["operation"]}
        login(c, MANAGER, password)
        assert c.post("/api/action", json=command).status_code == 409
        assert not inspect(c)["admitted"]
        c.headers["Authorization"] = original
        assert inspect(c)["admitted"]
        invalid = dict(
            action="manual", text="Oi", id=opened.json()["opened"], operation=command["operation"]
        )
        assert c.post("/api/action", json=invalid).status_code == 409
        assert access.pending == {command["operation"]}
    finally:
        pair.release.set()
    wait_for(lambda: accepted(pump))
    assert len(accepted(pump)) == 1 and not access.pending
    assert [call[0] for call in pair.calls] == ["reading52", "audit52"]
    assert inspect(c)["calls"] == 2


def test_expiry_between_audit_and_write_prevents_commit(lab, monkeypatch):
    c, pump, access, pair, day, _ = lab

    class Clock(datetime):
        instant = datetime.now(UTC)

        @classmethod
        def now(cls, tz=None):
            return cls.instant.astimezone(tz)

    monkeypatch.setattr(interactive, "datetime", Clock)
    pair.plan = reading(agenda=request("slots", services=["cut"], day=day, start="14:00"))
    pair.reply = "Tenho às 14h."
    ref = c.post("/api/action", json=inbound(c, "Tem corte às duas?")).json()["opened"]
    wait_for(lambda: accepted(pump))
    (choice,) = trace(pump)[-1][1]["shown"]
    yes = "Pode marcar o corte. Sou Lia Costa."
    pair.calls.clear()
    pair.plan = reading(
        agenda=request("book", services=[], consent=yes, offer=choice),
        events=[event("introduction", yes, value="Lia Costa")],
    )
    pair.stop = 2
    msg = inbound(c, yes, ref)
    assert c.post("/api/action", json=msg).status_code == 200
    try:
        assert pair.first.wait(12)
        assert inspect(c)["admitted"]
        Clock.instant = access.expires_at
        assert not access.can_generate(
            pump.store, SimpleNamespace(provider_message_id=msg["operation"])
        )
        now = inspect(c)
        assert not now["admitted"] and now["remaining"] == 0 and now["model"] is None
        assert c.post("/api/action", json=inbound(c, "Outra", ref)).status_code == 409
    finally:
        pair.release.set()
    wait_for(lambda: len(trace(pump)) == 2)
    assert not get(c)["visits"] and len(accepted(pump)) == 1
    assert not access.pending and len(pair.calls) == 2
    assert inspect(c)["reserved"] == now["reserved"]
