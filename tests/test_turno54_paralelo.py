"""Book the same clock time on two installations via separate front desks."""

import json
import os
from datetime import date, timedelta
from uuid import uuid4

import httpx
import pytest

pytest.importorskip("psycopg")
from test_agenda52 import event, request
from test_agenda_pg import appointment, get, login, post
from test_agenda_team53 import DESK, panel, register, setup
from test_agenda_team53 import fresh as temporary
from test_luna_owner54 import setup as prepare_owner
from test_luna_review52 import reading, vote
from test_pg_pilot import A, drain
from test_pg_pilot import post as webhook
from test_pg_pilot import salon as disposable
from test_turno54 import together

from rj_studio_ai.livia_pg.simulation import Simulator
from rj_studio_ai.providers.openai import OpenAIReplyGenerator

fresh = temporary
salon = disposable
pytestmark = [
    pytest.mark.skipif(
        os.getenv("LIVIA_PG_TEST") != "1" or os.getenv("LIVIA_WORKER_TEST") != "1",
        reason="disposable PG and local workerd only",
    ),
    pytest.mark.parametrize("salon", ["owner"], indirect=True),
]


def test_signed_owner_slot_and_team_slot_are_independent(salon, fresh, tmp_path, monkeypatch):
    lab = prepare_owner(salon, tmp_path, monkeypatch)
    inquiry = "Tem corte com a Eva na terça às onze?"
    consent = "Pode marcar pra mim. Meu nome é Dora Lima."
    replies = ["A Eva tem 11h. Quer agendar?", "Dora, seu corte está marcado com a Eva às 11h."]
    offer = None
    calls = []

    def exchange(req):
        nonlocal offer
        wire = json.loads(req.content)
        data = json.loads(wire["input"][0]["content"])
        stage = wire["text"]["format"]["name"]
        calls.append(stage)
        if stage == "reading52":
            if not offer:
                result = reading(
                    agenda=request("slots", services=["corte"], day=day, start="11:00"),
                    events=[event("interest", inquiry, "corte")],
                )
            else:
                assert data["agenda"]["offers"] == [offer]
                result = reading(
                    agenda=request("book", services=["corte"], offer=offer["id"], consent=consent),
                    events=[event("introduction", consent, value="Dora Lima")],
                )
        elif stage == "audit52":
            result = vote(*[k for k in ["customer", "agenda", "result"] if data.get(k)])
        else:
            assert stage == "answer52"
            proof = data["result"]
            if offer is None:
                assert proof["kind"] == "options" and proof["exact"]
                (offer,) = proof["options"]
                result = dict(message=replies[0], shown=[offer["id"]])
            else:
                assert proof["kind"] == "receipt"
                result = dict(message=replies[1], shown=[])
        output = Simulator.response(json.dumps(result)).json()
        output["usage"].update(input_tokens=500, output_tokens=60, total_tokens=560)
        return httpx.Response(200, json=output)

    lab.model.infer = OpenAIReplyGenerator(
        api_key="synthetic",
        client_factory=lambda: httpx.AsyncClient(transport=httpx.MockTransport(exchange)),
    ).infer

    def turn(text):
        uid = uuid4().hex
        assert webhook(lab, A, uid, text) == 204
        assert webhook(lab, A, uid, text) == 204
        drain(lab, 1)
        assert webhook(lab, A, uid, text) == 204
        drain(lab, 1)

    root = fresh("independent")
    with panel(root) as team:
        _, _, users = register(team, root)
        hair, _, _ = setup(team, users)
        login(team, DESK, users[DESK])
        today = date.fromisoformat(get(team)["today"])
        day = (today + timedelta(days=1 + (1 - today.isoweekday()) % 7)).isoformat()
        assert date.fromisoformat(day).isoweekday() == 2
        queue = team.get("/api/state").json()["queue"]["items"]
        turn(inquiry)
        assert [item["text"]["body"] for item in lab.sent] == replies[:1], calls
        assert not get(team)["customers"]
        together(
            lambda: turn(consent),
            lambda: post(team, "visit", day=day, **appointment(hair, 660)),
        )
        assert [item["text"]["body"] for item in lab.sent] == replies, calls
        assert all(item["to"] == A for item in lab.sent)
        assert calls == ["reading52", "audit52", "answer52", "audit52"] * 2
        usage = lab.state.store.witness.command("status")["owner_usage"]
        assert usage["calls"] == 8 and usage["submissions"] == 2
        for i, text in enumerate(replies, 1):
            assert webhook(lab, A, f"out-{i}", text, "message.updated") == 204
        with lab.state.store._connect() as db:
            assert db.execute(
                "SELECT count(*) FROM outbound_deliveries WHERE state='delivered'"
            ).fetchone() == (2,)
            rows = db.execute("SELECT body FROM agenda_records WHERE kind='visits'").fetchall()
            ((visit,),) = rows
            assert db.execute(
                "SELECT count(*) FROM agenda_receipts WHERE operation LIKE 'agenda:%:visit'"
            ).fetchone() == (1,)
            assert db.execute(
                "SELECT body->>'name' FROM agenda_records WHERE kind='customers' AND id=?",
                (visit["customer"],),
            ).fetchone() == ("Dora Lima",)
        assert visit["version"] == 1 and visit["day"] == day and visit["start"] == 660
        assert [item["service"] for item in visit["items"]] == ["corte"]
        (booked,) = get(team)["visits"]
        assert booked["id"] != visit["id"] and booked["start"] == visit["start"]
        assert booked["day"] == day and booked["customer"] != visit["customer"]
        assert "Dora Lima" not in str(team.get("/api/crm").json())
        assert team.get("/api/state").json()["queue"]["items"] == queue
        assert lab.ops.post("/ops/pause").status_code == 200
        assert len(post(team, "visit", day=day, **appointment(hair, 900))["visits"]) == 2
