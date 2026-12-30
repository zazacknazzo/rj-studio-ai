"""A scheduling decision, a changed request and contact consent are independent."""

from types import SimpleNamespace

import pytest

pytest.importorskip("psycopg")
from test_crm52 import box as inbox
from test_crm52 import change
from test_crm52 import crm_company as company
from test_luna_crm77 import BODY, PG, SERVICES, batch, event
from test_luna_decisions54 import event as proposal
from test_luna_free73 import OK, PLAN
from test_luna_free73 import protocol as free_protocol
from test_luna_review52 import answer, run, vote

from rj_studio_ai.livia_pg import crm52, crm_leads, crm_turn, dialogue

protocol = free_protocol
box = inbox
crm_company = company


def store(previous=None, *, task=False):
    def execute(sql, args):
        if "care_tasks" in sql:
            assert "review" in sql
            result = (1,) if task else None
        elif "private_turns" in sql:
            result = (previous,) if previous else None
        elif "SELECT inbound" in sql:
            result = (2, "owner", None)
        else:
            assert "SELECT result" in sql
            result = (dict(blocked=["hair"], hold=["nail"], withdrawn=["hair"]),)
        return SimpleNamespace(fetchone=lambda: result)

    return SimpleNamespace(execute=execute)


def interrupted(*events):
    raw = [e.model_dump() for e in events]
    return dict(
        status="superseded",
        free_crm=True,
        events=raw,
        reading=dict(agenda=dict(op="book", subject="self"), events=raw),
    )


def test_interrupted_booking_can_only_preserve_restrictions_without_a_return():
    previous = interrupted(event("choose", "cut"))
    current = {"cut": dict(stage="quoted")}

    def prior(db, free=True):
        return crm_turn._prior(db, "thread", 3, "owner", current, free_crm=free)

    assert prior(store(previous)) == dict(blocked=["hair"], hold=["nail"], withdrawn=["hair"])
    assert "*" in prior(store(previous), False)["hold"]
    assert "*" in prior(store(previous, task=True))["hold"]
    for row in [
        None,
        dict(previous, status="technical"),
        dict(previous, free_crm=False),
        dict(previous, audit=dict(contact=False, suspend=False)),
        interrupted(event("refuse")),
        interrupted(event("callback", "cut")),
        interrupted(event("withdraw", "cut")),
    ]:
        assert "*" in prior(store(row))["hold"]
    current["cut"].update(stage="requested")
    assert "*" in prior(store(previous))["hold"]


def test_a_denied_effect_may_not_suppress_an_existing_callback_or_create_one():
    client = batch()
    vote = dict(approved=False, contact=True, suspend=False, references=["customer"])

    def check(*events, db=None, without_action=False, **override):
        row = dict(interrupted(*events), status="review")
        if without_action:
            row["reading"]["agenda"] = None
        return crm52._no_contact_decision(db or store(), client, row, events, vote | override)

    assert check()
    accepted = dict(
        without_action=True, references=["agenda"], approved=True, authorized=True, coherent=True
    )
    assert not check(**dict(accepted, without_action=False))
    assert check(**accepted)
    assert check(**dict(accepted, coherent=False))
    assert not check(**dict(accepted, authorized=False))
    assert not check(db=store(task=True), **accepted)
    assert not check(event("refuse"), **accepted)
    assert check(event("supersede", "hair"), event("replace", "cut"))
    assert not check(event("refuse"))
    assert not check(event("callback", "cut"))
    assert not check(event("uncertain"))
    assert not check(event("choose", "cut", subject="other"))
    assert not check(db=store(task=True))
    assert not check(suspend=True)
    assert not check(contact=False)
    client.prior["generic"] = dict(due="2031-03-11")
    assert not check()


def lead(stage="quoted", **more):
    return dict(automatic=True, service="cut", stage=stage, version=2, **more)


