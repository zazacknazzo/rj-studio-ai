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
    if remote.get("price_review") != getattr(journal, "price_review", None):
        return False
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
        attempts += sum(row["attempts"] for row in getattr(journal, "owner_archive", {}).values())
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


def renew_prices(store, evidence, *, service_total):
    """Operator maintenance only. A lost receipt is recovered by reading status."""
    from hashlib import sha256

    from rj_studio_ai.ycloud_policy import PRICE_REVIEW, REVIEW_AT

    j = store.journal
    with j.lock:
        j.refresh()
        now = j.budget_clock()
        remote = store.witness.command("status")
        budget = j.monthly_budget_status()
        external = remote["monthly_ai_budget"]
        service = remote["service"]
        prior = service["used"] if service["period"] == budget["period"] else 0
        if (
            not j.paused
            or j.unresolved
            or j.policy_revoked
            or j.price_review
            or not installation_matches(store)
            or not store.settings.free_service_verified
            or not pilot.matches(store.settings, j.scope, remote)
            or not 0 < j.company_limit <= 30_000_000
            or not max(REVIEW_AT, j.budget_last_at) <= now < PRICE_REVIEW["valid_until"]
            or sha256(evidence).hexdigest() != PRICE_REVIEW["sha256"]
            or remote["active"]
            or remote["revoked"]
            or remote["policy"] != j.persistent_policy
            or external["period"] != budget["period"]
            or type(service_total) is not int
            or external["limit_microbrl"] != j.company_limit
            or external["reserved_microbrl"] != budget["reserved_microbrl"]
            or external["models"] != budget["models_reserved"]
            or not 0 <= service_total == prior + external["submissions"] < 1000
        ):
            raise ValueError("price_review_requires_evidence")
        if not remote.get("price_review"):
            remote = store.witness.command(
                "review_prices",
                operator=True,
                expected_revision=remote["revision"],
                policy_id=j.persistent_policy["id"],
                period=budget["period"],
                service_total=service_total,
                review=PRICE_REVIEW,
            )
        if remote.get("price_review") != PRICE_REVIEW or remote["active"]:
            raise ValueError("price_review_not_confirmed")
        j.append(
            dict(
                kind="ycloud_price_review",
                review=PRICE_REVIEW,
                policy_id=j.persistent_policy["id"],
                at=now,
                control_revision=j.control_revision,
                authority_revision=remote["revision"],
            )
        )
        j.refresh()
