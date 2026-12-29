"""An availability claim needs fresh, unambiguous dates and clock roles."""

import json
from copy import deepcopy

from test_luna_bindings62 import OPT
from test_luna_followups64 import FINISH, offer

from rj_studio_ai.livia_pg import dialogue
from rj_studio_ai.livia_pg import slot_proof as proof


def search():
    return dict(
        agenda=dict(visits=[]),
        reading=dict(agenda=dict(op="slots", day="2027-02-10", start="17:00", services=["b"])),
        result=dict(
            kind="options",
            requested_day="2027-02-10",
            requested_start="17:00",
            exact=False,
            team_search_truncated=False,
            options=[
                dict(OPT, subject="self"),
                dict(
                    OPT,
                    id="y",
                    subject="self",
                    arrival="15:15",
                    stages=[dict(OPT["stages"][0], at="15:15")],
                    finish="16:45",
                ),
            ],
        ),
    )


LINE = "Não encontrei às 17h no dia 10/02. Na quinta-feira, 11/02, pode ser às 15h ou 15h15?"
VOTE = dict(
    claims=[dict(category=k, references=["result"]) for k in ("search_result", "appointment_slot")],
    references=["customer", "result"],
    clock_roles=["unmatched", "arrival", "arrival"],
    date_roles=["requested", "destination"],
)


def test_only_unique_literal_slots_in_this_search_can_be_linked():
    facts = search()
    ids = proof.display_ids(LINE, facts)
    assert ids == ["x", "y"]
    assert proof.display_ids(LINE.replace(" ou 15h15", ""), facts) == ["x"]
    assert proof.display_ids(LINE.replace("15h ou 15h15", "15h15 ou 15h"), facts) == ["y", "x"]
    visible, error = proof.bind(LINE, ids, facts)
    assert visible == LINE and error
    evidence = dict(facts, proposal=dict(message=visible, shown=ids))
    assert not proof.review_offer(error, VOTE, evidence)
    for wrong in (
        dict(clock_roles=["arrival"] * 3),
        dict(date_roles=["destination", "requested"]),
        dict(claims=VOTE["claims"][1:]),
    ):
        assert proof.review_offer(error, dict(VOTE, **wrong), evidence)
    for wrong in (
        LINE.replace("10/02", "12/02"),
        LINE.replace("15h15", "16h"),
        LINE.replace("17h", "15h"),
        LINE.replace("17h", "18h"),
        LINE.replace("15h15", "[[vaga]]"),
        LINE.replace("15h15", "15h"),
    ):
        assert not proof.display_ids(wrong, facts)
    for change in [
        dict(team_search_truncated=True),
        dict(options=facts["result"]["options"] + [dict(OPT, id="z", subject="self")]),
        dict(kind="receipt"),
    ]:
        assert not proof.display_ids(LINE, dict(facts, result=facts["result"] | change))
    assert not proof.display_ids(LINE, dict(facts, effects_denied=True))


def test_earliest_uses_a_proven_lower_bound_not_another_available_start():
    text = "Sim, 15h é o primeiro depois das 14h30."
    facts = offer(text)
    facts["customer"] = "É o primeiro depois das 14h30?"
    facts["agenda"]["offers"] = [dict(OPT, first_after="14:30")]
    ballot = dict(
        FINISH,
        finish_requested=False,
        clock_roles=["arrival", "limit"],
        references=["agenda", "customer"],
    )
    _, problem = proof.bind(text, ["x"], facts)
    assert problem and not proof.review_offer(problem, ballot, facts)
    with_search = dict(
        ballot, claims=[*ballot["claims"], dict(category="search_result", references=["agenda"])]
    )
    assert not dialogue.operational_error(with_search, facts)
    for wrong in [
        dict(clock_roles=["limit", "arrival"]),
        dict(references=["agenda"]),
        dict(claims=[]),
    ]:
        assert proof.review_offer(problem, dict(ballot, **wrong), facts)
    for change in [
        dict(offers=[OPT]),
        dict(offers=[dict(OPT, first_after="14:45")]),
        dict(last_shown=[]),
    ]:
        altered = deepcopy(facts)
        altered["agenda"].update(change)
        assert proof.review_offer(problem, ballot, altered)
        assert dialogue.operational_error(with_search, altered)


