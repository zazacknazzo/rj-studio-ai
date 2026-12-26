"""An observation is never a transport instruction or an editorial verdict."""

import json

import pytest
from test_luna_c import play, vote

from rj_studio_ai.livia_pg import interpret

EVENT = dict(
    kind="query", service=None, quote="tudo bem?", subject="self", when=None, condition=None
)


@pytest.mark.parametrize("stage", ["observe", "apply"])
@pytest.mark.parametrize("events", [[], [EVENT], [EVENT] * 2])
@pytest.mark.parametrize(
    "prose",
    [
        "Claro.",
        "O que você mais quer preservar? E o que te preocupa quando pensa na mudança?",
        "  🌻\n" + "Fique à vontade. " * 32,
    ],
)
def test_literal(monkeypatch, stage, events, prose):
    monkeypatch.setenv("LIVIA_INTERPRETATION", stage)
    row, calls = play(json.dumps(dict(message=prose, events=events)), vote())
    assert row["final"] == prose and row["events"] == events[:1]
    assert len(calls) == 2 and "events" not in calls[-1][1]["input"][0]["content"]
    assert calls[0][1]["text"]["format"]["strict"]
    assert all(w["max_output_tokens"] == 1024 for _, w in calls)


def test_no_side_effect_on_observation_or_repair(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "observe")
    row, calls = play(
        json.dumps(dict(message="agendado", events=[])),
        vote(False),
        json.dumps(dict(message="Oi", events=[EVENT])),
        vote(),
    )
    assert row["events"] == [] and len(calls) == 4
    interpret.reconcile(None, None, 1, row)


@pytest.mark.parametrize(
    "patch",
    [dict(quote="outra fala"), dict(condition="se puder"), dict(when="amanhã"), dict(quote="")],
)
def test_bad_evidence_never_means_consent(monkeypatch, patch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "apply")
    row, _ = play(json.dumps(dict(message="Oi", events=[EVENT | patch])), vote())
    assert "events" not in row and row["final"] == "Oi"
    interpret.reconcile(None, None, 1, row)


def test_reject_extra_authority(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "apply")
    row, calls = play(json.dumps(dict(message="Oi", events=[dict(EVENT, customer="2")])))
    assert "events" not in row and row["final"] is None and len(calls) == 1


@pytest.mark.parametrize(
    "decision",
    ["forward", "stale", "conditional", "wrong_recipient", "invented_receipt", "invented_slots"],
)
def test_external_interest_needs_current_scope_and_no_receipt(monkeypatch, decision):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "apply")
    text = (
        "Reservei seu horário."
        if decision == "invented_receipt"
        else "Vou pedir pra equipe conferir."
    )
    if decision == "invented_slots":
        text = "2 horários estão livres."
    body = "se der, corte sexta cedo" if decision == "conditional" else "corte sexta cedo"
    event = dict(EVENT, kind="check_request", quote=body)
    if decision == "conditional":
        event["condition"] = "se der"
    if decision == "wrong_recipient":
        event["subject"] = "other"
    steps = []

    def call(purpose, wire):
        steps.append(purpose)
        if purpose in ("generation", "correction"):
            return json.dumps(
                dict(
                    message=text,
                    events=[] if decision == "stale" else [event],
                    pedido=dict(servicos=["corte"], dia="sexta", periodo="cedo", profissional=None),
                )
            ), None
        return vote(
            claims=[
                dict(
                    category="agenda",
                    excerpt=1,
                    references=["capabilities"],
                    reason="teste",
                    status="supported",
                )
            ]
        ), None

    from rj_studio_ai.livia_pg.luna import run_turn

    result = run_turn(
        company="a",
        version="2",
        facts={},
        voice={},
        history=[],
        message=body,
        call=call,
        intake=True,
    )
    assert ("appointment" in result) == (decision == "forward")
    assert result["final"] == (text if decision == "forward" else None)
    assert len(steps) == (2 if decision == "forward" else 4)


