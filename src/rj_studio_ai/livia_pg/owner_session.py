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
    operator_replies: bool = False
    guest: str | None = Field(default=None, pattern="^[a-f0-9]{64}$", repr=False)


class Confirmation(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)
    audience_scope: str
    persona: str
    price_reviewed_ms: int
    owner_session: Limits


def linked(s):
    return getattr(s, "linked_owner_only", False) is True


def personal(s):
    """Either restricted surface must enforce the owner's one-shot grant."""
    return linked(s) or getattr(s, "owner_persona", None) is not None


def target(s):
    # A private sandbox receipt must never open the team's installation.
    if linked(s):
        return "linked:" + s.installation_id + ":" + s.v2_manager
    return s.owner_persona


def workspace(store):
    from . import desk
    from .owner_workspace import sandbox

    if not linked(store.settings):
        return sandbox(store.pg)
    pg = store.pg
    live = pg.desk
    return bool(
        live
        and live.store is store
        and live.own_agenda
        and desk.workspace(live.company) is live
        and pg.gate.team_freeze is not None
        and pg.gate.restricted
        and not pg.gate.maintenance
        and not pg.gate.plan["audio"]
        and not pg.journal.owner_persona
        and pg.permitted()
    )


def configured(s):
    return bool(
        personal(s)
        and (
            not linked(s)
            or (
                not s.owner_persona
                and s.v2_reply == "free"
                and s.installation_id
                and not s.recover_authorized
            )
        )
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
        session = result.get("owner_session")
        return (
            result.get("owner_version") == 1
            and result.get("purpose_version") == 1
            and pinned(result, self.limits)
            and session == self.limits.model_dump(exclude_defaults=True)
            and (
                not self.limits.operator_replies
                or (
                    result.get("owner_replies_version") == 1
                    and session.get("operator_replies") is True
                )
            )
        )


def _active(store, window):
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
        and target(s) == window.confirmation.persona
        and store.pg.binding == window.binding
        and workspace(store)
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


def operator_replies(store):
    if not personal(store.settings):
        return False
    with store.journal.lock:
        return current(store) and store.owner_window.limits.operator_replies


def includes(store, customer):
    """Only automatic turns may additionally use the temporary, pinned guest."""
    if pilot.includes(store.settings, customer):
        return True
    if not linked(store.settings) or not isinstance(customer, str):
        return False
    try:
        pilot.phone(customer)
    except ValueError:
        return False
    with store.journal.lock:
        return bool(
            customer != store.settings.ycloud_phone
            and current(store)
            and store.owner_window.limits.guest == pilot.participant(store.journal.scope, customer)
            and sha256(customer.encode()).hexdigest() not in store.journal.revoked
        )


def pinned(remote, limits):
    return limits.guest is None or (
        not limits.operator_replies
        and remote.get("guest_version") == 1
        and remote.get("guest_participant") == limits.guest
        and type(remote.get("guest_until_ms")) is int
        and remote["guest_until_ms"] >= limits.until_ms
    )


def admit(store, sent, customer):
    j = store.journal
    now = datetime.now(UTC)
    return (
        current(store)
        and includes(store, customer)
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
    row = db.execute(
        "SELECT customer_address FROM inbound_event_receipts WHERE provider='ycloud' "
        "AND provider_message_id=? AND channel_id=? "
        "AND message_occurred_at::timestamptz>?::timestamptz "
        "AND message_occurred_at::timestamptz<=received_at::timestamptz",
        (identity, store.settings.ycloud_phone, store.journal.admission_after.isoformat()),
    ).fetchone()
    return bool(row and includes(store, row[0]))


def submissions(db):
    return db.execute(
        "SELECT count(first_submission_at) FROM outbound_deliveries WHERE provider='ycloud'"
    ).fetchone()[0]


def _remaining(store, db, remote=None):
    # Manual attempts stay in the journal across personas. Only automatic
    # deliveries move to the archive when the owner switches workspaces.
    window = store.owner_window
    used = submissions(db) + len(store.journal.manual_attempts) - window.submissions
    if remote is not None and (
        not window.matches(remote) or (remote.get("owner_usage") or {}).get("submissions") != used
    ):
        return False
    return 0 <= used < window.limits.max_submissions


def time_to_send(store):
    # Keep time for the grant and transport (5 s each) before consuming a
    # one-shot manual attempt. Both boundaries still check the exact expiry.
    window = store.owner_window
    return (
        window is not None
        and window.deadline - monotonic() > 10
        and window.limits.until_ms - int(datetime.now(UTC).timestamp() * 1000) > 10_000
    )


def can_submit(store, *, remote=None):
    if not personal(store.settings):
        return True
    with store.journal.lock:
        if not current(store) or not time_to_send(store):
            return False
        with store._connect() as db:
            return _remaining(store, db, remote)


def permits_call(store, purpose, bounds, *, reserve_turn=False):
    if not personal(store.settings):
        return True
    if not current(store):
        return False
    w, j = store.owner_window, store.journal
    cost = microbrl(reservation_cost(bounds["input_tokens"], bounds["output_tokens"]))
    calls = j.calls - w.calls
    required = 2 if purpose in ("generation", "correction") else 1
    if reserve_turn:
        # A draft must leave enough for the author and auditor on return.
        required += 2
    if required > 1:
        # Future calls are budgeted at their configured maximum.
        cost += (required - 1) * microbrl(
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
            and _remaining(store, db)
        )


def activate(store, remote):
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
            or not workspace(store)
            or (proof.owner_session.guest and not linked(s))
            or not pinned(remote, proof.owner_session)
            or (linked(s) and proof.owner_session.operator_replies)
            or not j.paused
            or j.manual_only
            or j.suggestions_enabled
            or j.continuity_enabled
            or sha256(s.ledger_owner.encode()).hexdigest() in j.revoked
            or proof.audience_scope != audience
            or proof.persona != target(s)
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
            or (proof.owner_session.operator_replies and remote.get("owner_replies_version") != 1)
            or not recovery.reconciled(store, remote, activating=True)
        ):
            raise ValueError()
        with store._connect() as db:
            # Reopening the channel does not release an operator's pause. Only the
            # opted-in owner can continue a held chat, with a fresh admission cutoff.
            if (
                pilot.blocked(db, j)
                or (
                    proof.owner_session.operator_replies
                    and not db.execute("SELECT to_regclass('public.operator_returns')").fetchone()[
                        0
                    ]
                )
                or db.execute(
                    "SELECT 1 FROM message_processing WHERE state IN ('processing','retryable')"
                    " UNION ALL SELECT 1 FROM conversation_automation_controls a"
                    " JOIN conversations c ON c.id=a.conversation_id WHERE a.paused=1"
                    " AND NOT (?=1 AND c.provider='ycloud' AND c.customer_address=?"
                    " AND a.channel_id=?) LIMIT 1",
                    (int(proof.owner_session.operator_replies), s.ledger_owner, s.ycloud_phone),
                ).fetchone()
            ):
                raise ValueError()
            count = submissions(db) + len(j.manual_attempts)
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
            owner_session=window.limits.model_dump(exclude_defaults=True),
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
