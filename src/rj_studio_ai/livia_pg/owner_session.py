"""A host-confirmed, one-shot window on the existing continuous YCloud ledger."""

from dataclasses import dataclass
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from time import monotonic

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from rj_studio_ai.livia_local.companies import private_file
from rj_studio_ai.providers.base import OutboundOutcomeUnknown
from rj_studio_ai.waha_monthly_budget import MODEL, PROFILE, microbrl, period, reservation_cost

from . import interpret, pilot, recovery

APPROVALS = Path("/run/livia-approvals")


class Limits(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)
    id: str = Field(pattern="^[a-f0-9]{32}$")
    until_ms: int
    max_calls: int = Field(ge=2, le=100)
    max_submissions: int = Field(ge=1, le=50)
    max_microbrl: int = Field(ge=1, le=10_444_800)


class Confirmation(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)
    audience_scope: str
    persona: str
    price_reviewed_ms: int
    owner_session: Limits


def personal(s):
    return getattr(s, "owner_persona", None) is not None


def configured(s):
    return bool(
        personal(s)
        and s.supervised_pilot
        and s.general_inbound is False
        and s.audience_epoch > 0
        and tuple(s.ycloud_participants) == (s.ledger_owner,)
        and s.ledger_owner != s.ycloud_phone
        and s.v2_schedule == "internal"
        and s.v2_manager
        and s.openai_model == MODEL
        and interpret.mode() == "contextual"
    )


def _proof(path):
    private_file(path)
    if path.stat().st_mode & 0o077:
        raise PermissionError()
    return Confirmation.model_validate_json(path.read_bytes())


@dataclass(frozen=True)
class Window:
    confirmation: Confirmation
    path: Path
    deadline: float
    revision: int
    calls: int
    reserved: int
    submissions: int
    binding: str

    @property
    def limits(self):
        return self.confirmation.owner_session

    def matches(self, result):
        return (
            result.get("owner_version") == 1
            and result.get("purpose_version") == 1
            and result.get("owner_session") == self.limits.model_dump()
        )


def _active(store, window):
    from .owner_workspace import sandbox

    j, s = store.journal, store.settings
    return bool(
        window
        and not j.paused
        and not j.manual_only
        and not j.suggestions_enabled
        and not j.continuity_enabled
        and not j.policy_revoked
        and not j.audio_authorization
        and not j.audience_authorization
        and j.control_revision == window.revision
        and j.admission_after
        and monotonic() < window.deadline
        and int(datetime.now(UTC).timestamp() * 1000) < window.limits.until_ms
        and configured(s)
        and pilot.valid(s)
        and pilot.approval(s, j.scope) == window.confirmation.audience_scope
        and s.owner_persona == window.confirmation.persona
        and store.pg.binding == window.binding
        and sandbox(store.pg)
        and sha256(s.ledger_owner.encode()).hexdigest() not in j.revoked
        and _proof(window.path) == window.confirmation
    )


def current(store):
    if not personal(store.settings):
        return True
    # Replay restores the base pause before applying YCloud entries. Reading
    # that intermediate state would destroy a valid one-shot approval forever.
    with store.journal.lock:
        try:
            if _active(store, getattr(store, "owner_window", None)):
                return True
        except (ValueError, OSError):
            pass
        # Losing the approval, time or binding is terminal even if it later reappears.
        store.owner_window = None
        return False


def admit(store, sent, customer):
    j = store.journal
    now = datetime.now(UTC)
    return (
        current(store)
        and customer == store.settings.ledger_owner
        and j.admission_after < sent <= now
        and (now - sent).total_seconds() <= 300
        and bool((j.monthly_budget_status() or {}).get("available"))
        and recovery.installation_matches(store)
    )


def in_window(store, db, identity):
    if not personal(store.settings):
        return True
    if not current(store):
        return False
    return bool(
        db.execute(
            "SELECT 1 FROM inbound_event_receipts WHERE provider='ycloud' "
            "AND provider_message_id=? AND customer_address=? AND channel_id=? "
            "AND message_occurred_at::timestamptz>?::timestamptz "
            "AND message_occurred_at::timestamptz<=received_at::timestamptz",
            (
                identity,
                store.settings.ledger_owner,
                store.settings.ycloud_phone,
                store.journal.admission_after.isoformat(),
            ),
        ).fetchone()
    )


