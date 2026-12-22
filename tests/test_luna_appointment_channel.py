"""Synthetic appointments through the restricted panel, signed local Worker and capture."""

import json
import os
from uuid import uuid4

import httpx
import pytest
from test_luna_channel import publish
from test_pg_pilot import A, drain, post, read
from test_pg_pilot import salon as salon_fixture

from rj_studio_ai.livia_pg.simulation import Simulator
from rj_studio_ai.providers.openai import OpenAIReplyGenerator

salon = salon_fixture
pytestmark = [
    pytest.mark.skipif(
        os.getenv("LIVIA_WORKER_TEST") != "1" or os.getenv("LIVIA_PG_TEST") != "1",
        reason="disposable PG + local workerd only",
    ),
    pytest.mark.parametrize("salon", ["single"], indirect=True),
]

INTEREST = "Queria fazer luzes e levar a Mari pra cortar"
WHEN = "terça de manhã"
ORDER = dict(servicos=["luzes", "cortar"], dia="terça", periodo="de manhã", profissional=None)
ASK = "Que dia fica bom pra vocês?"
FORWARD = "Vou passar pra equipe conferir o horário de vocês."
UNSAFE = "Está reservado!"


def scripted(lab, *steps):
    """Intercept both Responses calls. The local channel still owns admission and delivery."""
    publish(lab)
    calls = []

    def exchange(request):
        wire = json.loads(request.content)
        assert wire["store"] is False
        message, order, supported = steps[len(calls) // 2]
        calls.append(wire)
        if len(calls) % 2:
            assert wire["text"]["format"]["name"] == "reception"
            result = dict(message=message, pedido=order)
        else:
            assert wire["text"]["format"]["name"] == "factual_audit"
            data = json.loads(wire["input"][0]["content"])
            assert data["proposal"] == message
            evidence = data["evidence"]
            capabilities = evidence["sources"]["capabilities"]
            assert capabilities["agenda"] is False
            assert ("pending_appointment" in capabilities["operations"]) == (order is not None)
            claims = []
            if order:
                claims.append(
                    dict(
                        excerpt=message,
                        category="agenda",
                        status="supported" if supported else "contradicted",
                        references=["capabilities"],
                        reason="A equipe pode receber preferências. Não há reserva.",
                    )
                )
            result = dict(
                company=evidence["company"],
                version=evidence["version"],
                approved=supported,
                claims=claims,
            )
        response = Simulator.response(json.dumps(result, ensure_ascii=False)).json()
        response["usage"].update(input_tokens=500, output_tokens=25, total_tokens=525)
        return httpx.Response(200, json=response)

    lab.model.infer = OpenAIReplyGenerator(
        api_key="synthetic",
        client_factory=lambda: httpx.AsyncClient(transport=httpx.MockTransport(exchange)),
    ).infer
    return calls


def intervene(lab, ref, action):
    view = read(lab, conversation=ref)
    assert view["action"] == action
    response = lab.panel.post(
        "/api/real/inbox/action",
        json=dict(
            conversation=ref,
            action=action,
            cursor=view["cursor"],
            operation=uuid4().hex,
            confirmed=True,
        ),
    )
    assert response.status_code == 200


def test_collect_then_forward_once_and_wait_for_review(salon):
    lab = salon
    calls = scripted(lab, (ASK, None, True), (FORWARD, ORDER, True))
    assert post(lab, A, "start", INTEREST) == 204
    drain(lab, 1)
    assert [item["text"]["body"] for item in lab.sent] == [ASK]
    assert read(lab, view="pending")["total"] == 0

    assert post(lab, A, "timing", WHEN) == 204
    drain(lab, 1)
    assert [item["text"]["body"] for item in lab.sent] == [ASK, FORWARD]
    listing = read(lab, view="pending")
    assert listing["total"] == 1
    (item,) = listing["items"]
    assert "appointment" not in item
    ref = item["id"]
    chat = read(lab, conversation=ref)["chat"]
    assert chat["pending"] and not chat["automatic"]
    summary = chat["appointment"]
    assert all(service in summary["desired_service"] for service in ORDER["servicos"])
    assert summary["preferred_day"] == ORDER["dia"]
    assert summary["preferred_time"] == ORDER["periodo"]
    assert summary["professional_preference"] is None
    assert summary["follow_up"] is False

    # Replay is idempotent. A distinct follow-up must stay visible to the human.
    assert post(lab, A, "timing", WHEN) == 204
    drain(lab, 1)
    assert not read(lab, conversation=ref)["chat"]["appointment"]["follow_up"]
    assert post(lab, A, "later", "Pode ser depois das dez?") == 204
    drain(lab, 1)
    assert read(lab, conversation=ref)["chat"]["appointment"]["follow_up"]
    intervene(lab, ref, "take")
    intervene(lab, ref, "resolve")
    assert read(lab, view="pending")["total"] == 0
    assert "appointment" not in read(lab, conversation=ref)["chat"]
    intervene(lab, ref, "return")
    drain(lab, 1)
    assert read(lab, conversation=ref)["chat"]["automatic"]
    remote = lab.state.store.witness.command("status")
    assert len(calls) == remote["models"] == lab.state.journal.calls == 4
    assert remote["submissions"] == len(lab.sent) == 2


@pytest.mark.parametrize("repair", [False, True])
def test_rejected_proposal_cannot_leave_an_appointment_behind(salon, repair):
    lab = salon
    rejected = (UNSAFE, ORDER, False)
    corrected = "Vocês querem vir juntas?"
    calls = scripted(lab, rejected, (corrected, None, True) if repair else rejected)
    text = INTEREST + " " + WHEN
    assert post(lab, A, "propose", text) == 204
    drain(lab, 1)
    assert post(lab, A, "propose", text) == 204
    drain(lab, 1)
    assert len(calls) == lab.state.journal.calls == 4
    assert [item["text"]["body"] for item in lab.sent] == ([corrected] if repair else [])
    ref = read(lab)["items"][0]["id"]
    chat = read(lab, conversation=ref)["chat"]
    assert chat["pending"] == (not repair)
    assert "appointment" not in chat
    with lab.state.store._connect() as db:
        assert db.execute("SELECT count(*) FROM appointment_intakes").fetchone() == (0,)
        reasons = db.execute(
            "SELECT reason_code FROM conversation_handoffs WHERE active=1"
        ).fetchall()
        assert reasons == ([] if repair else [("human_review_required",)])
