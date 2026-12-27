"""Personal publication, real dialogue contract, scripted answers and no external traffic."""

import json
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from test_agenda52 import request
from test_luna_conditional54 import PROOF, REVIEW, Desk, action, attempt
from test_luna_decisions54 import event
from test_luna_evidence53 import WEIGHT, measurement
from test_luna_owner_voice54 import Availability
from test_luna_owner_voice54 import publish as publication
from test_luna_review52 import answer, data, reading, run, vote

from rj_studio_ai.livia_pg import agenda52, crm52, owner_workspace, turn

publish = publication


@pytest.fixture(autouse=True)
def contextual(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")


def test_interrupted_close_keeps_budget_and_day_from_first_exchange(publish):
    profile = publish(owner_workspace.CATALOG)
    origin = datetime.now(UTC) - timedelta(minutes=5)
    messages = [
        "Na quarta não consigo. Quinta depois das 14h é perfeito. Não passo de 190.",
        "Vou olhar a quinta pra você.",
        "Faz pé, mão e corte na mesma visita?",
        "Sim, os três ficam R$ 185.",
        "Qual o primeiro horário?",
        "Às 14h! Quer que eu reserve?",
        "Pode marcar sim",
    ]
    history = [
        SimpleNamespace(
            role="customer" if i % 2 == 0 else "assistant",
            at=origin + timedelta(seconds=i),
            body=body,
        )
        for i, body in enumerate(messages)
    ]
    args = turn.inputs(
        profile.snapshot(),
        SimpleNamespace(history=history, history_may_be_incomplete=False, appointment_intake=None),
        SimpleNamespace(body="meu nome é luísa reis"),
        "lab",
    )
    board = Availability()
    day = "2027-01-07"
    offers = board.execute(SimpleNamespace(op="slots", day=day), False)["options"]

    class Closing(Desk):
        def run(self, method, *args):
            if method == agenda52.context:
                return dict(
                    board.run(method),
                    offers=offers,
                    last_shown=board.offered,
                    _unanswered=[history[-1].at],
                )
            return super().run(method, *args)

    desk = Closing(PROOF | dict(offer=offers[1]["id"]))
    reply = "Luísa, ficou pra quinta às 14h. Te esperamos!"
    row, calls = run(
        reading(
            reply,
            agenda=request("book", services=[], offer=offers[1]["id"], consent="customer"),
            introduction=dict(value="Luísa Reis", value_source="customer"),
        ),
        vote(
            "customer",
            "h6",
            "agenda",
            "conditional",
            claims=[("operation", "conditional"), ("visit_status", "conditional")],
            sequence_review={"h6": "consistent", "customer": "consistent"},
            booking_claim="book",
        ),
        tools=desk,
        repair=answer("Vou conferir."),
        again=vote("customer"),
        **args,
    )
    assert [t["content"] for t in calls["generation"]["input"][1:-1]] == messages
    audit = data(calls["audit"])
    assert [audit[k]["content"] for k in audit["timeline"]] == messages
    assert audit["agenda"]["unanswered"] == ["h6"]
    assert row["final"] == reply and row["receipt_reported"]
    assert len(calls) == 2 and desk.calls == [("book", True)]
    assert all(
        len(json.dumps(wire, ensure_ascii=False).encode()) + 1024 <= 32768
        for wire in calls.values()
    )


@pytest.mark.parametrize("op", sorted(agenda52.WRITES))
@pytest.mark.parametrize("category", ["visit_status", "no_booking", "no_effect"])
def test_agenda_state_is_consistent_with_the_selected_action(op, category):
    class Calendar(Desk):
        def run(self, fn, *args):
            value = super().run(fn, *args)
            if fn == agenda52.context:
                value["offers"][0]["action"] = op
            return value

    desk = Calendar(PROOF | dict(completed=op))
    row, calls = run(
        reading("Tudo certo!", agenda=action() | dict(op=op)),
        vote(
            "customer",
            "agenda",
            "conditional",
            claims=[("operation", "conditional"), (category, "conditional")],
            booking_claim=op,
        ),
        tools=desk,
        repair=answer("Vou conferir."),
        again=vote("customer"),
    )
    if category == "visit_status" or (category == "no_booking" and op == "cancel"):
        assert desk.calls == [(op, True)] and len(calls) == 2 and row["receipt_reported"]
    else:
        assert not desk.calls and row["effects_denied"] and row["final"] != "Tudo certo!"


def test_conditional_review_cites_only_evidence_available_before_commit():
    _, calls, _ = attempt(review=REVIEW)
    wire = calls["audit"]
    refs = wire["text"]["format"]["schema"]["$defs"]["Claim"]["properties"]["references"]["items"][
        "enum"
    ]
    assert "conditional" in refs and "result" not in refs
    assert "operation com result" not in wire["instructions"]
    assert "cite result" not in wire["instructions"]
    assert (
        "appointment_slot"
        not in wire["text"]["format"]["schema"]["$defs"]["Claim"]["properties"]["category"]["enum"]
    )


@pytest.mark.parametrize("source", ["conditional", "result"])
def test_secondary_preference_is_independent_only_with_the_bound_receipt(source):
    proof = dict(PROOF)
    if source == "result":
        proof.pop("offer")
    row = dict(receipt_reported=True)
    preference = SimpleNamespace(kind="preference", subject="self", condition=None)

    def isolated(*claims):
        return crm52._accessory_only([preference], vote(source, claims=claims), proof, row)

    op = ("operation", source)
    status = ("visit_status", source)
    assert isolated(op, status)
    assert not isolated(status)
    assert not isolated(op, ("visit_status", "agenda"))
    assert not isolated(op, ("no_booking", source))
    proof["completed"] = "cancel"
    assert isolated(op, ("no_booking", source))
    proof.pop("saved")
    assert not isolated(op, status)


@pytest.mark.parametrize("kind", ["withdraw", "refuse"])
def test_other_person_cannot_revoke_the_owners_return(kind):
    now = datetime.now(UTC)
    due = (now.date() + timedelta(days=2)).isoformat()
    text = "Pode falar comigo depois, ela mesma vai mandar mensagem."

    def change(name, subject, **kw):
        return crm52.Event.model_validate(
            dict(event(name, None), subject=subject, quote=text, **kw)
        )

    req = change("callback", "self", when=due)
    restrictions = change(kind, "other")
    context = {"capabilities": {"can_record_callback_request": True}}
    assert crm52.callback_plan([req, restrictions], context, now.date()) == [
        dict(service=None, due=due, preferred_time=None)
    ]
    batch = SimpleNamespace(current={}, customer="test", now=now, prior={}, body=text)

    def outcome(subject, approved=True):
        return crm52._commercial(
            None,
            batch,
            {},
            [change(kind, subject)],
            approved=approved,
            contact=approved,
            booked=set(),
        )

    assert not outcome("other")["hold"] and not outcome("other")["blocked"]
    assert outcome("unknown")["hold"] and outcome("other", False)["hold"]
    batch.prior = {"blocked": ["*"], "hold": ["*"]}
    assert outcome("other")["hold"] == outcome("other")["blocked"] == ["*"]
    assert not crm52.callback_plan([req, change(kind, "unknown")], context, now.date())
    assert not crm52.callback_plan([change("callback", "other", when=due)], context, now.date())


@pytest.mark.parametrize("position", [0, 1, 2])
def test_field_rejection_does_not_move_the_auditors_vote(position):
    events = [event("refuse", "iris"), event("refuse", "verb")]
    events.insert(position, measurement("74,5"))
    row, calls = run(
        reading("Entendi", intake=None, events=events),
        vote(
            "customer",
            "field_unverified",
            decisions={"e0": "customer_decision", "e1": "unsupported"},
        ),
        intake=True,
        message=(
            "Anote setenta e quatro gramas e meia. Sobre o design eu mesma ligo. "
            "No outro é minha irmã que liga."
        ),
        facts=dict(care_context=dict(fields=[dict(WEIGHT, unit="g")])),
        repair=answer("Vou conferir."),
        again=vote("customer", "field_unverified", refusals_respected=True),
    )
    assert [e["service"] for e in data(calls["audit"])["reading"]["events"]] == ["iris", "verb"]
    assert row["effects_denied"] and not row.get("field_updates")
    assert [(e["service"], e["kind"]) for e in row["events"] if e["service"]] == [
        ("iris", "refuse"),
        ("verb", "uncertain"),
    ]