def submissions(db):
    return db.execute(
        "SELECT count(first_submission_at) FROM outbound_deliveries WHERE provider='ycloud'"
    ).fetchone()[0]


def permits_call(store, purpose, bounds):
    if not personal(store.settings):
        return True
    if not current(store):
        return False
    w, j = store.owner_window, store.journal
    cost = microbrl(reservation_cost(bounds["input_tokens"], bounds["output_tokens"]))
    calls = j.calls - w.calls
    required = 2 if purpose in ("generation", "correction") else 1
    if required == 2:
        # Leave room for a full factual audit before buying a new author pass.
        cost += microbrl(
            reservation_cost(
                store.settings.llm_input_token_budget, store.settings.openai_max_output_tokens
            )
        )
    budget = j.monthly_budget_status()
    with store._connect() as db:
        return (
            budget["available"]
            and budget["remaining_microbrl"] >= cost
            and budget["models_reserved"] + required <= budget["monthly_model_cap"]
            and 0 <= calls <= w.limits.max_calls - required
            and 0 <= microbrl(j.reserved_microusd - w.reserved) <= w.limits.max_microbrl - cost
            and 0 <= submissions(db) - w.submissions < w.limits.max_submissions
        )


def activate(store, remote):
    from .owner_workspace import sandbox

    j, s = store.journal, store.settings
    audience = pilot.approval(s, j.scope)
    path = APPROVALS / (audience + ".owner.json")
    try:
        proof = _proof(path)
        now = j.budget_clock()
        until = proof.owner_session.until_ms
        budget = j.monthly_budget_status()
        pair = 2 * microbrl(reservation_cost(s.llm_input_token_budget, s.openai_max_output_tokens))
        if (
            not configured(s)
            or not sandbox(store.pg)
            or not j.paused
            or j.manual_only
            or j.suggestions_enabled
            or j.continuity_enabled
            or sha256(s.ledger_owner.encode()).hexdigest() in j.revoked
            or proof.audience_scope != audience
            or proof.persona != s.owner_persona
            or not 0 <= now - proof.price_reviewed_ms <= 15 * 60_000
            or not 0 < until - now <= 120 * 60_000
            or period(now) != period(until - 1)
            or until > j.monthly_budget["valid_until"]
            or j.monthly_budget["profile"] != PROFILE
            or not budget["available"]
            or min(proof.owner_session.max_microbrl, budget["remaining_microbrl"]) < pair
            or budget["models_reserved"] + 2 > budget["monthly_model_cap"]
            or budget["pending_usage_settlements"]
            or remote.get("owner_version") != 1
            or remote.get("purpose_version") != 1
            or not recovery.reconciled(store, remote, activating=True)
        ):
            raise ValueError()
        with store._connect() as db:
            if (
                pilot.blocked(db, j)
                or db.execute(
                    "SELECT 1 FROM message_processing WHERE state IN ('processing','retryable')"
                    " UNION ALL SELECT 1 FROM conversation_automation_controls WHERE paused=1"
                    " LIMIT 1"
                ).fetchone()
            ):
                raise ValueError()
            count = submissions(db)
        window = Window(
            proof,
            path,
            monotonic() + (until - now) / 1000,
            j.control_revision + 1,
            j.calls,
            j.reserved_microusd,
            count,
            store.pg.binding,
        )
        result = store.witness.command(
            "activate",
            operator=True,
            expected_revision=remote["revision"],
            policy_id=store.witness.policy_id,
            audience_scope=audience,
            owner_session=window.limits.model_dump(),
        )
        if (
            not window.matches(result)
            or result.get("owner_usage") != dict(calls=0, submissions=0, microbrl=0)
            or not recovery.reconciled(store, result)
            or monotonic() >= window.deadline
            or _proof(path) != proof
        ):
            raise ValueError()
        store.owner_window = window
    except (OSError, ValueError, KeyError, TypeError, OutboundOutcomeUnknown):
        raise HTTPException(409, "owner_session_unconfirmed") from None
