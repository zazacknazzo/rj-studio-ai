"""A personal suggestion spends the same budget but never consumes the delivery turn."""

from contextlib import nullcontext
from types import SimpleNamespace

import pytest
from test_ycloud_continuous import configure
from test_ycloud_continuous import continuous as continuous_fixture
from test_ycloud_usage import metric

from rj_studio_ai.domain import InboundMessage
from rj_studio_ai.generation import GenerationFailure
from rj_studio_ai.waha_monthly_budget import MODEL
from rj_studio_ai.ycloud_policy import (
    YCloudModelReservation,
    call_key,
    draft_identity,
    logical_identity,
    settlement_receipt,
)

continuous = continuous_fixture


def test_draft_and_return_have_distinct_replay_safe_model_receipts(continuous):
    _, app, _, _, witness, _ = continuous
    assert configure(app).status_code == 200
    journal = app.state.journal
    journal.change("resume")
    message = InboundMessage("ycloud", "synthetic", "caller", "desk", "Oi")
    automatic = logical_identity(message.provider_message_id)
    draft = draft_identity(message.provider_message_id)
    assert draft != automatic
    bounds = dict(model=MODEL, input_tokens=1000, output_tokens=1024)

    def command(action, **fields):
        key = call_key(fields["identity"], fields["purpose"])
        item = journal.model_reservations[key]
        assert item["digest"] == fields["digest"]
        if action == "model":
            grant = {k: fields[k] for k in ("identity", "purpose", "digest")}
            return dict(active=True, revoked=False, policy=witness.policy, model_grant=grant)
        assert action == "settle_model"
        return dict(usage_settlement=settlement_receipt(key, item, 216))

    witness.command = command
    for identity in (draft, automatic):
        assert automatic not in journal.model_reservations
        for purpose in ("generation", "audit"):
            stage = YCloudModelReservation(witness, draft=identity == draft, purpose=purpose)
            assert stage.key(message) == call_key(identity, purpose)
            stage.reserve_local(journal, message, **bounds)
            stage(message, **bounds)
            journal.settle(known=True)
            stage.confirm(journal, message, metric())
            journal.refresh()
            assert stage.key(message) in journal.credits
            with pytest.raises(GenerationFailure, match="already_reserved"):
                stage.reserve_local(journal, message, **bounds)
    assert journal.calls == 4
    assert journal.monthly_budget_status()["reserved_microbrl"] == 4 * 216
    assert not witness.consumed


def test_personal_draft_requires_take_and_reserves_capacity_for_return(monkeypatch):
    pytest.importorskip("psycopg")
    from rj_studio_ai.livia_pg import owner_session, pilot, suggestions

    settings = SimpleNamespace(
        owner_persona="demo",
        ycloud_phone="desk",
        llm_input_token_budget=1000,
        openai_max_output_tokens=1024,
    )
    store = SimpleNamespace(
        settings=settings,
        journal=SimpleNamespace(
            lock=nullcontext(), suggestions_enabled=True, model_reservations={}
        ),
        owner_window=SimpleNamespace(limits=SimpleNamespace(operator_replies=False)),
    )
    monkeypatch.setattr(owner_session, "current", lambda _: True)
    monkeypatch.setattr(owner_session, "in_window", lambda *_: True)
    monkeypatch.setattr(suggestions, "inbound", lambda *_: (1, "one", "caller", "desk", "Oi"))
    monkeypatch.setattr(suggestions, "_key", lambda *_: "revision")
    monkeypatch.setattr(pilot, "includes", lambda *_: True)

    def available(_, purpose, bounds, *, reserve_turn):
        assert purpose == "generation" and reserve_turn
        assert bounds == dict(input_tokens=1000, output_tokens=1024)
        return room

    monkeypatch.setattr(owner_session, "permits_call", available)

    def review(mode="ready"):
        data = dict(chat=dict(id="demo"), latest="m1", reply_mode=mode, can_reply=mode == "ready")
        suggestions.offer(store, None, data, 1)
        return data

    room = True
    assert "suggestible" not in review()
    store.owner_window.limits.operator_replies = True
    assert "suggestible" not in review("take")
    assert review()["suggestible"] == "revision"
    for key in (logical_identity("one"), draft_identity("one")):
        store.journal.model_reservations = {key: {}}
        assert "suggestible" not in review()
    store.journal.model_reservations = {}
    room = False
    assert "suggestible" not in review()
    store.journal.model_reservations[draft_identity("one")] = {}
    store.suggestions = {"demo": dict(revision="revision", text="Olá!")}
    assert review()["suggestion"]["text"] == "Olá!"
    store.journal.model_reservations[logical_identity("one")] = {}
    assert "suggestion" not in review()
    store.journal.model_reservations.pop(logical_identity("one"))
    monkeypatch.setattr(owner_session, "in_window", lambda *_: False)
    assert "suggestion" not in review()
