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
from rj_studio_ai.livia_pg.studio import Change, Document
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
QUOTE = "O corte fica R$ 80 e as luzes começam em R$ 300."
UNSAFE = "Está reservado!"


def scripted(lab, *steps, catalogue=None):
    """Intercept both Responses calls. The local channel still owns admission and delivery."""
    if catalogue is None:
        publish(lab)
    else:
        profile = lab.state.store.pg.profile
        profile.change(
            "synthetic",
            Change(action="publish", revision=profile.revision, document=catalogue),
        )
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
            assert capabilities["can_collect_multiple_services"] is True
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
            elif message == QUOTE:
                assert evidence["sources"]["service:corte"]["price"]["cents"] == 8000
                assert evidence["sources"]["service:luzes"]["price"]["cents"] == 30000
                claims.append(
                    dict(
                        excerpt=message,
                        category="preço",
                        status="supported",
                        references=["service:corte", "service:luzes"],
                        reason="Preço fixo e mínimo publicados.",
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


def test_collect_then_answer_follow_up_until_human_takeover(salon):
    lab = salon
    catalogue = Document(
        services=[
            dict(
                id=name,
                name=name.title(),
                status="active",
                availability="available",
                price=dict(kind=kind, cents=cents),
            )
            for name, kind, cents in [("corte", "fixed", 8000), ("luzes", "minimum", 30000)]
        ]
    )
    calls = scripted(
        lab, (ASK, None, True), (FORWARD, ORDER, True), (QUOTE, None, True), catalogue=catalogue
    )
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
    assert chat["pending"] and chat["automatic"]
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
    assert len(calls) == 4 and len(lab.sent) == 2
    assert post(lab, A, "price", "quanto fica?") == 204
    drain(lab, 1)
    assert [item["text"]["body"] for item in lab.sent] == [ASK, FORWARD, QUOTE]
    assert calls[4]["input"][-1]["content"] == "quanto fica?"
    assert FORWARD in [turn["content"] for turn in calls[4]["input"]]
    pending = json.loads(calls[5]["input"][0]["content"])["evidence"]["sources"]["existing_request"]
    assert pending["preferred_day"] == "terça" and pending["preferred_time"] == "de manhã"
    assert any("existing_request" in item["content"] for item in calls[4]["input"])
    after = read(lab, conversation=ref)["chat"]
    assert after["pending"] and after["automatic"]
    assert after["appointment"] == dict(summary, follow_up=True)
    assert read(lab, view="pending")["total"] == 1
    assert post(lab, A, "price", "quanto fica?") == 204
    drain(lab, 1)
    assert len(calls) == 6 and len(lab.sent) == 3
    intervene(lab, ref, "take")
    assert not read(lab, conversation=ref)["chat"]["automatic"]
    assert post(lab, A, "later", "Pode ser depois das dez?") == 204
    drain(lab, 1)
    assert len(calls) == 6 and len(lab.sent) == 3
    assert read(lab, conversation=ref)["chat"]["appointment"]["follow_up"]
    intervene(lab, ref, "resolve")
    assert read(lab, view="pending")["total"] == 0
    assert "appointment" not in read(lab, conversation=ref)["chat"]
    intervene(lab, ref, "return")
    drain(lab, 1)
    assert read(lab, conversation=ref)["chat"]["automatic"]
    remote = lab.state.store.witness.command("status")
    assert len(calls) == remote["models"] == lab.state.journal.calls == 6
    assert remote["submissions"] == len(lab.sent) == 3


def test_updated_preference_keeps_a_single_pending_request(salon):
    lab = salon
    changed = dict(ORDER, dia="quinta", periodo="à tarde")
    reply = "Vou passar a preferência de quinta à tarde pra equipe conferir."
    calls = scripted(lab, (FORWARD, ORDER, True), (reply, changed, True))
    assert post(lab, A, "initial", INTEREST + " " + WHEN) == 204
    drain(lab, 1)
    (first,) = read(lab, view="pending")["items"]
    ref = first["id"]
    before = read(lab, conversation=ref)["chat"]["appointment"]
    assert before["preferred_day"] == "terça"
    for _ in range(2):
        assert post(lab, A, "updated", "Na verdade, melhor quinta à tarde") == 204
        drain(lab, 1)
        (item,) = read(lab, view="pending")["items"]
        assert item["id"] == ref
        chat = read(lab, conversation=ref)["chat"]
        assert chat["pending"] and chat["automatic"]
        summary = chat["appointment"]
        assert summary["desired_service"] == before["desired_service"]
        assert summary["preferred_day"] == "quinta"
        assert summary["preferred_time"] == "à tarde"
    with lab.state.store._connect() as db:
        assert db.execute("SELECT count(*) FROM appointment_intakes").fetchone() == (1,)
    assert [item["text"]["body"] for item in lab.sent] == [FORWARD, reply]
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


@pytest.mark.parametrize(("delivered", "reviewed"), [(True, True), (False, True), (True, False)])
def test_upgrade_keeps_pending_and_never_replays_suppressed_messages(
    salon, monkeypatch, delivered, reviewed
):
    from rj_studio_ai.handoff import HandoffReason
    from rj_studio_ai.livia_pg import turn

    lab = salon
    calls = scripted(lab, (FORWARD, ORDER, True))
    booking = turn.booking
    with monkeypatch.context() as patch:

        def legacy(*args):
            return dict(booking(*args), handoff_reason=HandoffReason.APPOINTMENT_INTEREST)

        patch.setattr(turn, "booking", legacy)
        assert post(lab, A, "old", INTEREST + " " + WHEN) == 204
        drain(lab, 1)
    assert len(lab.sent) == 1
    if delivered:
        assert post(lab, A, "out-1", FORWARD, "message.updated") == 204
    assert post(lab, A, "missed", "quanto fica?") == 204
    drain(lab, 1)
    (item,) = read(lab, view="pending")["items"]
    ref = item["id"]
    before = read(lab, conversation=ref)["chat"]
    assert before["appointment"]["follow_up"] and not before["automatic"]
    assert lab.ops.post("/ops/pause").status_code == 200
    journal = lab.state.journal
    if reviewed:
        journal.path.with_name("reviewed-appointment.checkpoint").write_text(journal.db_digest)
    for resource in (lab.state.store, lab.state.journal, lab.state.lease):
        resource.close()
    lab.boot()
    assert lab.state.journal.paused
    assert lab.ops.post("/ops/activate").status_code == 200
    drain(lab, 1)
    after = read(lab, conversation=ref)["chat"]
    assert after["appointment"] == before["appointment"] and after["pending"]
    assert after["automatic"] == (delivered and reviewed)
    assert len(lab.sent) == 1 and len(calls) == 2
    assert read(lab, view="pending")["total"] == 1
