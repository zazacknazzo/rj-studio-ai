"""Operator-requested synthetic pilot check. Never authorizes or activates a channel."""

from contextlib import suppress
from datetime import UTC, datetime

from fastapi import HTTPException

from rj_studio_ai.providers.base import OutboundOutcomeUnknown

from . import pilot, recovery


def target(company, member):
    channel = getattr(company, "external_channel", None)
    if member["role"] != "operator":
        raise HTTPException(403)
    if channel is None or not pilot.supervised(channel.state.store.settings):
        raise HTTPException(409)
    state = channel.state
    store = state.store
    if store.pg.gate.store is not company or store.pg.gate.binding[0] != member["company"]:
        raise HTTPException(403)
    return state


def authority(state):
    # Read-only probe outside both local locks. A changed snapshot fails closed.
    # The account diagnostic retains the failure separately from the witness.
    with suppress(HTTPException):
        state.probe_account()
    try:
        return state.store.witness.command("status")
    except (OutboundOutcomeUnknown, ValueError):
        return None


def sample(state, remote):
    store = state.store
    journal = store.journal
    if not journal.lock.acquire(blocking=False):
        raise HTTPException(503)
    try:
        report = state.local_status()
        alerts = []
        with store._connect() as db:
            waiting = db.execute(
                "SELECT count(*) FROM message_processing WHERE state IN ('processing','retryable')"
            ).fetchone()[0]
            if pilot.blocked(db, journal):
                alerts.append("delivery_review")
        if not report["executors"]["started"] or report["executor_failure"]:
            alerts.append("executor")
        if not report["egress"] or report["operational_failure"] or not report["openai_configured"]:
            alerts.append("paused_or_blocked")
        if not report["connection_diagnostics"]["account_observation_current"]:
            alerts.append("account_stale")
        elif not report["connection_diagnostics"]["coexistence_verified"]:
            alerts.append("account_unverified")
        monthly = report["monthly_ai_budget"] or {}
        if not monthly.get("available") or monthly.get("alert_percent"):
            alerts.append("budget")
        try:
            if not isinstance(remote, dict):
                alerts.append("authority_unavailable")
            elif not recovery.reconciled(store, remote):
                alerts.append("reconciliation")
        except (OutboundOutcomeUnknown, ValueError, KeyError, TypeError, AttributeError):
            alerts.append("authority_unavailable")
        return dict(
            at=datetime.now(UTC).isoformat(),
            alerts=alerts,
            waiting=waiting,
            human=report["human_conversations"],
            valid_until=monthly.get("valid_until"),
            reserved=monthly.get("reserved_microbrl"),
        )
    finally:
        journal.lock.release()
