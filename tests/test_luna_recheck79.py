"""Only a new approved review can carry a re-offered slot into the next turn."""

import json

import pytest
from test_luna_free73 import OK

from rj_studio_ai.livia_pg import free_reply

SLOT = dict(id="x", action="book", subject="self", day="2027-01-28", arrival="09:15")
OPTIONS = dict(kind="options", options=[SLOT])


@pytest.mark.parametrize(
    "result, denied, picked, shown, enabled, linked",
    [
        (OPTIONS, False, "x", [], True, ["x"]),
        (OPTIONS, False, "x", ["x"], True, ["x"]),
        (OPTIONS, False, None, [], True, []),
        (OPTIONS, False, "other", [], True, []),
        (OPTIONS, True, "x", [], False, []),
        (dict(kind="options", options=[]), False, "x", [], False, []),
        (dict(kind="list", options=[SLOT]), False, "x", [], False, []),
        (dict(kind="options", options=[SLOT, SLOT | dict(id="y")]), False, "x", [], False, []),
        (dict(kind="options", options=[SLOT | dict(subject="other")]), False, "x", [], False, []),
        (dict(kind="options", options=[SLOT | dict(action="cancel")]), False, "x", [], False, []),
    ],
)
def test_reviewed_recheck_recovers_only_a_choice(result, denied, picked, shown, enabled, linked):
    calls = []
    message = "  Ainda tenho aquela vaga.\nSem reserva!  "

    def invoke(step, wire):
        calls.append(step)
        schema = wire["text"]["format"]["schema"]
        if step == "correction":
            assert "available_option" not in schema["properties"]
            return json.dumps(dict(message=message, shown=shown))
        assert ("available_option" in schema["required"]) is enabled
        if enabled:
            assert schema["properties"]["available_option"]["anyOf"][0]["enum"] == ["x"]
        return json.dumps(OK | dict(available_option=picked))

    row = dict(evidence=dict(agenda_proof=result))
    draft, prices = free_reply.compose(
        invoke,
        row,
        dict(result=result, effects_denied=denied),
        [dict(role="user", content="Reconfere sem marcar?")],
        {},
        {},
        lambda: True,
    )
    assert calls == ["correction", "reaudit"]
    assert draft.shown == linked and not prices
    assert row["original"] == draft.message == message
    assert row["reply_review"]["reported"] is None
    assert row["proposed_options"] == shown


NAME = "Luana Sales"
INTRO = dict(value=NAME, value_source="customer")
BOOK = dict(op="book", subject="self", offer="x", consent="customer")
PLAN = dict(
    introduction=INTRO,
    agenda=BOOK,
    visit_reply=dict(decision="accepts"),
    quote_subject="self",
    events=[],
)
AGENDA = dict(last_shown=["x"], identity=dict(full_name_on_file=False))
CTX = dict(history_incomplete=False, agenda=AGENDA)
SOURCE = dict(role="user", content="Olá, sou Luana Sales!")


@pytest.mark.parametrize(
    "plan, refs, ctx, retry",
    [
        (PLAN, {"h0": SOURCE}, CTX, True),
        (PLAN, {"h0": SOURCE, "h2": SOURCE}, CTX, False),
        (PLAN, {"h0": SOURCE | dict(role="assistant")}, CTX, False),
        (PLAN, {"h0": SOURCE}, CTX | dict(history_incomplete=True), False),
        (PLAN, {"h0": SOURCE}, CTX | dict(agenda=AGENDA | dict(unanswered=["h0"])), False),
        (PLAN, {"h0": SOURCE}, CTX | dict(agenda=AGENDA | dict(last_shown=[])), False),
        (PLAN | dict(quote_subject="other"), {"h0": SOURCE}, CTX, False),
        (PLAN | dict(events=[dict(kind="refuse", subject="self")]), {"h0": SOURCE}, CTX, False),
        (PLAN | dict(visit_reply=dict(decision="changes")), {"h0": SOURCE}, CTX, False),
        (PLAN | dict(agenda=BOOK | dict(condition="se der")), {"h0": SOURCE}, CTX, False),
        (PLAN | dict(introduction=INTRO | dict(value_source="h0")), {"h0": SOURCE}, CTX, False),
    ],
)
def test_source_recheck_never_invents_name_or_renews_a_refusal(plan, refs, ctx, retry):
    from rj_studio_ai.livia_pg import free_plan

    raw = json.dumps(plan)
    assert free_plan.misplaced_introduction(raw, "Pode marcar.", refs, ctx) is retry
    assert not free_plan.misplaced_introduction(raw, SOURCE["content"], refs, ctx)
