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
