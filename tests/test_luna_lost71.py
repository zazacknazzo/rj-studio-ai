"""The rechecked agenda proves a loss. A fresh search only proves its new choices."""

import pytest
from test_agenda52 import request
from test_luna_review52 import data, reading, run, vote

from rj_studio_ai.livia_pg import agenda52, dialogue, slot_proof

DAY = "2028-03-14"
SHOWN = ["first", "second"]
TEXT = "A opção das 11h50 saiu da agenda. Pode vir dia 14/03 às [[vaga]]?"
LITERAL = TEXT.replace("[[vaga]]", "10h20 ou 16h40")
REVIEW = vote(
    "agenda",
    "result",
    claims=[("search_result", "agenda"), ("appointment_slot", "result")],
    clock_roles=["unmatched", "arrival", "arrival"],
)


def option(key, start):
    return dict(
        id=key,
        day=DAY,
        arrival=start,
        action="book",
        subject="self",
        stages=[dict(id="iris", service="Design", at=start)],
    )


def facts():
    previous = {"past": dict(public=option("past", "11:50"))}
    return dict(
        agenda=dict(offers=[], unavailable_offers=agenda52.unavailable_offers(previous, {})),
        reading=dict(agenda=request("slots", services=["iris"], day=DAY)),
        result=dict(
            kind="options",
            exact=None,
            requested_day=DAY,
            requested_start=None,
            team_search_truncated=False,
            options=[option("first", "10:20"), option("second", "16:40")],
        ),
    )


@pytest.mark.parametrize("approved", [True, False])
def test_only_the_new_choices_can_be_carried_after_independent_review(monkeypatch, approved):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    context = facts()
    carried = []

    class Calendar:
        current = True

        def run(self, fn, *args):
            if fn == agenda52.context:
                return context["agenda"]
            assert fn == agenda52.carry
            carried.extend(args[1])
            return True

        def execute(self, job, approved):
            assert job.op == "slots" and job.start is None and not approved
            return context["result"]

    ballot = REVIEW if approved else dict(REVIEW, clock_roles=["arrival"] * 3)
    row, calls = run(
        reading(agenda=context["reading"]["agenda"]),
        vote("customer", "agenda"),
        message="Pode fechar o design que você me ofereceu.",
        history=[],
        timestamps=[],
        tools=Calendar(),
        repair=dict(message=TEXT, shown=SHOWN),
        again=ballot,
    )
    final = calls["reaudit"]
    roles = final["text"]["format"]["schema"]["properties"]["clock_roles"]
    assert "unmatched" in roles["items"]["enum"]
    assert data(final)["proposal"] == dict(message=LITERAL, shown=SHOWN)
    assert row["final"] == (LITERAL if approved else None)
    assert carried == (SHOWN if approved else [])


def check(context, text=LITERAL, ballot=REVIEW):
    visible, issue = slot_proof.bind(text, SHOWN, context)
    evidence = dict(context, proposal=dict(message=visible, shown=SHOWN))
    return slot_proof.review_offer(issue, ballot, evidence) or dialogue.operational_error(
        ballot, evidence
    )


def test_free_wording_and_order_without_promoting_the_withdrawn_clock():
    context = facts()
    line = "Para o design posso às 10:20 ou 16:40. Perdi o encaixe das 11:50."
    ballot = dict(REVIEW, clock_roles=["arrival", "arrival", "unmatched"])
    assert not check(context, line, ballot)
    assert slot_proof.display_ids(line, context) == SHOWN
    assert slot_proof.display_ids(line.replace("11:50", "11:55"), context) == []
    assert check(context, line)
    assert check(context, LITERAL.replace("10h20 ou 16h40", "16h40 ou 10h20"))
    assert check(context, LITERAL.replace("14/03", "15/03"))
    assert check(context, LITERAL.replace("11h50", "11h50 e 11h50"))


@pytest.mark.parametrize(
    "override",
    [
        dict(clock_roles=["unmatched", "arrival", "other"]),
        dict(booking_claim="book"),
        dict(claims=REVIEW["claims"][:1]),
        dict(claims=REVIEW["claims"][1:]),
        dict(claims=[dict(c, references=["result"]) for c in REVIEW["claims"]]),
        dict(claims=[dict(c, references=["agenda"]) for c in REVIEW["claims"]]),
    ],
)
def test_neither_source_can_replace_the_other_or_authorize_a_booking(override):
    assert check(facts(), ballot=dict(REVIEW, **override))


@pytest.mark.parametrize(
    "change",
    [
        dict(agenda=dict(unavailable_offers=[])),
        dict(agenda=dict(offers=[option("still", "11:50")])),
        dict(lost=dict(day="2028-03-15")),
        dict(lost=dict(services=["verb"])),
        dict(lost=dict(arrival="11:55")),
        dict(job=dict(start="11:50")),
        dict(job=dict(subject="other")),
        dict(job=dict(op="book")),
        dict(result=dict(requested_day="2028-03-13")),
        dict(result=dict(requested_start="11:50")),
        dict(result=dict(team_search_truncated=True)),
        dict(result=dict(exact=True)),
        dict(result=dict(options=[*facts()["result"]["options"], option("back", "11:50")])),
    ],
)
def test_a_shortlist_or_contradictory_evidence_cannot_establish_a_loss(change):
    context = facts()
    context["agenda"]["unavailable_offers"][0].update(change.get("lost", {}))
    context["agenda"].update(change.get("agenda", {}))
    context["reading"]["agenda"].update(change.get("job", {}))
    context["result"].update(change.get("result", {}))
    assert check(context)
    assert not slot_proof.display_ids(LITERAL, context)