def test_change_is_limited_to_an_explicit_pair_of_automatic_opportunities(monkeypatch):
    client = batch(blocked=["nail"])
    client.current.update(cut=lead(), nail=lead("requested", action="Ligar"))
    writes = {}
    monkeypatch.setattr(
        crm_leads, "put", lambda db, entry: writes.update({entry["service"]: entry})
    )
    source = event("supersede", "cut")
    target = event("replace", "hair")
    for events in (
        [source],
        [source, event("replace", "cut")],
        [event("supersede", "hair"), target],
    ):
        assert not crm52._changed_request(
            client.current, {e.service: [e] for e in events}, SERVICES
        )
    pair = {"cut": [source], "hair": [target]}
    for old in [lead("requested"), lead(action="manual"), dict(lead(), automatic=False)]:
        assert not crm52._changed_request({"cut": old}, pair, SERVICES)
    client.current.pop("nail")
    outcome = crm52._commercial(
        None, client, SERVICES, [source, target], approved=True, contact=True, booked=set()
    )
    assert writes["cut"]["superseded"] and writes["cut"]["stage"] == "lost"
    assert writes["hair"]["stage"] == "interest"
    assert outcome["blocked"] == ["nail"] and not outcome["withdrawn"]
    assert not outcome["hold"]


def test_postponement_is_a_group_event_not_an_objection_to_each_price():
    client = batch()
    client.current.update(cut=lead(), hair=dict(lead(), service="hair"))
    deferred = event("defer", value="price")

    def apply():
        return crm52._commercial(
            None, client, SERVICES, [deferred], approved=True, contact=True, booked=set()
        )

    policy = apply()
    assert policy["events"] == [
        dict(kind="defer", service="*", reason="price", offset=0, length=len(BODY))
    ]
    assert not any(policy[k] for k in ["blocked", "withdrawn", "hold", "generic"])
    client.current["cut"].update(stage="requested")
    assert apply()["hold"] == ["cut"]
    assert dialogue.decision_scopes(interrupted(deferred, event("supersede", "cut"))) == dict(
        e0="customer_decision", e1="customer_decision"
    )


@pytest.mark.parametrize("decision", ["unclear", "customer_decision"])
@pytest.mark.parametrize("kind", ["supersede", "defer"])
def test_free_protocol_requires_a_specific_verdict_before_the_crm_effect(kind, decision):
    events = (
        [proposal("supersede"), proposal("replace", "verb")]
        if kind == "supersede"
        else [dict(proposal("defer", None), value="price")]
    )
    reply = "Vou deixar a escolha com você."
    row, calls = run(
        dict(PLAN, events=events),
        vote("customer", can_answer_without_action=True, decisions=dict(e0=decision)),
        message="Prefiro a coloração no lugar do design."
        if kind == "supersede"
        else "Achei caro, vou pensar.",
        repair=answer(reply),
        again=OK,
    )
    categories = calls["generation"]["text"]["format"]["schema"]["$defs"]["Event"]["properties"][
        "kind"
    ]["enum"]
    assert kind in categories
    assert calls["audit"]["text"]["format"]["schema"]["properties"]["decisions"]["required"] == [
        "e0"
    ]
    assert row["free_crm"] and row["final"] == reply
    assert bool(row.get("effects_denied")) == (decision == "unclear")


@pytest.mark.parametrize("disputed", [False, True])
def test_disputed_sale_does_not_mute_verified_opt_out(disputed):
    row, calls = run(
        dict(PLAN, events=[proposal("withdraw"), proposal("refuse", None)]),
        vote(
            "customer",
            can_answer_without_action=True,
            decisions=dict(e0="selection_only", e1="unclear" if disputed else "customer_decision"),
        ),
        message="Vou deixar para depois. Não me procure.",
        repair=answer("Tudo bem!"),
        again=OK,
    )
    assert row["effects_denied"]
    if disputed:
        assert not row["final"] and "correction" not in calls
    else:
        assert row["commercial_read_only"] and row["final"] == "Tudo bem!"
        assert row["events"][1]["kind"] == "refuse" and row["events"][1]["service"] is None


def test_rate_limited_read_is_not_a_callback_decision():
    client = batch()
    vote = dict(
        approved=True,
        authorized=True,
        coherent=True,
        contact=True,
        suspend=False,
        references=["customer"],
    )

    def neutral(op, event_kind, db=None, **override):
        events = [event(event_kind, "cut")]
        row = dict(interrupted(*events), status="technical", failure="provider_rate_limit")
        row["reading"]["agenda"]["op"] = op
        return crm52._no_contact_decision(db or store(), client, row, events, vote | override)

    assert neutral("slots", "query")
    assert not neutral("slots", "query", store(task=True))
    assert not neutral("list", "refuse")
    assert not neutral("slots", "callback")
    assert not neutral("slots", "query", authorized=False)
    assert not neutral("book", "query")


