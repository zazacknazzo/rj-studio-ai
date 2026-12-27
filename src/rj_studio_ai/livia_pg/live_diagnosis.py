"""Operator-only views scoped to one continuous channel and its sole participant."""

import hmac
import json
from base64 import b64decode, b64encode

from fastapi import HTTPException
from nacl.secret import SecretBox

from . import pilot


def enabled(store):
    s = store.settings
    return (
        not pilot.supervised(s)
        and len(s.ycloud_participants) == 1
        and s.ycloud_operation_mode == "continuous"
        and s.installation_id
    )


def box(store, inbound):
    key = hmac.digest(
        store.settings.waha_journal_key.encode(),
        f"livia/diagnosis/v1/{store.settings.installation_id}/{inbound}".encode(),
        "sha256",
    )
    return SecretBox(key)


def protect(store, inbound, result):
    from . import owner_session

    if owner_session.configured(store.settings):
        # Private test only. Keep the decision, never the raw proposal or conversation.
        plan = (result.get("reading") or {}).get("agenda") or {}
        proof = (result.get("evidence") or {}).get("agenda_proof") or {}
        detail = {
            "op": plan.get("op"),
            "effects_denied": bool(result.get("effects_denied")),
            "proof": proof.get("kind"),
            "completed": proof.get("completed"),
            "reported": result.get("receipt_reported"),
            "transport": result.get("transport"),
            "failure": result.get("failure"),
            "validation": result.get("validation"),
            "identity": {
                "on_file": result.get("identity_on_file"),
                "source": result.get("identity_source"),
                "bound_to_action": bool(plan.get("name")),
                "reconciled": result.get("identity_reconciled"),
                "refused": result.get("failure") in {"name_origin", "identity_conflict"}
                or result.get("validation") in {"identity_unverified", "identity_review"},
            },
        }
        for stage in ("audit", "reaudit"):
            vote = result.get(stage) or {}
            detail[stage] = {
                key: vote.get(key)
                for key in (
                    "approved",
                    "authorized",
                    "coherent",
                    "contact",
                    "suspend",
                    "issue",
                    "booking_claim",
                )
            }
        return b64encode(box(store, inbound).encrypt(json.dumps(detail).encode())).decode()
    if not enabled(store):
        return None
    # The public delivery proof stays separate. No history, evidence dump or raw requests.
    detail = {
        k: result.get(k)
        for k in (
            "original",
            "audit",
            "correction",
            "reaudit",
            "audit_error",
            "final",
            "cost_microbrl",
            "latency_ms",
        )
    }
    return b64encode(box(store, inbound).encrypt(json.dumps(detail).encode())).decode()


def recent(company):
    channel = getattr(company, "external_channel", None)
    if not channel or not enabled(channel.state.store):
        raise HTTPException(403)
    store = channel.state.store
    s = store.settings
    if not store.journal.lock.acquire(blocking=False):
        raise HTTPException(409)
    try:
        with store._connect() as db:
            rows = db.execute(
                """
                SELECT t.inbound_id,t.payload,m.created_at,m.body,d.state,d.status_conflict
                FROM livia_channel_traces t JOIN messages m ON m.id=t.inbound_id
                JOIN conversations c ON c.id=m.conversation_id
                LEFT JOIN messages o ON o.in_reply_to_message_id=m.id AND o.direction='outbound'
                LEFT JOIN outbound_deliveries d ON d.outbound_message_id=o.id
                    AND d.provider='ycloud' AND d.provider_channel_id=? AND d.recipient_address=?
                WHERE m.direction='inbound' AND m.provider='ycloud' AND c.provider='ycloud'
                    AND c.customer_address=? AND m.recipient_address=?
                    AND t.payload::jsonb->>'private_c' IS NOT NULL
                ORDER BY m.id DESC LIMIT 50""",
                (
                    s.ycloud_phone,
                    s.ycloud_participants[0],
                    s.ycloud_participants[0],
                    s.ycloud_phone,
                ),
            ).fetchall()
        result = []
        for inbound, payload, at, body, state, conflict in rows:
            trace = json.loads(payload)
            detail = json.loads(box(store, inbound).decrypt(b64decode(trace["private_c"])))
            result.append(
                dict(
                    detail,
                    at=at,
                    message=body,
                    status=trace["status"],
                    version=trace["knowledge_version"],
                    stages=trace["stages"],
                    delivery="conflict" if conflict else state,
                )
            )
        return result
    finally:
        store.journal.lock.release()
