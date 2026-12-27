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
