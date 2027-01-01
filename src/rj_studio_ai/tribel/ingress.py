"""Dedicated webhook listener. No account cookies or user-supplied company identifiers."""

import logging
import re
from datetime import UTC, datetime
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool

from rj_studio_ai.domain import DeliveryStatusReceived, InboundMessageReceived
from rj_studio_ai.providers.base import (
    InvalidWebhookPayload,
    InvalidWebhookSignature,
    ProviderWebhookRequest,
)
from rj_studio_ai.providers.ycloud import YCloudAdapter

from . import business, channels, heritage, inbox
from .directory import membership


def context(db, key):
    row = db.execute(
        """SELECT p.email,p.id AS principal, t.state FROM tenants t
                    JOIN principals p ON p.id=t.creator WHERE t.id=%s AND p.enabled
                    AND p.verified_at IS NOT NULL FOR SHARE OF t,p""",
        (key,),
    ).fetchone()
    if not row or row["state"] not in ("active", "trial"):
        return None
    try:
        m, _ = membership(db, dict(row, scope="service"), key)
    except HTTPException as error:
        if error.status_code == 403:
            return None
        raise
    if m.role != "owner" or "inbox" not in m.modules:
        return None
    return m


def eligible(store, row, m, company, boot):
    now = datetime.now(UTC)
    if (
        m.state != "active"
        or store.draining()
        or not boot
        or row["state"] != "active"
        or not row["activated_at"]
        or row["worker"] != boot
        or row["tenant_revision"] != m.revision
        or not row["activated_at"] <= now < row["expires_at"]
    ):
        return False
    cfg = business.current(company)
    return bool(
        business.checked(cfg, m)
        and cfg["revision"] == row["config_revision"]
        and channels.policy(store, m, row, cfg, boot) == row["policy"]
    )


def active_boot(db):
    row = db.execute("""SELECT id FROM dispatch_boot WHERE seen_at>
             now()-interval '60 seconds' FOR KEY SHARE""").fetchone()
    return row["id"] if row else None


def process(store, route, body, signature):
    with store.control() as db:
        target = db.execute(
            """SELECT tenant FROM channels WHERE route=%s AND state<>'retired'""", (route,)
        ).fetchone()
        if not target:
            return 403
        m = context(db, target["tenant"])
        row = channels.current(db, target["tenant"], editing=True)
        if not row or row["route"] != route:
            return 403
        keys = channels.secret(store, row)
        adapter = YCloudAdapter(
            secret=keys.secret.get_secret_value(),
            sender=keys.number,
            waba_id=keys.waba,
            participants=[keys.verifier],
            customer_allowed=lambda _: True,
            direct_only=True,
            created_events=True,
            handoff_media=True,
            honor_late_stops=True,
        )
        batch = adapter.receive(
            ProviderWebhookRequest(
                "POST", "", {"ycloud-signature": signature}, b"", "application/json", body
            )
        )
        if not batch.events:
            return 204
        if row["state"] == "awaiting":
            if not m:
                return 403
            for msg in batch.events:
                if type(msg) is InboundMessageReceived:
                    channels.confirm(db, store, row, msg)
            return 204
        boot = active_boot(db)
        with store.company(target["tenant"], write=True) as company:
            heritage.remember(store, company, row, keys)
            live = m is not None and eligible(store, row, m, company, boot)
            wake = False
            for msg in batch.events:
                if msg.metadata.message_occurred_at < row["verified_at"]:
                    # A historical import must never trigger new traffic. An
                    # explicit stop still protects against re-enrolment.
                    if isinstance(msg, InboundMessageReceived):
                        wake = inbox.restricted(store, company, row, msg) or wake
                    elif isinstance(msg, DeliveryStatusReceived):
                        inbox.earlier_receipt(store, company, row, msg)
                    continue
                if m is not None:
                    wake = inbox.receive(store, company, row, msg, live=live) or wake
                else:
                    # Suspension takes precedence over intake, never over a stop or receipt.
                    wake = inbox.restricted(store, company, row, msg) or wake
            if wake:
                # Stops take priority. For an ordinary burst, waking before the
                # batch is eligible just consumes a slot to discover an empty queue.
                immediate = (
                    company.execute(
                        "SELECT 1 FROM whatsapp_stops WHERE NOT witnessed LIMIT 1"
                    ).fetchone()
                    is not None
                )
        if wake:
            db.execute(
                """UPDATE channels SET wake_at=least(wake_at,clock_timestamp()+
                    CASE WHEN %s THEN interval '0' ELSE interval '2 seconds' END)
                    WHERE id=%s""",
                (immediate, row["id"]),
            )
    return 204


def create_hooks(store, settings):
    if not settings.hook_origin:
        raise ValueError("Endereço de webhook ausente.")
    host = urlsplit(settings.hook_origin).netloc
    app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None, redirect_slashes=False)

    @app.post("/v7/whatsapp/{route}")
    async def handle(req: Request, route: str):
        signatures = req.headers.getlist("ycloud-signature")
        if (
            req.headers.getlist("host") != [host]
            or req.scope["query_string"]
            or req.headers.get("content-encoding")
            or len(signatures) != 1
            or len(signatures[0]) > 1024
            or not re.fullmatch("[a-f0-9]{64}", route)
            or req.headers.get("content-type", "").partition(";")[0] != "application/json"
        ):
            return Response(status_code=403)
        body = bytearray()
        async for chunk in req.stream():
            if len(body) + len(chunk) > 262144:
                return Response(status_code=413)
            body.extend(chunk)
        try:
            code = await run_in_threadpool(process, store, route, bytes(body), signatures[0])
        except InvalidWebhookSignature:
            code = 403
        except InvalidWebhookPayload:
            code = 400
        except Exception as e:
            logging.getLogger("tribel").error("hook.failure code=%s", type(e).__name__)
            code = 503
        return Response(status_code=code, headers={"Cache-Control": "no-store"})

    return app
