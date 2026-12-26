"""The server checks literal evidence and arithmetic without composing a reply."""

import json

import pytest

from rj_studio_ai.livia_pg.luna import run_turn, verify

FACTS = {
    "service:cut": dict(id="cut", availability="available", price=dict(kind="fixed", cents=10000)),
    "service:dry": dict(id="dry", availability="available", price=dict(kind="fixed", cents=7000)),
}


def turn(messages, customer="Dois cortes e uma escova", history=(), pending=None):
    replies = iter(messages)
    calls = []

    def infer(stage, wire):
        calls.append(wire)
        if stage in ("generation", "correction"):
            return json.dumps(next(replies)), None
        data = json.loads(wire["input"][0]["content"])
        assert data["proposal"].strip() and data["trechos"]["1"] in data["proposal"]
        assert data["proposal"] not in str(wire["text"])
        claim = dict(
            category="oferta",
            excerpt=1,
            references=["price_proof"]
            if "price_proof" in data["evidence"]["sources"]
            else ["service:cut"],
            reason="Serviço publicado.",
            status="supported",
        )
        claims = [dict(claim, excerpt=int(i)) for i in data["trechos"]]
        return json.dumps(dict(company="salon", version="1", claims=claims, approved=True)), None

    row = run_turn(
        company="salon",
        version="1",
        facts=FACTS,
        voice={},
        history=history,
        message=customer,
        call=infer,
        intake=True,
        pending_request=pending,
    )
    return row, calls


@pytest.mark.parametrize("valid", [False, True])
def test_arithmetic_veto_and_literal_correction(valid):
    bad = dict(message="Fica R$ 33.", calculo=[["cut", "cut", "dry"]], pedido=None)
    fixed = bad | dict(message="Pra vocês fica R$ 270. Quer vir quando?")
    row, calls = turn([bad, fixed if valid else bad])
    assert len(calls) == 4
    assert "price_proof" not in calls[0]["instructions"]
    assert (
        json.loads(calls[1]["input"][0]["content"])["evidence"]["sources"]["price_proof"]["groups"][
            0
        ]["total_cents"]
        == 27000
    )
    assert (
        json.loads(calls[2]["input"][-1]["content"])["price_proof"]["groups"][0]["brl"] == "R$ 270"
    )
    assert row["final"] == (fixed["message"] if valid else None)
    assert row["status"] == ("approved" if valid else "review")
    if valid:
        assert row["reaudit"]["claims"][0]["excerpt"] == "Pra vocês fica R$ 270."


def test_invalid_sentence_cannot_authorize_delivery():
    evidence = dict(company="a", version="1", sources=FACTS)
    claim = dict(
        category="x", excerpt=3, references=["service:cut"], reason="x", status="supported"
    )
    with pytest.raises(ValueError, match="excerpt"):
        verify(
            json.dumps(dict(company="a", version="1", claims=[claim], approved=True)),
            "Uma frase. Duas.",
            evidence,
        )


def test_distinct_literal_options_and_partial_withdrawal():
    a = dict(
        servicos=["corte pra mim", "escova pra Bia"],
        dia="quinta",
        periodo="às 16h",
        profissional=None,
        alternativas=["sexta no mesmo horário"],
    )
    msg = "corte pra mim e escova pra Bia, quinta às 16h ou sexta no mesmo horário"
    env = dict(message="Vou pedir pra equipe conferir.", pedido=a, calculo=[])
    result, _ = turn([env], msg)
    saved = result["appointment"]
    assert saved["preferred_time"] == "às 16h · sexta no mesmo horário"
    assert saved["desired_service"] == "corte pra mim · escova pra Bia"
    next_turn, _ = turn(
        [
            dict(
                message="Só o seu fica R$ 100.",
                calculo=[["cut"]],
                pedido=a | dict(servicos=["corte pra mim"]),
            )
        ],
        "A Bia não vai. Quanto fica pra mim?",
        pending=saved,
    )
    assert next_turn["appointment"] == saved | {"desired_service": "corte pra mim"}
    fake = env | dict(pedido=a | dict(alternativas=["sábado às 15h"]))
    held, _ = turn([fake, fake], msg)
    assert not held["final"] and "appointment" not in held


def test_time_and_stale_basket_do_not_prompt_for_an_unsolicited_price():
    draft = dict(
        valores="sem_preco",
        message="Você consegue depois das 16?",
        calculo=[["cut"]],
        pedido=None,
    )
    row, calls = turn([draft, draft | dict(calculo=[])], "Quero cortar, só depois das 16.")
    feedback = json.loads(calls[2]["input"][-1]["content"])
    assert "price_proof" not in feedback
    assert "deixe calculo vazio" in feedback["correction"][0]["reason"]
    assert row["final"] == draft["message"] and row["reaudit"]["approved"]
    bad = draft | dict(message="Fica R$ 30.")
    row, calls = turn([bad, bad], "Quanto fica o corte?")
    assert row["status"] == "review" and not row["final"]
    assert "price_proof" in json.loads(calls[2]["input"][-1]["content"])


