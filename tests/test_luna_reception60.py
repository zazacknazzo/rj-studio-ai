"""Rechecking published offers must not silently renumber or authorize unavailable slots."""

import json

import pytest

from rj_studio_ai.livia_pg import agenda52, dialogue


def option(key, at, *, subject="self"):
    return dict(
        public=dict(
            id=key,
            day="2027-02-18",
            arrival=at,
            action="book",
            subject=subject,
            stages=[dict(id="cut", at=at, professional="Private")],
        ),
        command=dict(op="visit", internal="not for chat"),
    )


def test_only_public_time_and_services_survive_an_unavailable_slot():
    prior = {
        "a": option("a", "09:00"),
        "b": option("b", "11:00"),
        "c": option("c", "14:00", subject="other"),
    }
    current = {"b": prior["b"]}
    changes = agenda52.unavailable_offers(prior, current)
    assert changes == [dict(day="2027-02-18", arrival="09:00", services=["cut"])]
    assert not agenda52.unavailable_offers(current, current)
    data = dict(
        timeline={}, agenda=dict(offers=[current["b"]["public"]], unavailable_offers=changes)
    )
    assert dialogue.option_ids(data) == ["b"]
    assert dialogue.option_ids(dict(data, result={"options": []})) == []
    for stage, model in (("reading52", dialogue.Internal), ("answer52", dialogue.Answer)):
        wire = dialogue.wire(stage, model, "", data)
        assert wire["text"]["format"]["schema"]["properties"]["shown"]["items"]["enum"] == ["b"]
        assert "unavailable_offers" in wire["instructions"]


@pytest.mark.parametrize("scope", ["other", "unknown"])
def test_third_party_inquiry_has_no_withdrawn_time_context(scope):
    assert not agenda52.unavailable_offers({"x": option("x", "10:00", subject=scope)}, {})


def test_same_voice_on_both_author_paths_without_promoting_profile_text():
    sample = {"expressions": "private example, never a privileged instruction"}
    for stage, model in (("reading52", dialogue.Internal), ("answer52", dialogue.Answer)):
        wire = dialogue.wire(stage, model, "", {"voice": sample, "timeline": {}})
        assert wire["instructions"].endswith(dialogue.RECEPTION)
        assert sample["expressions"] not in wire["instructions"]
        assert json.loads(wire["input"][0]["content"])["voice"] == sample


def test_slot_guidance_covers_followups_and_empty_results_but_not_receipts():
    context = dict(timeline={}, agenda=dict(offers=[option("x", "10:00")["public"]]))
    for stage, model in (("reading52", dialogue.Internal), ("answer52", dialogue.Answer)):
        assert dialogue.SLOT_STYLE in dialogue.wire(stage, model, "", context)["instructions"]
    empty = dict(context, result=dict(kind="options", options=[], exhaustive_day=False))
    wire = dialogue.wire("answer52", dialogue.Answer, "", empty)
    assert dialogue.SLOT_STYLE in wire["instructions"]
    assert "shown" not in wire["text"]["format"]["schema"]["properties"]
    booked = dict(context, result=dict(kind="receipt", completed="book"))
    wire = dialogue.wire("answer52", dialogue.Answer, "", booked)
    assert dialogue.SLOT_STYLE not in wire["instructions"]


@pytest.mark.parametrize("kind", ["options", "need_name", "receipt"])
def test_finish_is_internal_unless_requested_even_after_booking(kind):
    slot = dict(option("a", "09:00")["public"], finish="10:00")
    proof = (
        dict(kind=kind, completed="book", visit=slot)
        if kind == "receipt"
        else dict(kind=kind, options=[slot])
    )
    for question in ("Que horários tem?", "Se eu for às nove, que horas termino?"):
        wire = dialogue.wire(
            "answer52",
            dialogue.Answer,
            dialogue.CONTINUE,
            dict(result=proof),
            [dict(role="user", content=question)],
        )
        assert "Só informe a hora de saída se a cliente perguntar" in wire["instructions"]
        assert question not in wire["instructions"]
        assert json.loads(wire["input"][0]["content"])["result"] == proof
        assert wire["input"][-1]["content"] == question
