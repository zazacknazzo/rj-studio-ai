"""Synthetic provider, local capture only, real PostgreSQL and workerd."""

import json
import os

import httpx
import pytest
from test_pg_pilot import A, drain, post, read
from test_pg_pilot import salon as salon_fixture

from rj_studio_ai.livia_pg.simulation import Simulator
from rj_studio_ai.livia_pg.studio import Change, Document
from rj_studio_ai.providers.openai import OpenAIReplyGenerator

salon = salon_fixture
pytestmark = pytest.mark.skipif(
    os.getenv("LIVIA_WORKER_TEST") != "1" or os.getenv("LIVIA_PG_TEST") != "1",
    reason="disposable PG + local workerd only",
)
approved = "  Oi!\nQual período fica melhor pra você?? 🌷  "
rejected = "Tudo agendado."


def publish(lab):
    profile = lab.state.store.pg.profile
    profile.change(
        "synthetic",
        Change(
            action="publish",
            revision=profile.revision,
            document=Document(services=[]),
        ),
    )


def adapter(lab, case):
    calls = []
    publish(lab)

    def exchange(request):
        wire = json.loads(request.content)
        calls.append(wire)
        assert wire["store"] is False
        if wire.get("text", {}).get("format", {}).get("name") != "factual_audit":
            result = (
                rejected
                if case == "invalid" or (case == "repair" and len(calls) == 1)
                else approved
            )
            if "text" in wire:
                result = json.dumps(dict(message=result, pedido=None))
        else:
            data = json.loads(wire["input"][0]["content"])
            assert data["evidence"]["version"] == "2"
            assert data["evidence"]["company"] == lab.state.store.pg.gate.binding[0]
            ok = data["proposal"] == approved
            claims = (
                []
                if ok
                else [
                    dict(
                        excerpt="agendado",
                        category="agenda",
                        status="unsupported",
                        references=[],
                        reason="Sem confirmação",
                    )
                ]
            )
            result = json.dumps(
                dict(company=data["evidence"]["company"], version="2", approved=ok, claims=claims)
            )
            if case == "invalid_contract":
                result = "{}"
            if case == "publish":
                publish(lab)
        data = Simulator.response(result).json()
        data["usage"].update(input_tokens=500, output_tokens=25, total_tokens=525)
        return httpx.Response(200, json=data)

    lab.model.infer = OpenAIReplyGenerator(
        api_key="synthetic",
        client_factory=lambda: httpx.AsyncClient(transport=httpx.MockTransport(exchange)),
    ).infer
    return calls


@pytest.mark.parametrize(
    "case",
    ["ok", "repair", "invalid", "invalid_contract", "publish", "legacy", "human", "new", "late"],
)
def test_automation_has_one_author_and_never_retries_audit(salon, monkeypatch, case):
    lab = salon
    calls = adapter(lab, case)
    witness = lab.state.store.witness
    command = witness.command

    def intercept(action, **kw):
        result = command(action, **kw)
        if case == "legacy":
            result.pop("purpose_version", None)
        if action == "model" and kw.get("purpose") == "audit":
            if case == "human":
                assert post(lab, A, "echo", "Eu continuo", "smb.message.echoes") == 204
            if case == "new":
                assert post(lab, A, "later", "Outra coisa") == 204
        if case == "late" and action == "consume":
            publish(lab)
        return result

    monkeypatch.setattr(witness, "command", intercept)
    assert post(lab, A, "first", "Oi") == 204
    assert post(lab, A, "second", "Tem vaga?") == 204
    drain(lab, 1)
    count = {"legacy": 0, "repair": 4, "invalid": 4, "human": 1, "new": 1}.get(case, 2)
    assert len(calls) == count
    if calls:
        assert calls[0]["input"][-1]["content"] == "Oi\nTem vaga?"
    remote = command("status")
    assert remote["models"] == lab.state.journal.calls == (2 if case in {"human", "new"} else count)
    assert [m["text"]["body"] for m in lab.sent] == ([approved] if case in {"ok", "repair"} else [])
    assert remote["submissions"] == int(case in {"ok", "repair", "late"})
    if case in {"invalid", "invalid_contract", "legacy"}:
        with lab.state.store._connect() as db:
            reason = db.execute(
                "SELECT reason_code FROM conversation_handoffs WHERE active=1"
            ).fetchone()
            assert reason == (
                "human_review_required" if case == "invalid" else "generation_unavailable",
            )
            assert db.execute("SELECT COUNT(*) FROM outbound_deliveries").fetchone() == (0,)
    if case in {"ok", "repair", "late"}:
        drain(lab, 1)
        assert len(calls) == count
        assert len(lab.sent) <= 1


@pytest.mark.parametrize("salon", ["single"], indirect=True)
@pytest.mark.parametrize("case", ["ok", "repair", "invalid", "publish"])
def test_manual_suggestion_uses_same_contract_without_authorizing_delivery(salon, case):
    lab = salon
    calls = adapter(lab, case)
    for action in ("manual", "suggestions-on"):
        assert (
            lab.panel.post(
                "/api/real/" + action, json=dict(revision=lab.state.journal.control_revision)
            ).status_code
            == 200
        )
    assert post(lab, A, "first", "Oi") == 204
    ref = read(lab)["items"][0]["id"]
    cursor = read(lab, conversation=ref)["cursor"]
    response = lab.panel.post("/api/real/inbox/suggest", json=dict(conversation=ref, cursor=cursor))
    ready = case in {"ok", "repair"}
    assert response.json() == {"ready": ready}
    assert len(calls) == lab.state.journal.calls == (4 if case in {"repair", "invalid"} else 2)
    if ready:
        assert read(lab, conversation=ref)["suggestion"]["text"] == approved
    assert not lab.sent and not lab.state.store.witness.command("status")["submissions"]


def test_human_request_and_stop_bypass_both_models(salon):
    lab = salon
    calls = adapter(lab, "ok")
    assert post(lab, A, "request", "Quero falar com uma pessoa") == 204
    drain(lab, 1)
    with lab.state.store._connect() as db:
        assert db.execute(
            "SELECT reason_code FROM conversation_handoffs WHERE active=1"
        ).fetchone() == ("explicit_human_request",)
    assert post(lab, A, "stop", "PARE") == 204
    drain(lab, 1)
    assert not lab.state.journal.permits_generation(A)
    assert not calls and not lab.state.journal.calls and not lab.sent