def test_free_price_comparison_does_not_invent_commercial_authority():
    row = dict(free_crm=True, quoted_for="self", reply_review=dict(approved=True))
    assert not crm52._needs_quote_query(row, [], "nail")
    assert not crm52._needs_quote_query(row, [event("introduction")], "nail")
    assert not crm52._needs_quote_query(row, [event("query", "hair")], "nail")
    assert crm52._needs_quote_query(row, [event("interest", "nail", condition="agenda")], "nail")
    assert crm52._needs_quote_query(dict(row, free_crm=False), [], "nail")


@pytest.mark.parametrize("companion", ["choose", "replace", "refuse", "callback"])
def test_only_an_orphaned_substitution_is_inert_before_booking_review(companion):
    from rj_studio_ai.livia_pg import free_plan

    job = SimpleNamespace(op="book", offer="choice", services=["hair"], subject="self")
    old = event("supersede", "nail")
    other = event(companion, "hair")
    original = [old, other]
    retained = free_plan.current_events(original, job, {})
    assert retained == (original if companion == "replace" else [other])
    assert len(original) == 2


@pytest.mark.parametrize(
    "override", [dict(service="hair"), dict(condition="x"), dict(subject="other")]
)
def test_supersession_under_conditions_or_same_service_still_reaches_review(override):
    from rj_studio_ai.livia_pg import free_plan

    job = SimpleNamespace(op="book", offer="choice", services=["hair"], subject="self")
    original = [event("supersede", "nail").model_copy(update=override)]
    assert free_plan.current_events(original, job, {}) == original


@PG
@pytest.mark.parametrize("inquiry", [True, False])
def test_real_card_only_creates_the_requested_interest_from_a_comparison(box, inquiry):
    requested = [change("query", "cut")] if inquiry else []
    row = box.receive("Quero comparar o preço dos dois.", *requested)
    row.update(
        free_crm=True,
        quoted_for="self",
        quote=[dict(items=[dict(service="cut"), dict(service="nail")])],
        reply_review=dict(approved=True, quote_subject="self"),
    )
    box.apply()
    expected = ["cut"] if inquiry else []
    assert row["quote_subjects"] == expected and sorted(box.active()) == expected
    assert not box.callbacks()


def test_quote_only_fills_missing_amount_on_existing_owner_demand():
    row = dict(
        free_crm=True,
        quoted_for="self",
        shown=["option"],
        quote=[dict(items=[dict(service="cut"), dict(service="hair")])],
        reply_review=dict(approved=True, quote_subject="self", quotes=[dict(ref="price")]),
    )
    current = dict(cut=lead("interest", cents=None), hair=lead("quoted", cents=5000))
    test = crm52._existing_quote_targets
    assert test(row, [], current) == {"cut"}
    for incompatible in (
        dict(shown=[]),
        dict(free_crm=False),
        dict(quoted_for="unknown"),
        dict(reply_review=dict(approved=False)),
    ):
        assert not test(row | incompatible, [], current)
    assert not test(row, [event("withdraw", "cut")], current)
    assert not test(row, [], dict(cut=current["cut"]))
    for override in (
        dict(automatic=False),
        dict(visit="prev"),
        dict(cents=0),
        dict(action="call"),
        dict(due="tomorrow"),
    ):
        assert not test(row, [], dict(current, cut=current["cut"] | override))


@PG
def test_no_event_price_binding_waits_for_delivery_and_does_not_reopen_leads(box):
    box.turn("Quero corte.", change("interest", "cut"))
    before = box.active()["cut"]
    row = box.receive("Quanto vai custar?")
    row.update(
        free_crm=True,
        quoted_for="self",
        shown=["choice"],
        final="Preço conferido",
        quote=[dict(items=[dict(service="cut", kind="fixed", unit=9500, qty=1)])],
        reply_review=dict(approved=True, quote_subject="self", quotes=[dict(ref="price")]),
        version=str(box.store.profile.version),
    )
    box.apply()
    assert row["quote_subjects"] == ["cut"] and not row["events"]
    with box.store._connect() as db:
        assert crm_leads.bind_quote(db, box.inbound, row)["leads"] == {
            "cut": [before["id"], before["version"]]
        }
    assert box.active() == {"cut": before} and not box.callbacks()
