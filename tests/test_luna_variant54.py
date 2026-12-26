"""A qualified variant identifies a published service, never a separate authority."""

import pytest
from test_luna_review52 import FACTS, answer, reading, run, vote

from rj_studio_ai.livia_pg.quote_proof import _index


@pytest.fixture(autouse=True)
def contextual(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")


def variant(key, cents):
    return dict(
        FACTS["service:" + key],
        price=dict(kind="variant", variants=[dict(id="rit", name="Simples", cents=cents)]),
    )


@pytest.mark.parametrize(
    "change",
    [
        dict(status="inactive"),
        dict(status="archived"),
        dict(id="other"),
        dict(availability="unavailable"),
        dict(
            price=dict(
                kind="fixed", cents=5500, variants=[dict(id="rit", name="Simples", cents=6500)]
            )
        ),
    ],
)
def test_variant_does_not_restore_invalid_publication(change):
    item = variant("iris", 6500) | change
    text = "Design simples por R$ 65."
    ballot = vote("prices", claims=[("price", "prices")])
    row, _ = run(
        reading(text, groups=[[item["id"] + ":rit"]]),
        ballot,
        facts={"service:iris": item},
        repair=answer(text),
        again=ballot,
        message="Quanto fica o mais simples?",
    )
    assert not row["final"] and not row.get("quote")


@pytest.mark.parametrize(
    ("selected", "accepted"), [("iris:rit", True), ("verb:rit", False), ("rit", False)]
)
def test_reused_variant_ids_are_not_swappable(selected, accepted):
    text = "Design simples por R$ 65."
    ballot = vote("prices", claims=[("price", "prices")])
    row, _ = run(
        reading(text, groups=[[selected]]),
        ballot,
        facts={"service:iris": variant("iris", 6500), "service:verb": variant("verb", 8800)},
        message="Quanto fica o mais simples?",
        repair=answer(text),
        again=ballot,
    )
    assert bool(row["final"]) is accepted
    if accepted:
        assert row["quote"][0]["items"][0]["service"] == "iris:rit"
    else:
        assert not row.get("quote")


def test_qualification_preserves_only_the_validated_options():
    facts = {"service:iris": variant("iris", 6500), "service:verb": variant("verb", 8800)}
    base = _index(facts)
    extra = _index(facts, qualified=True)
    assert base["rit"] is None
    assert extra == base | {
        "iris:rit": ("service:iris", 6500, False),
        "verb:rit": ("service:verb", 8800, False),
    }
    facts["service:iris"]["status"] = "inactive"
    assert "iris:rit" not in _index(facts, qualified=True)
