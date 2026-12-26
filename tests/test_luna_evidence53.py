"""The factual vote cannot turn an ungrounded quantity into a personal fact."""

import pytest
from test_luna_review52 import FACTS, data, reading, run, vote

from rj_studio_ai.livia_pg import crm52, dialogue

WEIGHT = dict(
    id="f1",
    type="number",
    name="Peso em gramas",
    fill=True,
    purpose="Aplicação",
    visibility="care",
    services=[],
    use=True,
    days=180,
    version=1,
)


def measurement(value, **overrides):
    return (
        dict(
            kind="field",
            subject="self",
            field="f1",
            value=value,
            when=None,
            service=None,
            condition=None,
            value_source=None,
        )
        | overrides
    )


@pytest.mark.parametrize("historical", [False, True])
@pytest.mark.parametrize(
    ("source", "value", "ok"),
    [
        ("180 gramas.", "80", False),
        ("80 g", "80", True),
        ("180g", "180", True),
        ("180,5 g", "180", False),
        ("180.5 g", "5", False),
        ("180,5 g", "180,5", True),
        ("-80 g", "80", False),
        ("80 cm", "80", False),
        ("80 kg", "80", False),
        ("R$ 80", "80", False),
        ("18:30", "30", False),
        ("80%", "80", False),
    ],
)
def test_bound_quantity(monkeypatch, historical, source, value, ok):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    message = "Anota o valor anterior." if historical else source
    delta = measurement(value, value_source="h0" if historical else None)
    row, wires = run(
        reading(f"Anotei {value} g.", refs=["customer", "h0"], events=[delta]),
        vote("customer", "h0", claims=[("operation", "field_updates")]),
        repair=dict(message="Vou conferir.", shown=[]),
        again=vote("customer"),
        history=[dict(role="user", content=source if historical else "Oi")],
        message=message,
        facts=dict(FACTS, care_context={"fields": [WEIGHT]}),
    )
    assert bool(data(wires["audit"]).get("field_updates")) is ok
    assert bool(row.get("field_updates")) is ok
    assert (row.get("final") == f"Anotei {value} g.") is ok
    parsed = crm52.Event.model_validate(row["events"][0])
    fact = crm52._fact(
        None, None, parsed, {"f1": WEIGHT}, set(), sourced=0 in row.get("sourced_values", [])
    )
    assert bool(fact) is ok


def test_cropped_provenance_and_explicit_source_are_not_trusted():
    event = crm52.Event.model_validate(measurement("80", quote="80 g"))
    for ref in ("h0", "h1"):
        item = event.model_copy(update=dict(value_source=ref))
        assert dialogue.field_changes(
            [item],
            {"h0": dict(role="assistant", content="80 g")},
            {"care_context": {"fields": [WEIGHT]}},
        ) == ({}, [])
