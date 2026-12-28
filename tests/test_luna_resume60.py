"""Development R01, minimized counterexamples with synthetic names and figures."""

from contextlib import nullcontext
from types import SimpleNamespace

import pytest
from test_luna_conditional54 import PROOF, REVIEW, Desk, action
from test_luna_decisions54 import event
from test_luna_review52 import answer, reading, run, service, vote

from rj_studio_ai.livia_pg import agenda52, dialogue, team_review


@pytest.fixture(autouse=True)
def contextual(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")


def test_team_reply_is_available_only_when_supplied():
    for decision in (None, {"service": "iris"}):
        context = dict(timeline={})
        if decision:
            context["human_decision"] = decision
        wire = dialogue.wire("reading52", dialogue.Internal, "", context)
        schema = wire["text"]["format"]["schema"]
        kinds = schema["$defs"]["Event"]["properties"]["kind"]["enum"]
        assert ("use_decision" in kinds) == bool(decision)
        assert "consultation" in kinds and "choose" in kinds
    forged = SimpleNamespace(**event("use_decision"))
    with pytest.raises(ValueError, match="decision_expired"):
        team_review.scope([forged], {"service:iris": {}})


@pytest.mark.parametrize("declared", ["Maíra Sá", "Outra Pessoa", None])
def test_provisional_identity_is_scoped_and_must_still_be_current(monkeypatch, declared):
    cal = SimpleNamespace(customer=None, person="profile", declared=lambda: declared)
    store = SimpleNamespace(journal=SimpleNamespace(lock=nullcontext()), _connect=nullcontext)
    monkeypatch.setattr(agenda52, "_Calendar", lambda *_: cal)
    result = agenda52.matches_linked_customer(
        store, SimpleNamespace(inbound_message_id=1), "maíra sá"
    )
    assert result == (declared == "Maíra Sá")


@pytest.mark.parametrize("same,consent", [(True, True), (False, True), (True, False)])
def test_a_redundant_identity_cannot_grant_or_block_a_booking(same, consent):
    class Existing(Desk):
        def run(self, fn, *args):
            if fn == agenda52.matches_linked_customer:
                return same
            state = super().run(fn, *args)
            if fn == agenda52.context:
                state["identity"] = dict(full_name_on_file=True, source="declared_contact")
            return state

    desk = Existing(PROOF)
    proposal = reading(
        "Prontinho, ficou marcado!",
        introduction=dict(value="Maíra Sá", value_source="customer"),
        events=[event("choose")],
        agenda=action(),
    )
    row, calls = run(
        proposal,
        REVIEW
        | dict(
            authorized=consent,
            references=[*REVIEW["references"], "h0"],
            identity_echo_review=dict(source="h0", name="maíra sá", customer="same_holder"),
        ),
        tools=desk,
        message="isso, pode fechar",
        history=[
            dict(role="user", content="Sou maíra sá, quero design"),
            dict(role="assistant", content="Tem às 9h, posso reservar?"),
        ],
        repair=answer("Posso conferir pra você."),
        again=vote("customer"),
    )
    if not same:
        assert row["failure"] == "name_origin" and "audit" not in calls
        assert not desk.calls
        return
    assert row["identity_echo_ignored"] and [e["kind"] for e in row["events"]] == ["choose"]
    if consent:
        assert desk.calls == [("book", True)] and row["receipt_reported"] and len(calls) == 2
    else:
        assert not desk.calls and not row.get("receipt_reported")


FACTS = {
    "service:base": service("base", "Design", 7600),
    "service:extra": service("extra", "Finalização", 3900),
}


@pytest.mark.parametrize("unit,exact", [(7600, True), (7500, False)])
def test_cited_standalone_unit_and_total_can_share_a_service(unit, exact):
    group = dialogue.calculate([["base", "extra"]], FACTS)
    ballot = vote(
        "prices",
        "customer",
        "service:base",
        claims=[("price", "prices"), ("price", "service:base"), ("customer_amount", "customer")],
        quoted=[0],
        budget=dict(
            basis=[0],
            reference="customer",
            limit_cents=11000,
            roles=["price", "shortfall", "price"],
        ),
    )
    prices = dialogue.price_proof(ballot, FACTS, group, [11500, 500, unit])
    assert len(prices) == (2 if exact else 1)
    evidence = dict(FACTS, calculations=group, customer="mudei o limite pra 110")
    err = dialogue.price_error(
        f"Os dois ficam R$ 115. Passa R$ 5. Só o design fica R$ {unit // 100}.",
        prices,
        set(ballot["references"]),
        ballot,
        evidence,
    )
    assert bool(err) != exact


@pytest.mark.parametrize(
    "change", [{"personal": True}, {"status": "inactive"}, {"availability": "consult"}]
)
def test_a_repeated_item_must_have_an_independent_public_price(change):
    primary = dialogue.calculate([["base", "extra"]], FACTS)
    context = FACTS | {"service:base": FACTS["service:base"] | change}
    check = vote("prices", "service:base", claims=[("price", "service:base")])
    assert dialogue.price_proof(check, context, primary, [11500, 7600]) == primary
    assert dialogue.price_proof(vote("prices"), FACTS, primary, [11500, 7600]) == primary
