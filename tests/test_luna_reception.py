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
            order = orders[len(calls) // 2]
            if order is not None:
                order = {"alternativas": []} | order
            envelope = dict(valores="sem_preco", calculo=[], pedido=order, message=TEXT)
            return json.dumps(envelope), None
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


def test_price_intent_is_required_only_on_the_author_wire():
    row, calls = attempt(None)
    schema = calls[0]["text"]["format"]["schema"]
    assert list(schema["properties"]) == ["valores", "calculo", "pedido", "message"]
    assert schema["required"] == list(schema["properties"])
    intent = schema["properties"]["valores"]
    assert "default" not in intent
    assert set(intent["enum"]) == {
        "sem_preco",
        "total",
        "separados_a_pedido",
        "comparacao_pedida",
    }
    assert "valores" not in calls[1]["text"]["format"]["schema"]["properties"]
    assert "sem_preco" not in str(calls[1])
    assert row["final"] == TEXT


def test_only_corrected_valid_request_is_retained():
    bad = ORDER | dict(dia="sábado", periodo="pela manhã", alternativas=["x" * 130])
    row, calls = attempt(bad, ORDER)
    assert row["appointment"]["preferred_day"] == "Sexta"
    assert len(calls) == 4 and row["final"] == row["correction"]
    feedback = json.loads(calls[2]["input"][-1]["content"])
    (error,) = feedback["correction"]
    assert error["category"] == "pedido"
    assert error["trechos_invalidos"] == ["sábado", "pela manhã", "x" * 120]
    assert "trechos_invalidos" not in calls[2]["instructions"]
    before, after = [json.loads(w["input"][0]["content"]) for w in calls[1::2]]
    assert "pedido" not in before
    assert not before["evidence"]["sources"]["capabilities"]["operations"]
    assert after["pedido"] == row["appointment"]
    assert after["evidence"]["sources"]["capabilities"]["operations"] == ["pending_appointment"]
    assert "trechos_invalidos" not in str(after)


def test_audit_source_required_by_wire_and_by_server():
    row, calls = attempt(None)
    assert not booking(row, None)
    schema = calls[1]["text"]["format"]["schema"]
    assert list(schema["properties"])[-1] == "approved"
    proof, unknown = schema["$defs"]["Claim"]["anyOf"]
    for variant in (proof, unknown):
        assert list(variant["properties"]) == [
            "excerpt",
            "category",
            "references",
            "reason",
            "status",
        ]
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


def test_local_weekdays_at_sao_paulo_midnight_and_week_boundary():
    from datetime import datetime

    from rj_studio_ai.livia_pg.luna import local_clock

    before = local_clock(datetime.fromisoformat("2026-12-22T02:59:59Z"))
    assert before["hoje"] == "segunda-feira" and before["amanha"] == "terça-feira"
    after = local_clock(datetime.fromisoformat("2026-12-22T03:00:00Z"))
    assert after == dict(
        local="2026-12-22T00:00:00-03:00", hoje="terça-feira", amanha="quarta-feira"
    )
    sunday = local_clock(datetime.fromisoformat("2026-12-27T13:00:00Z"))
    assert sunday["hoje"] == "domingo" and sunday["amanha"] == "segunda-feira"
    _, calls = attempt(ORDER)
    clock = json.loads(calls[1]["input"][0]["content"])["evidence"]["sources"]["clock"]
    assert json.dumps(clock, ensure_ascii=False, separators=(",", ":")) in calls[0]["instructions"]