def test_confirmed_duration_is_not_a_second_arrival():
    text = "Confirmada a tonalização às 15h, leva 1h30."
    ctx = dict(conditional=OPT, proposal=dict(shown=[], message=text))
    vote = dict(
        booking_claim="book",
        clock_roles=["arrival", "duration"],
        claims=[
            dict(category="operation", references=["conditional"]),
            dict(category="fact", references=["service:b"]),
        ],
    )

    def issue(line=text, ballot=vote):
        error = proof.confirmation_error(line, OPT)
        assert error
        return proof.review_offer(error, ballot, dict(ctx, proposal=dict(shown=[], message=line)))

    assert not issue()
    assert issue(text.replace("1h30", "2h"))
    assert issue(text.replace("15h", "14h"))
    assert issue(text.replace("15h", "15h em 09/02"))
    assert issue(text.replace("leva", "ou"))
    assert issue(ballot=dict(vote, clock_roles=["arrival", "arrival"]))
    assert issue(ballot=dict(vote, claims=vote["claims"][:1]))


def test_internal_calculation_is_not_a_claim_in_a_confirmation():
    ctx = dict(
        phase="conditional",
        conditional=OPT,
        proposal=dict(shown=[], message="Marquei para 15h."),
        agenda=dict(team_weekdays=[2, 3, 4]),
        prices=[],
    )
    for priced in (False, True):
        if priced:
            ctx["proposal"]["message"] += " Custa R$ 100."
        payload = dialogue.wire("audit52", dialogue.Verdict, "", ctx)
        body = json.loads(payload["input"][0]["content"])
        assert body["clock"]["team_days"] == {"terça": 2, "quarta": 3, "quinta": 4}
        schema = payload["text"]["format"]["schema"]
        assert "unverified_money" in schema["required"]
        assert ("price" in schema["$defs"]["Claim"]["properties"]["category"]["enum"]) == priced


def test_common_duration_and_unavailable_start_each_require_separate_evidence():
    from test_luna_missed63 import SCOPE, data, evaluate

    text = "Leva 1h30. Não achei às 13h. Consigo às 15h ou 17h30."
    vote = dict(
        SCOPE,
        clock_roles=["duration", *SCOPE["clock_roles"]],
        claims=[*SCOPE["claims"], dict(category="fact", references=["service:b"])],
    )
    assert not evaluate(data(), vote, text)[2]
    for wrong in (
        text.replace("1h30", "1h45"),
        text.replace("13h", "12h"),
        text.replace("15h ou", "14h ou"),
        text.replace("1h30.", "1h30 ou"),
    ):
        assert evaluate(data(), vote, wrong)[2]
    assert evaluate(data(), dict(vote, claims=SCOPE["claims"]), text)[2]
    assert evaluate(data(), dict(vote, clock_roles=["arrival", *SCOPE["clock_roles"]]), text)[2]
    altered = data()
    altered["result"]["options"][0]["finish"] = "16:45"
    assert evaluate(altered, vote, text)[2]


def test_customer_short_form_must_identify_a_single_service():
    from rj_studio_ai.livia_pg import visit_summary
    from rj_studio_ai.livia_pg.agenda_catalog import mentions

    facts = {"service:a": {"name": "Penteado longo"}, "customer": "Pode agendar o penteado."}

    def identify(text):
        (hit,) = mentions(text, visit_summary._catalog(facts, []))
        return hit[1]

    assert identify("penteado")["id"] == "service:a"
    facts["service:b"] = {"name": "Penteado curto"}
    assert not list(mentions("penteado", visit_summary._catalog(facts, [])))
    assert identify("penteado curto")["id"] == "service:b"
