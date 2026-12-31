"""Reserve exactly one Responses request in both ledgers of a continuous channel."""

import json
from contextlib import nullcontext

from .generation import GenerationFailure
from .waha_monthly_budget import MODEL
from .ycloud_policy import PURPOSES, YCloudModelReservation
from .ycloud_usage import confirmed_usage, usage_cost


def _input_bound(wire):
    return len(json.dumps(wire, ensure_ascii=False).encode()) + 1024


def _output_limit(settings, purpose, wire, input_bound):
    normal = settings.openai_max_output_tokens
    if (
        purpose != "generation"
        or normal != 1024
        or getattr(settings, "v2_reply", None) != "free"
        or getattr(settings, "v2_schedule", None) != "internal"
        or wire.get("text", {}).get("format", {}).get("name") != "reading52"
    ):
        return normal
    # Luna reserves two input units per output token. Only use spare input
    # capacity, never increase the maximum reservation for the stage.
    spare = max(0, settings.llm_input_token_budget - input_bound)
    return min(getattr(settings, "v2_plan_output_tokens", normal), normal + spare // 2)


def channel_request(settings, purpose, wire):
    if wire.get("max_output_tokens") != 1024 or purpose != "generation":
        return wire
    limit = _output_limit(settings, purpose, wire, _input_bound(wire))
    if limit <= 1024:
        return wire
    return dict(wire, max_output_tokens=limit)


def paid_call(budgeted, message, purpose, wire, invoke, *, gate, eligible=None):
    """The caller owns the turn and decides what to do with the result. Never retry I/O."""
    invoked = False

    def attempt():
        nonlocal invoked
        invoked = True
        return invoke()

    try:
        with budgeted.observing() as generator:
            return _run(generator, message, purpose, wire, attempt, gate, eligible)
    except GenerationFailure as exc:
        exc.before_provider = not invoked
        raise


def _run(budgeted, message, purpose, wire, invoke, gate, eligible):
    from .livia_pg.pilot import draft_authority

    settings = budgeted.settings
    journal = budgeted.journal
    accounting = budgeted.reserve_external
    draft = draft_authority.get()
    if (
        purpose not in PURPOSES
        or (draft is not None and (draft[0].journal is not journal or draft[1] != message))
        or not isinstance(accounting, YCloudModelReservation)
        or not settings.installation_id
        or settings.ycloud_operation_mode != "continuous"
        or not gate.restricted
        or gate.private_test
        or wire.get("store") is not False
        or wire.get("model") != MODEL
        or settings.openai_model != MODEL
        or type(wire.get("max_output_tokens")) is not int
        or wire["max_output_tokens"] <= 0
    ):
        raise GenerationFailure("ycloud_unpriced_model_request")
    input_bound = _input_bound(wire)
    if wire["max_output_tokens"] > _output_limit(settings, purpose, wire, input_bound):
        raise GenerationFailure("ycloud_unpriced_model_request")
    if input_bound > settings.llm_input_token_budget:
        raise GenerationFailure("context_limit")
    bounds = dict(input_tokens=input_bound, output_tokens=wire["max_output_tokens"], model=MODEL)
    stage = YCloudModelReservation(
        accounting.witness,
        defer_reconciliation=True,
        purpose=purpose,
        correction_check=eligible,
        draft=draft is not None,
    )
    with journal.lock:
        if (
            not journal.permits_generation(message.customer_address)
            or (journal.manual_only and not journal.suggestions_enabled)
            or (eligible and not eligible(False))
        ):
            raise GenerationFailure("generation_authorization_changed")
        if getattr(settings, "owner_persona", None) or getattr(
            settings, "linked_owner_only", False
        ):
            from .livia_pg.owner_session import permits_call

            if not permits_call(
                accounting.witness.pilot_store, purpose, bounds, reserve_turn=draft is not None
            ):
                raise GenerationFailure("owner_budget_or_session_closed")
        revision = journal.control_revision
        stage.reserve_local(journal, message, **bounds)
    try:
        stage(message, **bounds)
        with journal.lock:
            journal.refresh()
            if journal.control_revision != revision or journal.paused or journal.policy_revoked:
                raise GenerationFailure("generation_authorization_changed")
    except Exception:
        # No provider I/O. A lost witness response may have consumed the grant.
        # Keep the local reservation at full value and never reuse the key.
        journal.settle(known=True)
        raise GenerationFailure("ycloud_external_model_reservation_denied") from None

    def settle(metric):
        try:
            usage_cost(
                confirmed_usage(metric),
                input_bound=input_bound,
                output_bound=bounds["output_tokens"],
            )
        except ValueError:
            journal.settle(known=False)
            return False
        journal.settle(known=True)
        stage.confirm(journal, message, metric)
        with journal.lock:
            return stage.key(message) in journal.credits

    try:
        from .livia_pg.owner_session import current, personal

        lock = journal.lock if personal(settings) else nullcontext()
        with lock, gate.lock:
            if not gate.permitted() or (
                personal(settings) and not current(accounting.witness.pilot_store)
            ):
                raise GenerationFailure("channel_disabled")
            interruptible = (
                draft is not None
                or personal(settings)
                or getattr(settings, "v2_reply", None) == "free"
            )
            if not interruptible:
                output, metric = invoke()
        if interruptible:
            # One durable model reservation is still outstanding. No second paid
            # call can enter, but the panel can take another conversation.
            output, metric = invoke()
    except GenerationFailure as error:
        if error.metric is None and error.error_code in {
            "channel_disabled",
            "deadline_before_call",
            "provider_configuration",
        }:
            # No provider request. Never reclaim or reuse a granted reservation.
            journal.settle(known=True)
            raise
        settle(error.metric)
        if stage.key(message) in journal.finished_unknown_models:
            stage.finish_unknown(journal, message, error)
        raise
    except BaseException:
        journal.settle(known=False)
        raise
    if not settle(metric):
        raise GenerationFailure("waha_usage_unverified", metric)
    return output, metric
