"""Contract tests for private metadata. The customer's words remain the only intake source."""

import json
from types import SimpleNamespace

import pytest

from rj_studio_ai.livia_pg.luna import run_turn, verify
from rj_studio_ai.livia_pg.turn import booking

ORDER = dict(
    servicos=["luzes", "a Mari vai cortar"], dia="sexta", periodo="de manhã", profissional=None
)
TEXT = "  Vou passar pra equipe conferir se dá na sexta de manhã.\n"


def attempt(*orders):
    calls = []

    def call(purpose, wire):
        calls.append(wire)
        if purpose in ("generation", "correction"):
            return json.dumps(dict(message=TEXT, pedido=orders[len(calls) // 2])), None
        return json.dumps(dict(company="x", version="9", claims=[], approved=True)), None

    result = run_turn(
        company="x",
        version="9",
        facts={"service:abc": "serviço"},
        voice={"strategy": "privado"},
        history=[
            dict(role="user", content="Quero luzes e a Mari vai cortar"),
            dict(role="assistant", content="No sábado, com a Ana?"),
        ],
        message="Sexta de manhã",
        timestamps=["2026-12-21 17:00", "2026-12-21 17:01"],
        call=call,
        intake=True,
    )
    return result, calls


def test_only_spoken_text_and_customer_preferences_leave_the_exchange():
    row, calls = attempt(ORDER)
    assert row["final"] == TEXT
    assert row["appointment"]["preferred_day"] == "Sexta"
    assert row["appointment"]["professional_preference"] is None
    prior = SimpleNamespace(episode_token="released", last_inbound_message_id=1)
    args = booking(row, SimpleNamespace(appointment_intake=prior))
    assert not args.get("handoff_reason") and args["appointment_intake"].pending_confirmation
    assert args["appointment_intake"].expected_episode_token == "released"
    assert args["appointment_intake"].episode_token != "released"
    assert "privado" not in str(calls[1])
    assert "Mari" not in calls[0]["instructions"]
    assert "17:00" in calls[0]["instructions"]
    payload = json.loads(calls[1]["input"][0]["content"])
    assert payload["proposal"] == TEXT
    assert payload["evidence"]["sources"]["capabilities"]["operations"] == ["pending_appointment"]
    assert "Sexta" not in str(calls[1]["text"])
    assert booking(dict(row, final=None), None) == {}


@pytest.mark.parametrize(
    "bad",
    [
        dict(servicos=[]),
        dict(servicos=["luz"]),
        dict(dia="sábado"),
        dict(dia=""),
        dict(periodo="18:00"),
        dict(profissional="Ana"),
        dict(dia="x" * 130),
    ],
)
def test_no_handoff_for_missing_invented_or_assistant_only_details(bad):
    row, calls = attempt(ORDER | bad, ORDER | bad)
    assert row["status"] == "review" and not row["final"] and "appointment" not in row
    assert len(calls) == 4
    assert booking(row, None) == {}
    for audit in calls[1::2]:
        body = json.loads(audit["input"][0]["content"])
        assert not body["evidence"]["sources"]["capabilities"]["operations"]


def test_only_corrected_valid_request_is_retained():
    row, calls = attempt(ORDER | dict(dia="sábado"), ORDER)
    assert row["appointment"]["preferred_day"] == "Sexta"
    assert len(calls) == 4 and row["final"] == row["correction"]


def test_audit_source_required_by_wire_and_by_server():
    row, calls = attempt(None)
    assert not booking(row, None)
    schema = calls[1]["text"]["format"]["schema"]
    assert list(schema["properties"])[-1] == "approved"
    proof, unknown = schema["$defs"]["Claim"]["anyOf"]
    assert set(proof["properties"]["status"]["enum"]) == {"supported", "contradicted"}
    assert proof["properties"]["references"]["minItems"] == 1
    assert unknown["properties"]["status"]["enum"] == ["unsupported"]
    evidence = json.loads(calls[1]["input"][0]["content"])["evidence"]
    claim = dict(
        category="serviço", excerpt="equipe", status="supported", references=[], reason="x"
    )
    data = dict(company="x", version="9", claims=[claim], approved=True)
    with pytest.raises(ValueError, match="missing_source"):
        verify(json.dumps(data), TEXT, evidence)


def test_extra_service_while_collecting_is_not_a_time_slot_or_submission():
    replies = iter(["Dá sim!", "Fazemos escova também. É pra você ou pra sua irmã?"])
    audits = []

    def call(purpose, wire):
        if purpose in ("generation", "correction"):
            if purpose == "correction":
                feedback = json.loads(wire["input"][-1]["content"])
                assert "serviço oferecido" in feedback["instruction"]
                assert feedback["correction"][0]["reason"] == "Vaga sem prova"
            return json.dumps(dict(pedido=None, message=next(replies))), None
        payload = json.loads(wire["input"][0]["content"])
        audits.append(payload)
        facts = payload["evidence"]["sources"]
        assert facts["capabilities"]["can_collect_multiple_services"]
        assert not facts["capabilities"]["agenda"] and not facts["capabilities"]["operations"]
        assert "pedido" not in payload and "privado" not in str(wire)
        approved = purpose == "reaudit"
        claim = dict(
            excerpt=payload["proposal"],
            category="serviço" if approved else "vaga",
            references=["service:escova"] if approved else [],
            status="supported" if approved else "unsupported",
            reason="Serviço oferecido" if approved else "Vaga sem prova",
        )
        return json.dumps(dict(company="x", version="9", approved=approved, claims=[claim])), None

    result = run_turn(
        company="x",
        version="9",
        facts={"service:escova": {"availability": "available"}},
        voice={"strategy": "privado"},
        history=[
            dict(role="user", content="Corte pra mim e pra minha irmã na quinta"),
            dict(role="assistant", content="Qual período fica melhor?"),
        ],
        message="De manhã. Faz escova também?",
        call=call,
        intake=True,
    )
    assert len(audits) == 2 and result["status"] == "approved"
    assert result["final"] == audits[-1]["proposal"] == result["correction"]
    assert booking(result, None) == {}
