"""A cancellation concerns one visit. Commercial decisions retain their own scope."""

import pytest
from test_agenda52 import request
from test_luna_check_status54 import Pending
from test_luna_decisions54 import event
from test_luna_review52 import data, reading, run, vote

from rj_studio_ai.livia_pg import agenda52


class Calendar(Pending):
    def __init__(self, services):
        super().__init__("cancel")
        self.stages = [dict(id=k, at=f"{hour}:00") for hour, k in enumerate(services, 10)]

    def run(self, fn, *args):
        result = super().run(fn, *args)
        if fn == agenda52.context:
            result["visits"][0]["stages"] = self.stages
        return result

    def execute(self, job, approved):
        proof = super().execute(job, approved)
        proof["options"][0].update(stages=self.stages, finish="12:00")
        return proof


@pytest.fixture(autouse=True)
def contextual(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")


def check(services, events, *, before=None, after=None, status="ask_cancel"):
    desk = Calendar(services)
    row, calls = run(
        reading(agenda=request("check_cancel", services=[], visit="current"), events=events),
        vote("customer", "result", decisions=before),
        message="Preciso cancelar minha visita sem remarcar agora.",
        history=[],
        timestamps=[],
        tools=desk,
        repair=dict(message="Posso cancelar a visita das 10h?", shown=["pending"]),
        again=vote("result", status_question=status, decisions=after),
    )
    return row, calls, desk


def test_one_visit_two_stages_no_loss_of_interest_even_with_conflicting_old_votes():
    services = ["iris", "verb"]
    row, calls, desk = check(
        services,
        [event("withdraw", key) for key in services],
        before={"e0": "end_interest", "e1": "end_interest"},
        after={"e0": "selection_only", "e1": "selection_only"},
    )
    assert row["status"] == "approved" and desk.shown == ["pending"]
    assert not row.get("receipt_reported") and row["events"] == []
    assert [e["service"] for e in row["reading"]["events"]] == services
    for stage in ("audit", "reaudit"):
        assert data(calls[stage])["reading"]["events"] == []
        assert "decisions" not in calls[stage]["text"]["format"]["schema"]["properties"]


def test_explicit_contact_refusal_and_other_service_remain_separately_reviewed():
    decisions = {"e0": "customer_decision", "e1": "end_interest"}
    row, calls, desk = check(
        ["iris"],
        [event("withdraw"), event("refuse", None), event("withdraw", "verb")],
        before=decisions,
        after=decisions,
    )
    assert row["status"] == "approved" and desk.shown == ["pending"]
    assert [(e["kind"], e["service"]) for e in row["events"]] == [
        ("refuse", None),
        ("withdraw", "verb"),
    ]
    for stage in ("audit", "reaudit"):
        schema = calls[stage]["text"]["format"]["schema"]
        assert schema["properties"]["decisions"]["required"] == ["e0", "e1"]


def test_disputed_contact_refusal_still_blocks_outreach():
    row, _, desk = check(
        ["iris"],
        [event("withdraw"), event("refuse")],
        before={"e0": "customer_decision"},
        after={"e0": "unclear"},
    )
    assert row["status"] == "review" and not desk.shown and row["effects_denied"]
    assert [e["kind"] for e in row["events"]] == ["uncertain"]


def test_missing_status_question_still_blocks_delivery():
    row, _, desk = check(["iris"], [event("withdraw")], status=None)
    assert row["status"] == "review" and not desk.shown
    assert not row.get("receipt_reported")


def test_only_the_exact_variant_of_the_target_visit_is_scoped_to_cancel():
    row, calls, desk = check(
        ["iris:a"],
        [event("withdraw", "iris:a"), event("withdraw", "iris:b")],
        before={"e0": "end_interest"},
        after={"e0": "end_interest"},
    )
    assert row["status"] == "approved" and desk.shown == ["pending"]
    assert [e["service"] for e in row["events"]] == ["iris:b"]
    assert [e["service"] for e in data(calls["audit"])["reading"]["events"]] == ["iris:b"]


@pytest.mark.parametrize("authorized", [False, True])
def test_cancellation_offer_cannot_end_interest_or_supply_its_own_consent(authorized):
    class Offered(Calendar):
        wrote = False

        def run(self, fn, *args):
            board = super().run(fn, *args)
            if fn == agenda52.context:
                board["offers"] = [
                    dict(
                        action="cancel",
                        visit="current",
                        id="offered",
                        stages=self.stages,
                        day="2027-01-07",
                        finish="12:00",
                    )
                ]
            return board

        def execute(self, job, approved):
            assert authorized and approved and job.visit == "current"
            assert job.consent == "Pode cancelar."
            self.wrote = True
            return dict(
                kind="receipt",
                completed="cancel",
                offer="offered",
                saved=dict(id="visit", version=2),
            )

    desk = Offered(["iris", "verb"])
    row, calls = run(
        reading(
            "Cancelei sua visita.",
            agenda=request("cancel", services=[], offer="offered", consent="customer"),
            events=[event("withdraw"), event("withdraw", "verb")],
        ),
        vote(
            "customer",
            "conditional",
            claims=[("operation", "conditional")],
            booking_claim="cancel",
            authorized=authorized,
            issue=None if authorized else "Só perguntou como funciona.",
        ),
        message="Pode cancelar." if authorized else "Como seria o cancelamento?",
        history=[],
        timestamps=[],
        tools=desk,
        repair=dict(message="Quer que eu confira?", shown=[]),
        again=vote("customer"),
    )
    assert data(calls["audit"])["reading"]["events"] == [] and row["events"] == []
    assert desk.wrote == authorized and bool(row.get("receipt_reported")) == authorized
    if authorized:
        assert row["final"] == "Cancelei sua visita."
    else:
        assert row["effects_denied"]


def _callbacks(monkeypatch, row, stages):
    from datetime import UTC, datetime
    from types import SimpleNamespace

    from rj_studio_ai.livia_pg import crm52, crm_leads, tasks

    now = datetime.now(UTC)
    current = {}
    for key, stage in stages.items():
        lead = crm_leads.new_interest("owner", dict(id=key, name=key))
        lead.update(stage=stage, version=1)
        if stage == "requested":
            lead.update(action="Retornar", due=now.date().isoformat())
        current[key] = lead
    saved = dict(current)
    monkeypatch.setattr(crm_leads, "put", lambda db, item: saved.update({item["service"]: item}))
    events = [crm52.Event.model_validate(e) for e in row["events"]]
    batch = SimpleNamespace(
        current=current, customer="owner", now=now, prior={}, body=events[0].quote if events else ""
    )
    policy = crm52._commercial(
        None,
        batch,
        current,
        events,
        approved=True,
        contact=True,
        booked=set(),
        review_returns=row.get("cancel_return_review", ()),
    )
    person = dict(id="owner", leads=[crm_leads.public(v, {}) for v in saved.values()])
    signals = {t["source"]: t["kind"] for t in tasks._signals(person, None, now, policy)}
    actions = {k: signals.get("lead:" + v["id"] + ":1") for k, v in saved.items()}
    return policy, saved, actions


@pytest.mark.parametrize("withdrawal", ["iris", "iris:a"])
def test_existing_callback_for_cancelled_item_only_goes_to_review(monkeypatch, withdrawal):
    row, _, _ = check(["iris:a"], [event("withdraw", withdrawal)])
    stages = dict.fromkeys(["iris", "iris:a", "iris:b", "verb"], "requested")
    policy, saved, actions = _callbacks(monkeypatch, row, stages)
    assert policy["hold"] == ["iris", "iris:a"] and not policy["blocked"]
    assert all(v["stage"] == "requested" and v["due"] and v["version"] == 1 for v in saved.values())
    assert actions == {"iris": "review", "iris:a": "review", "iris:b": "return", "verb": "return"}


def test_contact_refusal_takes_precedence_over_callback_review(monkeypatch):
    decisions = {"e0": "customer_decision"}
    row, _, _ = check(
        ["iris"], [event("withdraw"), event("refuse")], before=decisions, after=decisions
    )
    policy, saved, actions = _callbacks(
        monkeypatch, row, {"iris": "requested", "verb": "requested"}
    )
    assert policy["blocked"] == ["iris"] and not policy["hold"]
    assert saved["iris"]["stage"] == "interest" and saved["iris"]["due"] is None
    assert actions == {"iris": None, "verb": "return"}


@pytest.mark.parametrize("stages", [{}, {"iris": "interest"}, {"iris": "quoted"}])
def test_no_callback_no_hold_or_lead_change(monkeypatch, stages):
    row, _, _ = check(["iris"], [event("withdraw")])
    policy, saved, _ = _callbacks(monkeypatch, row, stages)
    assert not policy["hold"] and not policy["blocked"]
    assert {k: v["stage"] for k, v in saved.items()} == stages
    assert all(v["version"] == 1 for v in saved.values())


def test_cancellation_without_withdrawal_preserves_independent_callback(monkeypatch):
    row, _, _ = check(["iris"], [])
    policy, _, actions = _callbacks(monkeypatch, row, {"iris": "requested"})
    assert not policy["hold"] and not policy["blocked"]
    assert actions == {"iris": "return"}
