"""Structured facts must be independent of the author's voice."""

import pytest
from test_agenda52 import request
from test_luna_free73 import OK, PLAN
from test_luna_free73 import protocol as free_protocol
from test_luna_offer59 import Thursday
from test_luna_review52 import answer, data, run, vote

from rj_studio_ai.livia_pg import agenda52

pytestmark = pytest.mark.usefixtures("protocol")
protocol = free_protocol


def fields(wire):
    return wire["text"]["format"]["schema"]["properties"]


def test_service_is_not_a_slot_and_old_receipt_is_not_an_operation():
    row, calls = run(
        PLAN,
        vote("customer"),
        repair=answer("Que tal aproveitar o comprimento?"),
        again=dict(approved=True, issue=None, quotes=[]),
    )
    assert row["final"] == row["original"]
    assert fields(calls["correction"])["shown"]["maxItems"] == 0
    assert "reported" not in fields(calls["reaudit"])
    assert data(calls["reaudit"])["operation_now"] is None


def test_only_offers_from_this_query_can_be_selected():
    row, calls = run(
        PLAN | dict(agenda=request("slots", services=["iris", "verb"], day="2027-01-07")),
        vote("customer"),
        tools=Thursday(),
        repair=dict(message="Tenho quinta de manhã, às nove.", shown=["early"], quoted=[]),
        again=OK,
    )
    assert row["shown"] == ["early"] and row["status"] == "approved"
    assert fields(calls["correction"])["shown"]["items"]["enum"] == ["early"]
    assert "reported" not in fields(calls["reaudit"])


@pytest.mark.parametrize(
    "quoted,excerpt,attributed",
    [
        (["1xiris=6300"], "sessenta e três", True),
        ([], "sessenta e três", False),
        (["1xiris=6300"], "preço do catálogo", False),
    ],
)
def test_only_independent_price_evidence_feeds_crm(quoted, excerpt, attributed):
    text = "Dá sessenta e três no total 😊"
    row, calls = run(
        PLAN | dict(groups=[["iris"]], quote_subject="self"),
        vote("customer"),
        repair=answer(text) | dict(quoted=quoted),
        again=OK | dict(quotes=[dict(ref="1xiris=6300", cents=6300, excerpt=excerpt)]),
    )
    assert row["final"] == row["original"] == text
    assert "quoted" not in data(calls["reaudit"])["proposal"]
    assert bool(row.get("quote")) is attributed


def test_comparison_keeps_composition_independent_of_word_order():
    text = "O design sai por 63 reais e a coloração por 137, uma diferença de 74."
    first, second = "1xiris=6300", "1xverb=13700"
    row, calls = run(
        PLAN | dict(groups=[["verb"], ["iris"]], quote_subject="self"),
        vote("customer"),
        repair=answer(text) | dict(quoted=[second, first]),
        again=OK
        | dict(
            quotes=[
                dict(ref=first, cents=6300, excerpt="63 reais"),
                dict(ref=second, cents=13700, excerpt="137"),
            ]
        ),
    )
    assert row["final"] == text
    assert [item["total"] for item in row["quote"]] == [6300, 13700]
    assert fields(calls["correction"])["quoted"]["items"]["enum"] == [second, first]
    quote = calls["reaudit"]["text"]["format"]["schema"]["$defs"]["Quotation"]
    assert quote["properties"]["ref"]["enum"] == [second, first]
    assert [p["ref"] for p in data(calls["reaudit"])["prices"]] == [second, first]


class Lost:
    current = True

    def run(self, fn, *args):
        if fn == agenda52.context:
            return dict(
                offers=[],
                unavailable_offers=[dict(day="2027-01-07", arrival="09:00", services=["iris"])],
            )
        assert fn == agenda52.carry
        assert args[1] == [] and args[3] == []
        return True

    def execute(self, *args):
        raise AssertionError("no operation may survive the veto")


@pytest.mark.parametrize("approved", [True, False])
def test_lost_choice_can_be_explained_after_plan_veto(approved):
    text = "Esse horário não está mais livre. Consigo olhar outro pra você?"
    review = OK if approved else OK | dict(approved=False, issue="sem prova")
    row, calls = run(
        PLAN | dict(agenda=None),
        vote("customer", "agenda", issue="perdeu a vaga"),
        tools=Lost(),
        repair=answer(text),
        again=review,
    )
    assert len(calls) == 4 and not row["audit"]["approved"]
    assert row["effects_denied"] and not row["events"]
    assert data(calls["correction"])["effects_denied"] is True
    assert row["final"] == (text if approved else None)


def test_lost_choice_does_not_discard_a_contact_refusal():
    from test_luna_decisions54 import event

    row, calls = run(
        PLAN | dict(agenda=None, events=[event("refuse", None)]),
        vote("customer", "agenda", issue="vaga perdida", decisions={"e0": "customer_decision"}),
        message="Pode marcar. E por favor não quero receber mais ofertas.",
        tools=Lost(),
        repair=answer("Esse horário acabou de ficar indisponível."),
        again=OK,
    )
    assert row["status"] == "approved" and row["effects_denied"]
    assert data(calls["correction"])["reading"]["events"] == []
    assert row["events"][0]["kind"] == "refuse"


def test_contact_or_authorization_veto_is_still_final():
    row, calls = run(
        PLAN | dict(agenda=None),
        vote("customer", "agenda", issue="sem autorização", authorized=False),
        tools=Lost(),
    )
    assert len(calls) == 2 and row["final"] is None