def test_explicit_quote_with_missing_currency_receives_the_verified_amount():
    draft = dict(valores="total", message="Fica 150.", calculo=[["cut"]], pedido=None)
    fixed = draft | dict(message="Fica R$ 100.")
    row, calls = turn([draft, fixed], "Quanto fica o corte?")
    feedback = json.loads(calls[2]["input"][-1]["content"])
    assert feedback["price_proof"]["groups"][0]["total_cents"] == 10000
    assert row["final"] == fixed["message"] and row["reaudit"]["approved"]


@pytest.mark.parametrize("scope", ["total", "comparacao_pedida"])
def test_quoted_components_require_an_itemized_request_or_their_own_group(scope):
    draft = dict(
        valores=scope,
        message="R$ 170 ao todo. A escova é R$ 70.",
        calculo=[["cut", "dry"]],
        pedido=None,
    )
    full = draft | dict(message="Os dois ficam R$ 170.")
    row, calls = turn([draft, full], "Até 200 consigo fazer os dois?")
    assert len(calls) == 4 and row["final"] == full["message"]
    assert row["calculation"]["original"]["error"]
    assert row["reaudit"]["approved"]
    asked = draft | dict(valores="separados_a_pedido")
    row, calls = turn([asked], "E quanto é só a escova, de tudo isso?")
    assert len(calls) == 2 and row["final"] == asked["message"]
    options = draft | dict(valores="comparacao_pedida", calculo=[["cut", "dry"], ["dry"]])
    row, calls = turn([options], "Quanto fica os dois ou só a escova?")
    assert len(calls) == 2 and row["final"] == options["message"]


@pytest.mark.parametrize("scope", ["consulta_atual", "consulta_do_pedido"])
def test_consultation_with_open_request_grants_no_operation(scope):
    request = dict(
        desired_service="corte",
        preferred_day="sexta",
        preferred_time="cedo",
        professional_preference=None,
    )
    data = dict(
        escopo=scope,
        valores="total",
        calculo=[["dry"]],
        message="Só a escova fica R$ 70.",
        pedido=dict(servicos=["escova"], dia="sexta", periodo="cedo", profissional=None),
    )
    row, calls = turn([data], "E só a escova?", pending=request)
    assert row["final"] == data["message"] and "appointment" not in row
    schema = calls[0]["text"]["format"]["schema"]
    assert schema["required"][0] == "escopo"
    assert schema["properties"]["escopo"]["type"] == "string"
    audit = json.loads(calls[1]["input"][0]["content"])
    assert "pedido" not in audit
    assert not audit["evidence"]["sources"]["capabilities"]["operations"]
    assert audit["evidence"]["sources"]["existing_request"] == request


def test_failed_change_can_be_reclassified_without_reusing_the_old_total():
    request = dict(
        desired_service="corte",
        preferred_day="sexta",
        preferred_time="cedo",
        professional_preference=None,
    )
    wrong = dict(
        escopo="alterar_pedido",
        valores="total",
        calculo=[["cut", "dry"]],
        message="Fica R$ 170.",
        pedido=dict(
            servicos=["o corte e uma escova"], dia="sexta", periodo="cedo", profissional=None
        ),
    )
    fresh = dict(
        escopo="consulta_atual",
        valores="total",
        calculo=[["dry"]],
        message="Fica R$ 70.",
        pedido=None,
    )
    row, calls = turn([wrong, fresh], "Quanto é uma escova?", pending=request)
    assert row["final"] == fresh["message"] and "appointment" not in row
    assert row["stages"][0]["validation"] == dict(appointment=True, price=False)
    assert "R$ 170" not in str(calls[2]["input"])
    assert not json.loads(calls[3]["input"][0]["content"])["evidence"]["sources"]["capabilities"][
        "operations"
    ]
    row, _ = turn([wrong, wrong], "Quanto é uma escova?", pending=request)
    assert row["status"] == "review" and "appointment" not in row


def test_explicit_update_is_still_validated_and_bound_to_the_proposal():
    request = dict(
        desired_service="corte",
        preferred_day="sexta",
        preferred_time="cedo",
        professional_preference=None,
    )
    change = dict(
        escopo="alterar_pedido",
        valores="sem_preco",
        calculo=[],
        message="Vou pedir pra equipe conferir os dois.",
        pedido=dict(servicos=["corte", "escova"], dia="sexta", periodo="cedo", profissional=None),
    )
    row, calls = turn([change], "Inclui a escova na sexta, por favor.", pending=request)
    assert row["appointment"] == request | dict(desired_service="corte · escova")
    assert json.loads(calls[1]["input"][0]["content"])["pedido"] == row["appointment"]
