"""Signed local authority, disposable PG and captured, synthetic WhatsApp exchanges."""

import json
from uuid import uuid4

import pytest

pytest.importorskip("psycopg")
from inbox_lab import login
from test_luna_channel52 import ask
from test_luna_owner54 import pytestmark, setup, window
from test_pg_pilot import A, drain, post
from test_pg_pilot import salon as salon

from rj_studio_ai.domain import OutboundMessage
from rj_studio_ai.livia_pg import owner_control, owner_session, recovery

pytestmark = pytestmark


def test_owner_operator_replies(salon, tmp_path, monkeypatch):
    lab = setup(salon, tmp_path, monkeypatch)
    store = lab.state.store
    login(lab.operator, *(tmp_path / "owner/owner.txt").read_text().splitlines())
    assert "operator_replies" not in json.loads(lab.confirmation.read_text())["owner_session"]
    assert not owner_session.operator_replies(store)
    ask(lab, "Olá", "Como posso ajudar?")
    assert post(lab, A, "out-1", "Como posso ajudar?", "message.updated") == 204

    # An earlier test can leave a 24h service window. Explicit consent for this
    # release still requires an inbound in the new test to unlock the composer.
    assert lab.ops.post("/ops/pause").status_code == 200
    channels = lab.config.parent.parent
    owner_control.run("stop", channels, lab.confirmation.parent)
    owner_control.run(
        "window",
        channels,
        lab.confirmation.parent,
        verified=True,
        minutes=5,
        calls=2,
        sends=2,
        microbrl=1044480,
        operator_replies=True,
        clock=store.journal.budget_clock,
    )
    assert lab.ops.post("/ops/activate").status_code == 200
    assert owner_session.operator_replies(store)
    snapshot = store.witness.command("status")
    assert not store.owner_window.matches(dict(snapshot, owner_replies_version=None))
    assert not store.owner_window.matches(
        dict(snapshot, owner_session=dict(snapshot["owner_session"], operator_replies=False))
    )
    outbound = OutboundMessage(store.settings.ycloud_phone, A, "Resposta")
    assert not store.eligible(outbound, manual=True)
    bounds = dict(
        input_tokens=store.settings.llm_input_token_budget,
        output_tokens=store.settings.openai_max_output_tokens,
    )
    assert not owner_session.permits_call(store, "generation", bounds, reserve_turn=True)
    assert owner_session.permits_call(store, "generation", bounds)
    ask(lab, "Bom dia", "Bom dia!")
    assert post(lab, A, "out-2", "Bom dia!", "message.updated") == 204
    assert not owner_session.permits_call(store, "generation", bounds)
    assert store.eligible(outbound, manual=True)

    def chat():
        (row,) = lab.operator.get("/api/state").json()["chats"]
        return row

    def form(row, **changes):
        return (
            dict(
                conversation=row["id"], cursor=row["review"], operation=uuid4().hex, confirmed=True
            )
            | changes
        )

    def reply(wire):
        return lab.operator.post("/api/real/inbox/reply", json=wire).status_code

    first = chat()
    assert not first["can_reply"]
    assert reply(form(first, text=outbound.body)) == 409
    assert (
        lab.operator.post("/api/real/inbox/action", json=form(first, action="take")).status_code
        == 200
    )
    held = chat()
    assert held["can_reply"] and not held["transferable"]
    assert post(lab, A, "fresh", "Tem horário?") == 204
    assert reply(form(held, text=outbound.body)) == 409
    wire = form(chat(), text=outbound.body)
    assert reply(dict(wire, confirmed=False)) == 409
    assert reply(wire) == reply(wire) == 200
    assert lab.sent[-1]["to"] == A and lab.sent[-1]["text"]["body"] == outbound.body
    assert post(lab, A, "out-3", outbound.body, "message.updated") == 204
    assert post(lab, A, "out-3", outbound.body, "smb.message.echoes") == 204
    assert store.active() and chat()["manual"]
    assert [m["text"] for m in chat()["messages"]].count(outbound.body) == 1
    assert not owner_session.can_submit(store) and not chat()["can_reply"]
    assert reply(form(chat(), text="Outra")) == 409
    assert len(lab.sent) == 3 and len(lab.calls) == 4
    state = store.witness.command("status")
    assert state["owner_usage"]["calls"] == 2 and state["owner_usage"]["submissions"] == 2
    assert recovery.reconciled(store, state)
    assert lab.ops.post("/ops/pause").status_code == 200
    window(lab)
    assert lab.ops.post("/ops/activate").status_code == 409
    window(lab, operator_replies=True, max_submissions=1)
    assert lab.ops.post("/ops/activate").status_code == 200
    assert chat()["manual"] and not chat()["can_reply"]
    assert post(lab, A, "next", "Queria outro dia") == 204
    drain(lab, 1)
    assert chat()["can_reply"] and chat()["manual"] and len(lab.sent) == 3
    assert store.witness.command("status")["owner_usage"] == dict(
        calls=0, submissions=0, microbrl=0
    )
    assert post(lab, A, "phone", "Pelo celular", "smb.message.echoes") == 204
    assert not store.active()


def test_owner_uncertain_receipt_never_replayed(salon, tmp_path, monkeypatch):
    lab = setup(salon, tmp_path, monkeypatch, operator_replies=True)
    store = lab.state.store
    login(lab.operator, *(tmp_path / "owner/owner.txt").read_text().splitlines())

    def chat():
        (item,) = lab.operator.get("/api/state").json()["chats"]
        return item

    ask(lab, "Olá", "Oi!")
    row = chat()
    action = dict(
        conversation=row["id"],
        cursor=row["review"],
        operation=uuid4().hex,
        action="take",
        confirmed=True,
    )
    assert lab.operator.post("/api/real/inbox/action", json=action).status_code == 200
    assert post(lab, A, "held", "Pode me confirmar?") == 204
    wire = dict(
        conversation=row["id"],
        cursor=chat()["review"],
        operation=uuid4().hex,
        confirmed=True,
        text="Vou conferir.",
    )
    lab.offline = True
    path = "/api/real/inbox/reply"
    assert lab.operator.post(path, json=wire).status_code == 503
    lab.offline = False
    assert lab.operator.post(path, json=wire).status_code == 409
    assert not chat()["can_reply"] and not chat()["resume_pending"]
    proof = lab.sent[-1]["externalId"]
    assert post(lab, A, "out-2", "Outro", "message.updated", externalId=proof) == 503
    assert post(lab, A, "out-2", wire["text"], "message.updated", externalId=proof) == 204
    assert lab.operator.post(path, json=wire).status_code == 200
    assert chat()["can_reply"] and not chat()["resume_pending"]
    assert len(lab.sent) == 2
    assert recovery.reconciled(store, store.witness.command("status"))
