"""Clock arithmetic is mechanical. Period and wording belong to the two Lunas."""

import pytest
from test_agenda52 import request
from test_luna_missed63 import data
from test_luna_offer59 import offer

from rj_studio_ai.livia_pg import agenda52, dialogue, slot_facts, slot_proof


def test_author_selects_before_composing_a_single_customer_message():
    ctx = data()
    model = dialogue.wire("answer52", dialogue.SlotAnswer, "", ctx)["text"]["format"]["schema"]
    assert list(model["properties"]) == model["required"] == ["shown", "arrival_text", "message"]
    assert model["properties"]["shown"]["items"]["enum"] == ["x", "y"]
    reader = dialogue.wire("reading52", dialogue.Internal, "", dict(timeline={}))
    fields = reader["text"]["format"]["schema"]["$defs"]["Request"]
    assert "strict_departure" in fields["required"]
    assert "default" not in fields["properties"]["strict_departure"]
    assert "período" in fields["properties"]["earliest"]["description"]


@pytest.mark.parametrize("veto", [None, "O período da tarde foi ignorado."])
def test_single_composition_is_verified_before_delivery(monkeypatch, veto):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    row, proposal = offer(
        text="", alternative="Na quinta tenho às [[vaga]]. Serve pra você?", problem=veto
    )
    assert proposal == dict(message="Na quinta tenho às 9h. Serve pra você?", shown=["early"])
    assert bool(row["final"]) is (veto is None)
    if not veto:
        assert row["final"] == proposal["message"]


@pytest.mark.parametrize("strict", [True, False])
@pytest.mark.parametrize("end", ["18:59", "19:00", "19:01"])
def test_same_bound_for_display_and_execution(strict, end):
    ctx = data()
    slot = ctx["result"]["options"][1]
    slot["finish"] = end
    window = dict(departure="19:00", strict_departure=strict)
    ctx["result"]["search_limits"] = window
    job = agenda52.Request(**request("slots", **window))
    ctx["reading"]["agenda"].update(window)
    expected = end < "19:00" if strict else end <= "19:00"
    assert slot_facts.within_window(slot, window) is expected
    assert agenda52._matches_time(job, slot) is expected
    text, issue = slot_proof.bind("Tenho às [[vaga]].", ["y"], ctx)
    assert (not issue) is expected
    if expected:
        assert text == "Tenho às 17h30."


def test_old_recordings_remain_inclusive_and_missing_deadline_never_proves_a_strict_bound():
    job = agenda52.Request(**request("slots", departure="19:00"))
    slot = data()["result"]["options"][1]
    assert agenda52._matches_time(job, slot)
    job.strict_departure = True
    job.departure = None
    assert not agenda52._matches_time(job, slot)
    assert not slot_facts.within_window(slot, {"strict_departure": True})


def test_staff_choice_uses_real_public_keys_and_preserves_no_preference():
    facts = dict(
        timeline={}, agenda=dict(team=[dict(id="a", name="Camila"), dict(id="b", name="Camila")])
    )
    reader = dialogue.wire("reading52", dialogue.Internal, "", facts)
    props = reader["text"]["format"]["schema"]["$defs"]["Request"]["properties"]
    assert props["staff"]["items"]["anyOf"] == [
        {"type": "string", "enum": ["a", "b"]},
        {"type": "null"},
    ]


@pytest.mark.parametrize("many", [False, True])
@pytest.mark.parametrize("early_limit", [False, True])
def test_proven_missed_time_with_an_offer_and_a_customer_limit(many, early_limit):
    from test_luna_missed63 import SCOPE

    ctx = data()
    ctx["result"]["search_limits"] = dict(departure="19:15", strict_departure=True)
    ctx["reading"]["agenda"].update(ctx["result"]["search_limits"])
    shown = ["x", "y"] if many else ["x"]
    roles = ["unmatched"] + ["arrival"] * len(shown)
    text = "Não encontrei às 13h. Tenho às [[vaga]]."
    if early_limit:
        text = "Para sair antes de 19h15. " + text
        roles.insert(0, "limit")
    else:
        text += " Dá tempo antes das 19h15."
        roles.append("limit")
    ballot = dict(SCOPE, clock_roles=roles)

    def check(line=text, vote=ballot):
        msg, issue = slot_proof.bind(line, shown, ctx)
        assert issue
        return slot_proof.review_offer(
            issue, vote, dict(ctx, proposal=dict(message=msg, shown=shown))
        )

    assert not check()
    assert check(text.replace("19h15", "19h20"))
    assert check(text.replace("13h", "12h50"))
    assert check(text.replace("13h.", "13h ou"))
    assert check(vote=dict(ballot, clock_roles=["arrival"] * len(roles)))
    assert check(vote=dict(ballot, claims=ballot["claims"][:-1]))
    ctx["result"]["team_search_truncated"] = True
    assert check()
