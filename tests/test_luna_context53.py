"""D33. Contrast meanings without lexical routing in the contextual engine."""

import pytest
from test_luna_review52 import answer, reading, run, vote

from rj_studio_ai.livia_pg import dialogue


@pytest.fixture(autouse=True)
def contextual(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")


@pytest.mark.parametrize(
    "reply",
    ["Os lugares que faltam são 12.", "Ficam 14 no grupo.", "O valor é 180,25 g."],
)
def test_plain_counts_never_become_quotes(reply):
    row, _ = run(reading(reply), vote("customer"))
    assert row["final"] == reply and not row.get("quote")


def test_explicit_unbound_monetary_claim_needs_proof():
    reply = "Consigo fazer por sessenta."
    denied = vote("customer", unverified_money=True)
    row, wires = run(
        reading(reply),
        denied,
        repair=answer("Vou conferir."),
        again=vote("customer", unverified_money=False),
    )
    assert row["final"] == "Vou conferir." and not row.get("quote")
    assert "unverified_money" in wires["audit"]["text"]["format"]["schema"]["required"]


def test_explicit_brl_cannot_be_waived_by_a_vote():
    yes = vote("customer", unverified_money=False)
    for reply in ("R$ 75.", "Setenta e cinco reais."):
        row, _ = run(reading(reply), yes, repair=answer(reply), again=yes)
        assert not row["final"]


def test_message_is_not_reinterpreted_by_the_legacy_money_reader(monkeypatch):
    from rj_studio_ai.livia_pg import money

    class NotAllowed:
        def search(self, text):
            pytest.fail("Legacy prose classifier consulted")

    monkeypatch.setattr(money, "_PRICE", NotAllowed())
    assert dialogue.customer_amounts({"customer": "Tenho 125 para duas pessoas."}, "customer") == {
        12500
    }
    row, _ = run(reading("São 3 opções."), vote("customer"))
    assert row["final"]


def test_calendar_identity_is_bound_once_and_never_retyped():
    wire = dialogue.wire("reading52", dialogue.Internal, dialogue.AUTHOR, {"timeline": {}})
    schema = wire["text"]["format"]["schema"]
    assert "name" not in schema["$defs"]["Request"]["properties"]
    assert "name" not in schema["$defs"]["Request"]["required"]


def test_specific_denial_dominates_an_inconsistent_favorable_general_vote():
    event = dict(
        kind="consultation",
        service="iris",
        subject="self",
        value="Disponibilizam teste?",
        field=None,
        condition=None,
        when=None,
    )
    plan = reading("Deixei a pergunta na fila.", intake=None, events=[event])
    row, calls = run(
        plan,
        vote("consultation", consultation_authorized=False, claims=[("operation", "consultation")]),
        message="Quanto custa o design?",
        intake=True,
        repair=answer("O design custa R$ 63."),
        again=vote("service:iris", claims=[("price", "service:iris")]),
    )
    assert row["final"] == "O design custa R$ 63." and not row.get("consultation")
    assert row["effects_denied"] and not row.get("internal_question")
    assert len(calls) == 4


@pytest.mark.parametrize("source", ["R$ 45 mil", "R$ 45,50 mil", "45 mil reais", "45 mil"])
def test_mixed_numeric_scale_never_proves_a_partial_price_or_budget(source):
    from rj_studio_ai.livia_pg.money import currency_amounts, source_amounts

    assert not source_amounts(source)
    assert currency_amounts(source) is None
    assert currency_amounts("Quarenta e cinco mil reais.") == [4500000]
    assert currency_amounts("R$ 45.000,00") == [4500000]


def past_case(*, subject="self", ref="h1", receipts=None, audit=None, query=False):
    from test_luna_review52 import FACTS

    stamps = ["2026-12-09 17:05", "2026-12-09 17:06"]
    if receipts is None:
        receipts = [dict(stamp=stamps[0], delivered=stamps[1], service="iris", cents=39550)]
    facts = FACTS | {
        "service:iris": dict(
            id="iris", name="Design", availability="consult", price=dict(kind="consult")
        ),
        "past_estimates": receipts,
    }
    history = [
        dict(role="user", content="Tenho quatrocentos reais. A equipe respondeu?"),
        dict(role="assistant", content="A proposta é de R$ 395,50, sob avaliação."),
    ]
    draft = (
        "Dos R$ 400 sobrariam R$ 4,50 com a proposta de R$ 395,50. A coloração avulsa custa R$ 137."
    )
    return run(
        reading(
            draft,
            groups=[["iris"], ["verb"]],
            quote_subject=subject,
            refs=["customer", ref],
            events=[
                dict(
                    kind="query",
                    service="verb",
                    subject="self",
                    when=None,
                    condition=None,
                    field=None,
                    value=None,
                )
            ]
            if query
            else [],
        ),
        audit
        or vote(
            "prices",
            "past_estimates",
            "h1",
            "h0",
            historical_only=True,
            claims=[("price", "prices"), ("customer_amount", "h0")],
            quoted=[0, 1],
            budget=dict(
                roles=["limit", "balance", "price", "price"], limit_cents=40000, reference="h0"
            ),
        ),
        message="Quanto fica sobrando? E a coloração sozinha?",
        repair=answer("A coloração custa R$ 137."),
        again=vote("prices", claims=[("price", "prices")], quoted=[0]),
        history=history,
        timestamps=stamps,
        facts=facts,
    )


@pytest.mark.parametrize("query", [False, True])
def test_past_receipt_supports_arithmetic_but_only_new_offer_is_quoted(query):
    from test_luna_review52 import data

    row, calls = past_case(query=query)
    assert row["final"] == row["original"] and row["final"] and len(calls) == 2, row
    assert data(calls["audit"])["prices"][0]["historical_reference"] == "h1"
    assert data(calls["generation"])["service:iris"]["availability"] == "consult"
    assert [item["total"] for item in row["quote"]] == [13700]


@pytest.mark.parametrize(
    "args",
    [
        dict(ref="h0"),
        dict(subject="other"),
        dict(subject="unknown"),
        dict(receipts=[]),
        dict(
            receipts=[
                dict(
                    stamp="2026-12-09 17:06",
                    delivered="2026-12-09 17:05",
                    service="iris",
                    cents=39550,
                )
            ]
        ),
        dict(
            receipts=[
                dict(
                    stamp="2026-12-09 17:05", delivered="2026-12-09 17:06", service="iris", cents=v
                )
                for v in (39550, 9000)
            ]
        ),
    ],
)
def test_unbound_estimate_cannot_hide_a_published_price(args):
    from test_luna_review52 import data

    row, calls = past_case(**args, audit=vote("prices", "customer", issue="Falta a proposta."))
    assert row["final"] == "A coloração custa R$ 137.", row
    assert [item["total"] for item in row["quote"]] == [13700]
    assert data(calls["audit"])["unpriced_groups"] == [["iris"]]
    assert data(calls["audit"])["prices"][0]["total_cents"] == 13700


def test_past_estimate_cannot_be_renewed_by_a_general_vote():
    row, _ = past_case(
        audit=vote(
            "prices",
            "h1",
            claims=[("price", "prices")],
            quoted=[0, 1],
            budget=dict(
                roles=["limit", "balance", "price", "price"], limit_cents=40000, reference="h0"
            ),
        )
    )
    assert row["final"] is None and not row.get("quote")


def test_difference_is_also_bound_to_historical_scope():
    vote_data = vote("prices", differences=[dict(first=0, second=1, position=0)])
    evidence = dict(
        calculations=[dict(total_cents=7200, historical_reference="h5"), dict(total_cents=8120)]
    )
    assert dialogue.price_error("R$ 9,20", [], {"prices"}, vote_data, evidence)
    vote_data["historical_only"] = True
    assert not dialogue.price_error("R$ 9,20", [], {"prices"}, vote_data, evidence)
    assert dialogue.price_error("R$ 9,19", [], {"prices"}, vote_data, evidence)


@pytest.mark.parametrize("clear", [True, False, None])
def test_rejected_update_requires_an_answer_after_the_result_and_a_specific_vote(clear):
    from test_luna_evidence53 import WEIGHT, measurement
    from test_luna_review52 import FACTS, data

    original = "Certo, o peso passou para 180 g."
    text = "Corrige pra 180."
    plan = reading(original, events=[measurement("180")], intake=None)
    check = vote("customer", "field_unverified", claims=[("continuity", "customer")])
    fresh = "Ainda está 80 g na ficha. Qual é a unidade dos 180?"
    row, calls = run(
        plan,
        check,
        message=text,
        intake=True,
        facts=dict(FACTS, care_context=dict(fields=[dict(WEIGHT, value="80", unit="g")])),
        repair=answer(fresh if clear else original),
        again=dict(check, refusals_respected=clear),
    )
    assert len(calls) == 4 and data(calls["audit"])["phase"] == "plan"
    assert "refusals_respected" in calls["reaudit"]["text"]["format"]["schema"]["required"]
    assert original not in str(data(calls["correction"]))
    assert row["final"] == (fresh if clear else None)
    assert not row.get("field_updates")


@pytest.mark.parametrize(
    "parts,ok",
    [
        ([1, 0], True),
        ([0, 1], False),
        ([0, 0], False),
        ([1], False),
        ([0, 2], False),
        (None, False),
    ],
)
def test_price_display_order_is_verified_without_moving_services(parts, ok):
    from test_luna_review52 import FACTS, service

    facts = FACTS | {"service:solo": service("solo", "Outro", 4200)}
    phrase = (
        "Com R$ 155, a coloração de R$ 137 e o design de R$ 63 juntos "
        "saem por R$ 200. Outro custa R$ 42."
    )
    plan = reading(phrase, groups=[["iris", "verb"], ["solo"]])
    ballot = vote(
        "customer",
        "prices",
        claims=[("price", "prices")],
        quoted=[0, 1],
        budget=dict(
            roles=["limit", "price", "price", "price", "price"],
            reference="customer",
            limit_cents=15500,
        ),
        part_order=[dict(group=0, parts=parts)] if parts is not None else None,
    )
    row, _ = run(
        plan, ballot, repair=answer(phrase), again=ballot, facts=facts, message="Tenho 155 reais."
    )
    assert bool(row["final"]) is ok, row
    if ok:
        assert [p["unit"] for p in row["quote"][0]["items"]] == [6300, 13700]
        assert [q["total"] for q in row["quote"]] == [20000, 4200]
    else:
        assert not row.get("quote")


@pytest.mark.parametrize(
    "hours,duplicate,allowed", [(2, False, True), (25, False, False), (1, True, False)]
)
def test_reference_cannot_renew_the_age_of_a_provisional_name(hours, duplicate, allowed):
    from datetime import UTC, datetime, timedelta

    from rj_studio_ai.livia_pg import crm52

    display = "Júlia Morais"
    stamp = (datetime.now(UTC) - timedelta(hours=hours)).strftime(crm52._STAMP)
    timeline = {"h0": stamp, "h1": stamp if duplicate else None}
    source = {"h0": dict(role="user", content=display)}
    value = crm52.Event(
        kind="introduction",
        subject="self",
        quote="Agende.",
        value=display,
        field=None,
        condition=None,
        when=None,
        service=None,
        value_source="h0",
    )
    if allowed:
        proof = dialogue.identity_reference([value], source, timeline, "UTC")
        assert crm52.named(value, proof)
        assert datetime.fromisoformat(proof["declared_at"]).strftime(crm52._STAMP) == stamp
    else:
        with pytest.raises(ValueError, match="name_origin"):
            dialogue.identity_reference([value], source, timeline, "UTC")


def test_continuation_gets_the_current_status_of_a_staff_reply():
    from test_luna_evidence53 import measurement
    from test_luna_review52 import FACTS, data

    reply = "A equipe estimou R$ 318,50, sujeito à avaliação presencial."
    approved = dict(service="iris", question="É possível?", answer="Após avaliação.", cents=31850)
    plan = reading(
        "",
        intake=None,
        groups=[["iris"]],
        events=[measurement(None, field=None, kind="use_decision", service="iris")],
    )
    row, wires = run(
        plan,
        vote("customer", "human_decision"),
        facts=dict(FACTS, human_decision=approved),
        intake=True,
        repair=answer(reply),
        again=vote("human_decision", "prices", claims=[("price", "prices")]),
    )
    assert row["final"] == reply
    for stage in ("audit", "correction", "reaudit"):
        info = data(wires[stage])
        assert info["human_decision"]["status"] == "answered" and "pending_consultation" not in info
        assert info["human_decision"]["answer"] == approved["answer"]
    assert row["quote"][0]["total"] == 31850


@pytest.mark.parametrize(
    "citation",
    [
        "general",
        "operation",
        "none",
        "price",
        "no_effect",
        "privacy",
        "fact",
        "continuity",
        "customer_amount",
    ],
)
def test_internal_question_needs_specific_independent_proof_in_both_votes(citation):
    from rj_studio_ai.livia_pg import crm52, team_review

    question = crm52.Event(
        kind="consultation",
        subject="self",
        service="iris",
        quote="Pode perguntar?",
        value="Há teste?",
        when=None,
        condition=None,
        field=None,
    )
    proof = vote("consultation", consultation_authorized=True, suspend=False)
    refs = ["customer", "field_unverified"]
    if citation == "general":
        refs.append("consultation")
    claims = [] if citation in {"general", "none"} else [(citation, "consultation")]
    check = vote(*refs, claims=claims, consultation_authorized=True, suspend=False)
    expected = citation in {"general", "operation"}
    for stage in ("audit", "reaudit"):
        row = dict(audit=proof, reaudit=proof)
        row[stage] = check
        assert team_review.independent([question], row) is expected
        for flag in ("contact", "authorized", "consultation_authorized", "suspend"):
            row[stage] = check | {flag: not check[flag]}
            assert not team_review.independent([question], row)