@pytest.mark.parametrize(
    "text,valid",
    [
        ("O corte é R$ 90, e 2 horários estão livres.", False),
        ("Temos vaga na sexta.", False),
        ("Tenho às 14h.", False),
        ("A equipe pode conferir se há vaga.", True),
        ("Quer que a equipe veja os horários pra você?", True),
    ],
)
def test_external_cannot_offer_inventory(text, valid):
    from rj_studio_ai.livia_pg.agenda_chat import proof_error

    assert (proof_error({"kind": "external"}, text, []) is None) == valid


def test_long_exchange_still_has_one_author_and_one_factual_vote(monkeypatch):
    from rj_studio_ai.livia_pg.luna import run_turn

    monkeypatch.setenv("LIVIA_INTERPRETATION", "apply")
    history = [
        dict(role="user" if n % 2 == 0 else "assistant", content=f"{n} " + "detalhe " * 64)
        for n in range(100)
    ]
    history[0]["content"] = "antigo e distante"
    history[-2]["content"] = "tenho pouco tempo antes da formatura"
    calls = []

    def invoke(purpose, wire):
        calls.append(purpose)
        encoded = json.dumps(wire, ensure_ascii=False).encode()
        assert len(encoded) + 1024 <= 32768
        assert history[-2]["content"].encode() in encoded
        assert history[0]["content"].encode() not in encoded
        assert wire["max_output_tokens"] == 1024
        if purpose == "generation":
            return json.dumps(dict(message="Quanto tempo você tem?", events=[EVENT])), None
        return vote(), None

    row = run_turn(
        company="a",
        version="2",
        facts={},
        voice={},
        source="real",
        history=history,
        message=EVENT["quote"],
        call=invoke,
    )
    assert calls == ["generation", "audit"]
    assert row["events"] == [EVENT] and row["final"] == "Quanto tempo você tem?"


def test_author_output_exhaustion_never_bypasses_audit(monkeypatch):
    from test_luna_c import SOURCES, incomplete

    monkeypatch.setenv("LIVIA_INTERPRETATION", "apply")
    row, calls = play(incomplete(), SOURCES, json.dumps(dict(message="Oi!", events=[])), vote())
    assert [p for p, _ in calls] == ["generation", "audit", "correction", "reaudit"]
    assert row["final"] == "Oi!" and row["reaudit"]["approved"]
    assert row["stages"][0]["incomplete_reason"] == "max_output_tokens"


@pytest.mark.parametrize("mode,calls", [("off", 4), ("observe", 4), ("apply", 2)])
def test_direct_offer_rolls_back_with_the_mode(monkeypatch, mode, calls):
    from rj_studio_ai.livia_pg.luna import run_turn

    monkeypatch.setenv("LIVIA_INTERPRETATION", mode)
    proof = dict(
        kind="options",
        exact=True,
        service="Escova",
        today="2026-12-24",
        options=[dict(day="2026-12-25", stages=[dict(at="16h00", professional="Mara Rosa")])],
    )
    original = "Tenho amanhã às 16h com Mara Rosa."
    explicit = "Para escova, tenho amanhã às 16h com Mara Rosa."

    def fake(purpose, wire):
        if purpose in ("generation", "correction"):
            proposal = original if purpose == "generation" else explicit
            return (
                proposal if mode == "off" else json.dumps(dict(message=proposal, events=[]))
            ), None
        return vote(
            claims=[
                dict(
                    category="agenda",
                    excerpt=1,
                    references=["agenda_proof"],
                    reason="oferta",
                    status="supported",
                )
            ]
        ), None

    row = run_turn(
        company="a",
        version="2",
        voice={},
        history=[],
        message="Tem escova amanhã às 16h?",
        facts={"agenda_proof": proof, "service:esc": dict(name="Escova")},
        call=fake,
    )
    assert row["final"] == (original if mode == "apply" else explicit)
    assert len(row["stages"]) == calls
