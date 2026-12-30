"""Prepare an operation without holding a transaction over either Luna call.

Only the reviewed outcome may be materialized, alongside the outbox entry in
StudioResponder's store transaction. No reply words are available to this layer.
"""

from copy import deepcopy
from dataclasses import dataclass

from rj_studio_ai.generation import GenerationFailure

from . import agenda52


class _Discard(Exception):
    pass


@dataclass
class PreparedVisit:
    operation: object
    preview: dict

    def matches(self, result):
        if not result or result.get("kind") != "receipt":
            return False
        # New bookings receive their database id on commit. Existing visit ids,
        # versions, stages, amounts, owner-scoped choices and dependencies must match.
        reference = deepcopy(self.preview)
        if reference.get("completed") == "book" and (result.get("saved") or {}).get("id"):
            reference["saved"]["id"] = result["saved"]["id"]
        return reference == result


def prepare(calendar, plan):
    """Exercise the actual constraints. Keep lookup state only, never a preview write."""
    with calendar.store.journal.lock, calendar.store._connect() as db:
        token = list(calendar.token)
        try:
            with db._db.transaction():
                proof = calendar.execute(plan.model_copy(deep=True), True)
                if proof and proof["kind"] == "receipt":
                    calendar.pending = PreparedVisit(plan.model_copy(deep=True), deepcopy(proof))
                    raise _Discard
                if not proof or proof["kind"] in {"identity_review", "unavailable"}:
                    raise _Discard
        except _Discard:
            calendar.token[:] = token
        return proof


def _discard(row, preview, why):
    row["agenda_preview"] = {k: v for k, v in preview.items() if k != "saved"}
    row["evidence"]["agenda_proof"] = dict(kind="not_committed")
    row.pop("receipt_reported", None)
    row.pop("appointment", None)
    row.pop("quote", None)
    row["effects_denied"] = True
    row["final"] = None
    if row["status"] == "approved":
        row.update(status="review", validation=why)


def reconcile(calendar, db, row, apply):
    """Caller owns the store transaction up to and including complete_generation."""
    pending = calendar.pending
    calendar.pending = None
    inbound = calendar.claim.inbound_message_id
    token = list(calendar.token)
    if row["status"] == "approved" and row.get("final") and row.get("receipt_reported"):
        candidate = deepcopy(row)
        candidate["care_snapshot"] = calendar.token
        try:
            with db._db.transaction():
                proof = calendar.run(
                    agenda52.execute,
                    calendar.message,
                    calendar.current,
                    pending.operation,
                    approved=True,
                    token=calendar.token,
                    reviewed_delivery=True,
                )
                if not pending.matches(proof):
                    raise _Discard
                candidate["evidence"]["agenda_proof"] = proof
                apply(calendar.store, db, inbound, candidate)
                if candidate["status"] != "approved" or not candidate.get("final"):
                    raise _Discard
                calendar.token[:] = candidate["care_snapshot"]
                if not calendar.current():
                    raise _Discard
                row.update(candidate)
                return
        except _Discard:
            calendar.token[:] = token
            row["preparation_failure"] = candidate.get("validation") or "changed_before_commit"
        except GenerationFailure as error:
            # A guard can still refuse the write after the last review. The
            # savepoint has rolled back. Discard this preview and keep the pump alive.
            if error.error_code not in {"deadline_before_call", "superseded", "budget"}:
                raise
            calendar.token[:] = token
            status = "timeout" if error.error_code == "deadline_before_call" else error.error_code
            row.update(status=status, failure=error.error_code)
    _discard(row, pending.preview, row.get("preparation_failure") or "no_approved_reply")
    apply(calendar.store, db, inbound, row)
