"""Compare a paused boot with external evidence; never activate the witness."""

import os
from pathlib import Path

from . import pilot


def installation_matches(store):
    journal = store.journal
    policy = journal.persistent_policy
    if not policy or not store.pg.gate.restricted or not store.pg.permitted():
        return False
    # This host-only approval is deliberately outside the transferable state.
    path = Path("/run/livia-approvals") / pilot.approval(store.settings, journal.scope)
    try:
        return (
            not path.is_symlink()
            and path.stat().st_uid == os.getuid()
            and not path.stat().st_mode & 0o077
            and path.read_text().strip() == f"{policy['id']}:{journal.company_limit}"
        )
    except OSError:
        return False


def manual_blocked(db, journal):
    receipts = list(getattr(journal, "manual_accepted", {}).values())
    if len(getattr(journal, "manual_attempts", {})) != len(receipts):
        return True
    return bool(
        receipts
        and db.execute(
            "SELECT 1 FROM pending_delivery_statuses WHERE provider='ycloud' "
            "AND status='failed' AND encode(sha256(convert_to(provider_message_id,'UTF8')),'hex')"
            "=ANY(?::text[]) LIMIT 1",
            (receipts,),
        ).fetchone()
    )


def reconciled(store, remote, *, activating=False):
    journal = store.journal
    if not pilot.matches(store.settings, journal.scope, remote) or (
        pilot.supervised(store.settings) and not pilot.valid(store.settings)
    ):
        return False
    if not installation_matches(store):
        return False
    budget = journal.monthly_budget_status() or {}
    external = remote.get("monthly_ai_budget") or {}
    with store._connect() as db:
        if manual_blocked(db, journal):
            return False
        attempts, unsafe = db.execute(
            "SELECT count(first_submission_at), count(*) FILTER "
            "(WHERE state IN ('sending','pending','retryable','unknown','failed')) "
            "FROM outbound_deliveries WHERE provider='ycloud'"
        ).fetchone()
    if getattr(store.settings, "installation_id", None):
        attempts += len(journal.manual_attempts)
        if not store.settings.free_service_verified:
            return False
        service = remote.get("service") or {}
        used = service.get("used")
        if (
            type(used) is not int
            or not 0 <= used <= 1000
            or not service.get("period")
            or external.get("limit_microbrl") != journal.company_limit
            or external.get("models") != budget["models_reserved"]
            or (
                service["period"] == budget["period"]
                and used + external.get("submissions", 1000) >= 1000
            )
        ):
            return False
    return bool(
        not unsafe
        and not journal.unresolved
        and not journal.policy_revoked
        and remote.get("active") is (not activating)
        and remote.get("revoked") is False
        and remote.get("policy") == journal.persistent_policy
        and not remote.get("audience_authorization")
        and not remote.get("audio_authorization")
        and remote.get("models") == journal.calls
        and remote.get("submissions") == attempts
        and budget.get("available")
        and external.get("period") == budget["period"]
        and external.get("reserved_microbrl") == budget["reserved_microbrl"]
        and 0 <= external.get("submissions", -1) < budget["monthly_submission_cap"]
        and 0 <= external.get("models", -1) < budget["monthly_model_cap"]
    )
