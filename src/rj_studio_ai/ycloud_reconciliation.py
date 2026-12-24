"""Reconcile an exact provider acceptance; never rearm an intent or submit HTTP."""

import hashlib
import json
from datetime import UTC, datetime

from rj_studio_ai.domain import DeliveryStatus, OutboundMessage
from rj_studio_ai.providers.ycloud import encode_message


def reconcile_ycloud(store, api, *, delivery_id, provider_message_id, expected_revision):
    journal = store.journal

    def current():
        journal.refresh()
        if (
            not journal.paused
            or journal.unresolved
            or journal.control_revision != expected_revision
        ):
            raise ValueError("ycloud_reconciliation_requires_current_pause")
        with store._connect() as c:
            row = c.execute(
                "SELECT d.submission_key,d.payload_fingerprint,d.provider_channel_id,"
                "d.recipient_address,m.body,d.attempt_count FROM outbound_deliveries d "
                "JOIN messages m ON m.id=d.outbound_message_id WHERE d.id=? "
                "AND d.provider='ycloud' AND d.state='unknown' AND d.status_conflict=0 "
                "AND d.submission_started_at IS NOT NULL AND d.first_submission_at IS NOT NULL "
                "AND (d.provider_message_id IS NULL OR d.provider_message_id=?) "
                "AND d.payload_fingerprint IS NOT NULL AND length(d.payload_fingerprint)=64 "
                "AND d.attempt_count=1 AND d.submission_key IS NOT NULL",
                (delivery_id, provider_message_id),
            ).fetchone()
        if row is None:
            raise ValueError("ycloud_reconciliation_not_pending")
        return tuple(row)

    with journal.lock:
        original = current()
    request = OutboundMessage(original[2], original[3], original[4], submission_key=original[0])
    if hashlib.sha256(encode_message(request)).hexdigest() != original[1]:
        raise ValueError("ycloud_reconciliation_request_changed")
    # Both operations are authenticated read-only probes. Do not hold SQLite or
    # prevent a concurrent operator pause/emergency while the network answers.
    authority = store.witness.command("status")
    if authority.get("active") is not False:
        raise ValueError("ycloud_reconciliation_requires_external_pause")
    evidence = api.message(provider_message_id)
    if (
        evidence.get("id") != provider_message_id
        or evidence.get("externalId") != original[0]
        or evidence.get("from") != original[2]
        or evidence.get("to") != original[3]
        or evidence.get("wabaId") != store.settings.ycloud_waba_id
        or evidence.get("type") != "text"
        or not isinstance(evidence.get("text"), dict)
        or evidence["text"].get("body") != original[4]
        or evidence.get("status") not in {"accepted", "sent", "delivered", "read"}
    ):
        raise ValueError("ycloud_reconciliation_evidence_mismatch")
    digest = hashlib.sha256(json.dumps(evidence, sort_keys=True).encode()).hexdigest()
    stamp = datetime.now(UTC).isoformat()
    with journal.lock:
        if current() != original:
            raise ValueError("ycloud_reconciliation_changed")
        with store._connect() as c:
            c.execute("BEGIN IMMEDIATE")
            c.execute(
                "INSERT INTO ycloud_reconciliation_evidence VALUES(?,?,?,?,?,?,?)",
                (
                    delivery_id,
                    original[0],
                    provider_message_id,
                    original[1],
                    digest,
                    expected_revision,
                    stamp,
                ),
            )
            changed = c.execute(
                "UPDATE delivery_attempts SET outcome='accepted',provider_message_id=?,"
                "safe_error_code=NULL,completed_at=? WHERE outbound_delivery_id=? "
                "AND attempt_number=1 AND outcome='unknown'",
                (provider_message_id, stamp, delivery_id),
            ).rowcount
            if changed != 1:
                raise ValueError("ycloud_reconciliation_attempt_changed")
            c.execute(
                "UPDATE outbound_deliveries SET state='accepted',provider_message_id=?,"
                "safe_error_code=NULL,accepted_at=?,updated_at=? WHERE id=? AND state='unknown'",
                (provider_message_id, stamp, stamp, delivery_id),
            )
            pending = c.execute(
                "SELECT status,safe_error_code FROM pending_delivery_statuses "
                "WHERE provider='ycloud' AND provider_message_id=?",
                (provider_message_id,),
            ).fetchone()
            states = [evidence["status"]]
            if pending:
                states.append(pending[0])
            status = next((s for s in ("failed", "read", "delivered", "sent") if s in states), None)
            if status:
                store._apply_delivery_status(
                    c,
                    delivery_id=delivery_id,
                    status=DeliveryStatus(status),
                    safe_error_code="ycloud_delivery_failed" if status == "failed" else None,
                    timestamp=stamp,
                )
            if getattr(store, "pg", None) and store.pg.desk:
                store.record_quote(c, delivery_id)
            if pending:
                c.execute(
                    "DELETE FROM pending_delivery_statuses "
                    "WHERE provider='ycloud' AND provider_message_id=?",
                    (provider_message_id,),
                )
    return {"reconciled": True, "state": status or "accepted", "paused": True, "resubmitted": False}
