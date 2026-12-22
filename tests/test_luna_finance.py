"""Real local Worker + authenticated PG journal. Provider and customer are synthetic."""

import os

import pytest
from test_pg_pilot import A
from test_pg_pilot import salon as salon_fixture
from test_ycloud_live import SENDER
from test_ycloud_usage import metric

from rj_studio_ai.domain import InboundMessage
from rj_studio_ai.generation import GenerationFailure
from rj_studio_ai.luna_finance import paid_call
from rj_studio_ai.providers.base import OutboundOutcomeUnknown
from rj_studio_ai.waha_monthly_budget import MODEL
from rj_studio_ai.ycloud_policy import PURPOSES, YCloudModelReservation, call_key, logical_identity

salon = salon_fixture
pytestmark = [
    pytest.mark.skipif(
        os.getenv("LIVIA_WORKER_TEST") != "1" or os.getenv("LIVIA_PG_TEST") != "1",
        reason="disposable PG + local workerd only",
    ),
    pytest.mark.parametrize("salon", ["single"], indirect=True),
]
wire = {"model": MODEL, "store": False, "max_output_tokens": 1024}
message = InboundMessage("ycloud", "synthetic", A, SENDER, "Oi")
identity = logical_identity(message.provider_message_id)


def call(lab, purpose, invoke=lambda: ("Oi", metric()), **kwargs):
    return paid_call(
        lab.state.suggestion_generator,
        message,
        purpose,
        wire,
        invoke,
        gate=lab.state.store.pg.gate,
        **kwargs,
    )


@pytest.mark.parametrize("count", [2, 4])
def test_signed_purpose_settlements_and_one_capture(salon, count):
    witness = salon.state.store.witness
    journal = salon.state.journal
    for purpose in PURPOSES[:count]:
        checks = []

        def eligible(reserved, checks=checks):
            checks.append(reserved)
            return journal.unresolved == reserved

        assert call(salon, purpose, eligible=eligible) == ("Oi", metric())
        assert checks == [False, True]
        with pytest.raises(GenerationFailure, match="already_reserved"):
            call(salon, purpose)
        if purpose in {"generation", "correction"}:
            with pytest.raises(OutboundOutcomeUnknown):
                witness.consume(identity, "b" * 64)
    witness.consume(identity, "c" * 64)
    with pytest.raises(OutboundOutcomeUnknown):
        witness.consume(identity, "d" * 64)
    journal.refresh()
    remote = witness.command("status")
    assert remote["models"] == journal.calls == count
    assert remote["submissions"] == 1
    assert journal.monthly_budget_status()["reserved_microbrl"] == count * 216
    assert remote["monthly_ai_budget"]["reserved_microbrl"] == count * 216
    assert [receipt["purpose"] for receipt in journal.credits.values()] == list(PURPOSES[:count])
    assert not salon.sent and not journal.unresolved


@pytest.mark.parametrize("failed", PURPOSES)
def test_ambiguous_call_never_reuses_or_credits_its_grant(salon, failed):
    journal = salon.state.journal
    witness = salon.state.store.witness

    def timeout():
        raise GenerationFailure("provider_timeout")

    for purpose in PURPOSES:
        if purpose == failed:
            with pytest.raises(GenerationFailure, match="provider_timeout"):
                call(salon, purpose, timeout)
            break
        call(salon, purpose)
    journal.refresh()
    key = call_key(identity, failed)
    assert key in journal.retired_unknown_models and key not in journal.credits
    with pytest.raises(GenerationFailure, match="already_reserved"):
        call(salon, failed)
    with pytest.raises(OutboundOutcomeUnknown):
        witness.consume(identity, "d" * 64)
    remote = witness.command("status")
    assert not remote["submissions"]
    assert remote["models"] == PURPOSES.index(failed) + 1
    expected = PURPOSES.index(failed) * 216 + journal.model_reservations[key]["amount_microbrl"]
    assert remote["monthly_ai_budget"]["reserved_microbrl"] == expected
    assert journal.monthly_budget_status()["reserved_microbrl"] == expected


def test_lost_receipt_retries_settlement_only_and_refuses_legacy_attempt(salon, monkeypatch):
    witness = salon.state.store.witness
    journal = salon.state.journal
    original = witness.command
    call(salon, "generation")
    with pytest.raises(GenerationFailure, match="denied"):
        call(salon, "correction")
    with pytest.raises(GenerationFailure, match="denied"):
        YCloudModelReservation(witness, correction_check=lambda _: True).reserve_local(
            journal, message, input_tokens=1000, output_tokens=1024, model=MODEL
        )

    def lost(action, **fields):
        result = original(action, **fields)
        if action == "settle_model":
            raise TimeoutError()
        return result

    with monkeypatch.context() as patch:
        patch.setattr(witness, "command", lost)
        with pytest.raises(GenerationFailure, match="usage_unverified"):
            call(salon, "audit")
        with pytest.raises(GenerationFailure, match="denied"):
            call(salon, "correction")
    assert journal.monthly_budget_status()["pending_usage_settlements"] == 1
    YCloudModelReservation(witness).reconcile(journal)
    assert len(journal.credits) == 2
    assert journal.monthly_budget_status()["reserved_microbrl"] == 432
    assert witness.command("status")["models"] == 2
    assert not salon.sent
