"""An observation is never a transport instruction or an editorial verdict."""

import json

import pytest
from test_luna_c import play, vote

from rj_studio_ai.livia_pg import interpret

EVENT = dict(
    kind="query", service=None, quote="tudo bem?", subject="self", when=None, condition=None
)


@pytest.mark.parametrize("stage", ["observe", "apply"])
@pytest.mark.parametrize("events", [[], [EVENT], [EVENT] * 2])
@pytest.mark.parametrize(
    "prose",
    [
        "Claro.",
        "O que você mais quer preservar? E o que te preocupa quando pensa na mudança?",
        "  🌻\n" + "Fique à vontade. " * 32,
    ],
)
def test_literal(monkeypatch, stage, events, prose):
    monkeypatch.setenv("LIVIA_INTERPRETATION", stage)
    row, calls = play(json.dumps(dict(message=prose, events=events)), vote())
    assert row["final"] == prose and row["events"] == events[:1]
    assert len(calls) == 2 and "events" not in calls[-1][1]["input"][0]["content"]
    assert calls[0][1]["text"]["format"]["strict"]
    assert all(w["max_output_tokens"] == 1024 for _, w in calls)


def test_no_side_effect_on_observation_or_repair(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "observe")
    row, calls = play(
        json.dumps(dict(message="agendado", events=[])),
        vote(False),
        json.dumps(dict(message="Oi", events=[EVENT])),
        vote(),
    )
    assert row["events"] == [] and len(calls) == 4
    interpret.reconcile(None, None, 1, row)


@pytest.mark.parametrize(
    "patch",
    [dict(quote="outra fala"), dict(condition="se puder"), dict(when="amanhã"), dict(quote="")],
)
def test_bad_evidence_never_means_consent(monkeypatch, patch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "apply")
    row, _ = play(json.dumps(dict(message="Oi", events=[EVENT | patch])), vote())
    assert "events" not in row and row["final"] == "Oi"
    interpret.reconcile(None, None, 1, row)


def test_reject_extra_authority(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "apply")
    row, calls = play(json.dumps(dict(message="Oi", events=[dict(EVENT, customer="2")])))
    assert "events" not in row and row["final"] is None and len(calls) == 1
