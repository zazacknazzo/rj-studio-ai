"""Receipt, continuity and budget boundaries in the signed private channel."""

import json
import os
from base64 import b64decode
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from threading import Event

import httpx
import pytest

pytest.importorskip("psycopg")
from inbox_lab import login
from test_agenda52 import request
from test_luna_owner54 import setup, window
from test_luna_review52 import answer, reading, scripted_booking, vote
from test_pg_pilot import A, drain, post
from test_pg_pilot import salon as disposable

from rj_studio_ai.livia_pg import live_diagnosis
from rj_studio_ai.livia_pg.simulation import Simulator
from rj_studio_ai.providers.openai import OpenAIReplyGenerator

salon = disposable
pytestmark = [
    pytest.mark.skipif(
        os.getenv("LIVIA_PG_TEST") != "1" or os.getenv("LIVIA_WORKER_TEST") != "1",
        reason="disposable PG and local workerd only",
    ),
    pytest.mark.parametrize("salon", ["owner"], indirect=True),
]


def interrupt(lab, started, release, key, body):
    with ThreadPoolExecutor(2) as pool:
        pending = pool.submit(drain, lab, 1)
        try:
            assert started.wait(10)
            assert pool.submit(post, lab, A, key, body).result(5) == 204
        finally:
            release.set()
        pending.result(15)
    started.clear()
    release.clear()


