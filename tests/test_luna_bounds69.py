"""Only an opening at a verified ceiling can establish the last arrival in a window."""

from contextlib import nullcontext
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from test_luna_earliest68 import Desk

from rj_studio_ai.livia_pg import agenda52


@pytest.mark.parametrize(
    "latest, arrival, finish",
    [
        ("09:17", "09:17", "12:47"),
        ("12:00", "09:30", "13:00"),
        ("13:59", "09:30", "13:00"),
        ("14:00", "14:00", "17:30"),
        ("18:00", "15:30", "19:00"),
    ],
)
def test_last_in_window_is_an_inclusive_start_limit_only(latest, arrival, finish):
    proof = Desk().find(None, latest=latest)
    *earlier, last = proof["options"]
    assert (last["arrival"], last["finish"]) == (arrival, finish)
    assert last["last_in_window"] == latest
    assert all("last_in_window" not in o for o in earlier)
    assert all("last_of_day" not in o for o in proof["options"])
    assert proof["search_limits"] == dict(latest=latest)
    assert not proof["exhaustive_day"]


def test_probe_reaches_the_true_ceiling_beyond_five_results_and_off_grid():
    desk = Desk()
    desk.worker["start"] = 360
    # The gap between these breaks is too short. A second worker can start later.
    desk.worker["breaks"] = [dict(start=780, end=840), dict(start=717, end=750)]
    desk.add_worker(days=[2], breaks=[])
    desk.add_worker(start=800, breaks=[])
    last = desk.find(None, latest="12:00")["options"][-1]
    assert (last["arrival"], last["finish"], last["last_in_window"]) == ("08:27", "11:57", "12:00")
    desk.add_worker(skills=[dict(desk.worker["skills"][0], minutes=175)])
    last = desk.find(None, latest="12:00")["options"][-1]
    assert (last["arrival"], last["finish"], last["last_in_window"]) == ("09:02", "11:57", "12:00")


def test_busy_ceiling_does_not_promote_the_last_sample():
    desk = Desk()
    desk.availability.blocks["2032-04-10"] = [dict(all=True, start=770, end=780)]
    options = desk.find(None, latest="12:00")["options"]
    assert options and all("last_in_window" not in o for o in options)


@pytest.mark.parametrize(
    "changes",
    [
        dict(start="09:30"),
        dict(subject="other"),
        dict(departure="12:45"),
        dict(day="2032-04-11", weekday=7),
    ],
)
def test_a_different_scope_or_day_never_proves_the_window(changes):
    options = Desk().find(**(dict(start=None, latest="12:00") | changes))["options"]
    assert options and all("last_in_window" not in o for o in options)


def test_no_window_proof_for_a_skipped_or_truncated_team(monkeypatch):
    desk = Desk()
    extra = desk.add_worker()
    slots = desk.slots

    def partial(command):
        if command["items"][0]["staff"] == extra["id"]:
            raise HTTPException(422)
        return slots(command)

    monkeypatch.setattr(desk, "slots", partial)
    skipped = desk.find(None, latest="12:00", offsets=[0])["options"]
    assert skipped and all("last_in_window" not in o for o in skipped)
    monkeypatch.setattr(desk, "slots", slots)
    for _ in range(47):
        desk.add_worker()
    proof = desk.find(None, latest="12:00")
    assert proof["team_search_truncated"] and proof["options"]
    assert all("last_in_window" not in o for o in proof["options"])


def test_only_a_delivered_option_on_the_same_revision_retains_the_proof(monkeypatch):
    desk = Desk()
    last = desk.find(None, earliest="09:15", latest="12:00")["options"][-1]
    assert not desk.public()["offers"]
    desk.previous["shown"] = [last["id"]]
    cited = desk.public()
    assert cited["offers"] == [last]
    desk.view["revision"] += 1
    (rechecked,) = desk.public()["offers"]
    assert rechecked["id"] == last["id"] and "last_in_window" not in rechecked
    assert last["last_in_window"] == "12:00"
    assert last["last_regular_before"] == "12:15" and "last_regular_before" not in rechecked
    # A change after review also prevents sending an obsolete claim.
    db = SimpleNamespace(execute=lambda *_: SimpleNamespace(fetchone=lambda: None))
    store = SimpleNamespace(
        journal=SimpleNamespace(lock=nullcontext()), paused=False, _connect=lambda: nullcontext(db)
    )
    monkeypatch.setattr(agenda52, "_Calendar", lambda *_: desk)
    assert not agenda52.carry(
        store, SimpleNamespace(inbound_message_id=1), lambda: True, [last["id"]], cited
    )
    desk.worker["version"] += 1
    assert not desk.public()["offers"]


@pytest.mark.parametrize(
    "answer,expected",
    [
        (dict(question="a que horas estaria pronta?"), True),
        (dict(question="quando saio?"), False),
        ("deadline_only", False),
        ("not_requested", False),
    ],
)
def test_time_question_is_a_customer_excerpt_not_an_inferred_deadline(answer, expected):
    import json

    from test_luna_review52 import vote

    from rj_studio_ai.livia_pg import dialogue

    body = "Se eu optar pelo primeiro, a que horas estaria pronta?"
    raw = json.dumps(vote("customer", "result", finish_requested=answer))
    checked, _ = dialogue._check(raw, {"customer", "result"}, customer=body)
    assert checked["finish_requested"] is expected
    raw = json.dumps(vote("result", finish_requested=answer))
    checked, _ = dialogue._check(raw, {"customer", "result"}, customer=body)
    assert not checked["finish_requested"]


def test_a_restricted_offer_must_still_reach_the_entire_teams_ceiling():
    desk = Desk()
    filters = dict(
        latest="12:45", earliest="09:00", departure="13:00", staff=[agenda52._ref(desk.worker)]
    )
    proof = desk.find(None, **filters)
    last = proof["options"][-1]
    assert last["last_in_window"] == "12:45" and last["arrival"] == "09:30"
    assert "first_after" not in last
    desk.add_worker(skills=[dict(desk.worker["skills"][0], minutes=90)])
    scoped = desk.find(None, **filters)
    assert scoped["options"] and all("last_in_window" not in o for o in scoped["options"])


def test_single_service_offer_has_one_complete_free_message():
    from rj_studio_ai.livia_pg import dialogue

    facts = dict(result=Desk().find(None, latest="12:00"))
    wire = dialogue.wire("answer52", dialogue.Answer, "", facts)
    schema = wire["text"]["format"]["schema"]
    assert list(schema["properties"]) == schema["required"] == ["shown", "message"]
    assert "arrival_text" not in wire["instructions"]


def test_both_lunas_receive_the_same_time_grid_for_a_period():
    from rj_studio_ai.livia_pg import dialogue

    facts = dict(result=Desk().find(None, latest="11:45"))
    assert agenda52.PERIOD_GUIDE in agenda52.GUIDE
    for stage, model in (("answer52", dialogue.Answer), ("audit52", dialogue.Verdict)):
        guide = dialogue.wire(stage, model, "", facts)["instructions"]
        assert "last_in_window" in guide and agenda52.PERIOD_GUIDE in guide
        assert "grade de 15 minutos" in guide and "antes do meio-dia" in guide
        assert "11:45 (latest)" in guide and "12:00 (earliest)" in guide


def test_noon_is_a_clock_not_an_invisible_extra_choice():
    from test_luna_display68 import search

    from rj_studio_ai.livia_pg import slot_proof

    facts = search()
    line = "Posso te atender ao meio-dia ou às 15h15."
    assert slot_proof.bind(line, ["y"], facts)[1]
    assert not slot_proof.display_ids(line, facts)
    first = facts["result"]["options"][0]
    first.update(arrival="12:00", finish="13:30", stages=[dict(first["stages"][0], at="12:00")])
    assert slot_proof.display_ids(line, facts) == ["x", "y"]
    assert slot_proof.bind(line, ["x", "y"], facts) == (line, None)
    assert slot_proof.clock_labels(line) == ["meio-dia", "15h15"]
    for wrong in ("meio-dia e meia", "meio-dia e quinze", "meio dia e 10"):
        assert slot_proof.bind(line.replace("meio-dia", wrong), ["x", "y"], facts)[1]
    assert slot_proof.review_clocks("Meio-dia e meia") == ["12:30"]


def test_a_regular_window_does_not_rule_out_an_explicit_later_arrival():
    desk = Desk()
    skill = dict(desk.worker["skills"][0], minutes=45)
    desk.worker["skills"] = [skill]
    desk.add_worker(skills=[skill], breaks=[dict(start=590, end=713)])
    regular = desk.find(None, latest="11:45")
    assert regular["options"][-1]["last_in_window"] == "11:45"
    assert regular["options"][-1]["last_regular_before"] == "12:00"
    assert all("last_regular_before" not in o for o in regular["options"][:-1])
    explicit = desk.find("11:53")
    assert explicit["exact"] and explicit["options"][0]["arrival"] == "11:53"
    assert all("last_regular_before" not in o for o in explicit["options"])
    later = desk.find(None, latest="11:53")
    assert all("last_regular_before" not in o for o in later["options"])


def test_public_search_proves_the_ceiling_without_assuming_who_will_attend():
    desk = Desk()
    result = desk.find(None, subject="unknown", staff=[agenda52._ref(desk.worker)], latest="11:45")
    last = result["options"][-1]
    assert last["last_regular_before"] == "12:00"
    assert last["subject"] == "unknown" and "move_visits" not in last
    entry = desk.previous["options52"][last["id"]]
    assert "customer" not in entry["command"]
    desk.previous["shown"] = [last["id"]]
    assert desk.public()["offers"] == [last]
    desk.view["revision"] += 1
    assert "last_regular_before" not in desk.public()["offers"][0]