@pytest.mark.parametrize("scenario", ["reported", "unreported", "postcommit", "chain", "budget"])
def test_recover_booking_in_signed_channel(salon, tmp_path, monkeypatch, scenario):
    lab = setup(salon, tmp_path, monkeypatch)
    assert lab.ops.post("/ops/pause").status_code == 200
    window(lab, max_calls=6 if scenario == "budget" else 18, max_microbrl=1880064)
    assert lab.ops.post("/ops/resume").status_code == 200
    login(lab.operator, *(tmp_path / "owner/owner.txt").read_text().splitlines())

    def api(path):
        response = lab.operator.get("/api/" + path)
        assert response.status_code == 200
        return response.json()

    today = date.fromisoformat(api("agenda")["today"])
    day = (today + timedelta(days=(2 - today.weekday()) % 7 or 7)).isoformat()
    inquiry = "vc tem quarta às 10 pra fazer o pé?"
    offered = "Tenho às 10h pra pedicure."
    check = "antes vê se eu tinha alguma coisa marcada?"
    choice = "pode marcar esse pra mim"
    name = "sou raquel costa"
    ask_again = "e até que horas fico aí?"
    final = "Combinado!" if scenario == "unreported" else "Marquei pra quarta às 10h."
    duration = "A pedicure ficou para quarta, das 10h às 10h45."
    offer = None
    context = {}
    started, release = Event(), Event()
    current = None

    def exchange(req):
        nonlocal offer, current
        wire = json.loads(req.content)
        stage = wire["text"]["format"]["name"]
        data = json.loads(wire["input"][0]["content"])
        if stage == "reading52":
            current = wire["input"][-1]["content"]
            context[current] = data["agenda"]
            if current == inquiry:
                result = reading(agenda=request("slots", services=["s25"], day=day, start="10:00"))
            elif current == check:
                result = reading(agenda=request("list", services=[]))
            elif current == ask_again:
                result = reading(duration, agenda=None)
            else:
                result = reading(
                    agenda=request("book", services=[], offer=offer["id"], consent="customer"),
                    introduction=dict(value="Raquel Costa", value_source="customer")
                    if name in current
                    else None,
                )
            if result["agenda"]:
                del result["agenda"]["name"]
        elif stage == "answer52":
            if current == inquiry:
                (offer,) = data["result"]["options"]
                result = dict(message=offered, shown=[offer["id"]])
            else:
                result = answer(final)
        elif data["phase"] == "plan":
            result = vote("customer", "agenda", *data["agenda"].get("unanswered", []))
        elif current == inquiry:
            result = vote("result", claims=[("availability", "result")])
        elif current == ask_again and scenario == "postcommit":
            result = vote(
                "agenda",
                claims=[("operation", "agenda"), ("visit_status", "agenda")],
                booking_claim="book",
            )
        elif current == ask_again:
            result = vote("agenda", claims=[("visit_status", "agenda")])
        elif scenario == "unreported":
            result = vote("customer")
        else:
            result = vote("result", claims=[("operation", "result")], booking_claim="book")
        if (
            (current, stage) in ((check, "audit52"), (choice, "reading52"))
            or scenario == "postcommit"
            and stage == "answer52"
            and current != inquiry
        ):
            started.set()
            assert release.wait(10)
        response = Simulator.response(json.dumps(scripted_booking(wire, result))).json()
        response["usage"].update(input_tokens=500, output_tokens=90, total_tokens=590)
        return httpx.Response(200, json=response)

    lab.model.infer = OpenAIReplyGenerator(
        api_key="synthetic",
        client_factory=lambda: httpx.AsyncClient(transport=httpx.MockTransport(exchange)),
    ).infer
    assert post(lab, A, "offer", inquiry) == 204
    drain(lab, 1)
    assert [m["text"]["body"] for m in lab.sent] == [offered]
    if scenario == "chain":
        assert post(lab, A, "check", check) == 204
        interrupt(lab, started, release, "choice", choice)
        interrupt(lab, started, release, "name", name)
        assert not api("agenda")["visits"]
    else:
        assert post(lab, A, "commit", choice + " " + name) == 204
    if scenario == "postcommit":
        interrupt(lab, started, release, "again", ask_again)
        assert len(lab.sent) == 1 and len(api("agenda")["visits"]) == 1
    drain(lab, 1)
    view = api("agenda")
    store = lab.state.store
    with store._connect() as db:
        traces = db.execute(
            "SELECT inbound_id,payload::jsonb FROM livia_channel_traces ORDER BY inbound_id"
        ).fetchall()
        (receipts,) = db.execute(
            "SELECT count(*) FROM agenda_receipts WHERE operation LIKE 'agenda:%:visit'"
        ).fetchone()
    if scenario == "budget":
        assert not view["visits"] and not receipts and not view["customers"]
        assert len(lab.sent) == 1 and store.witness.command("status")["owner_usage"]["calls"] == 6
        assert traces[-1][1]["status"] == "budget"
        return
    if scenario == "chain":
        assert context[name]["offers"] == [offer]
        assert context[name]["unanswered"] == ["h2", "h3"]
    (visit,) = view["visits"]
    (card,) = api("state")["queue"]["crm"]["customers"]
    assert receipts == 1 and card["name"] == "Raquel Costa" and card["id"] == visit["customer"]
    assert (visit["day"], visit["start"], visit["end"]) == (day, 600, 645)
    pending = [
        t
        for t in api("state")["queue"]["items"]
        if t["kind"] == "communication" and t["status"] == "open"
    ]
    if scenario == "unreported":
        assert any("sem menção" in t["action"] for t in pending)
    if scenario == "postcommit":
        assert not pending
    if scenario == "reported":
        assert not pending
        assert post(lab, A, "again", ask_again) == 204
        drain(lab, 1)
    if scenario in ("postcommit", "reported"):
        previous = context[ask_again]["last_operation"]
        assert previous["completed"] == "book" and not context[ask_again]["offers"]
        assert previous["delivery_confirmed"] is (scenario == "reported")
        assert previous["receipt_reported"] is (scenario == "reported")
    if scenario in ("postcommit", "chain"):
        interrupted = traces[1:-1]
        assert len(interrupted) == (2 if scenario == "chain" else 1)
        for inbound, trace in interrupted:
            assert trace["status"] == "superseded" and not trace["digest"]
            assert trace["stages"] and "Raquel" not in json.dumps(trace)
            info = json.loads(
                live_diagnosis.box(store, inbound).decrypt(b64decode(trace["private_c"]))
            )
            assert info["completed"] == ("book" if scenario == "postcommit" else None)
    assert [m["text"]["body"] for m in lab.sent] == [
        offered,
        *([final] if scenario != "postcommit" else []),
        *([duration] if scenario in ("postcommit", "reported") else []),
    ]
