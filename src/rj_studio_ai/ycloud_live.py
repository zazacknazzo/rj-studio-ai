"""YCloud composition of the existing durable processing, outbox and operator controls."""

import fcntl
import hashlib
import hmac
import json
import os
import sqlite3
from contextlib import asynccontextmanager, contextmanager, nullcontext
from datetime import UTC, datetime, timedelta
from pathlib import Path
from time import time
from typing import Literal
from uuid import uuid4

import anyio
import httpx
from fastapi import FastAPI, HTTPException, Request, Response
from httpx import Limits
from pydantic import Field

from rj_studio_ai.application import MessageResponder
from rj_studio_ai.automation_operations import OperationConflict
from rj_studio_ai.conversation_context import ConversationContextLimits
from rj_studio_ai.delivery import OutboundDeliveryExecutor
from rj_studio_ai.domain import DeliveryStatusReceived, HumanMessageObserved, InboundMessageReceived
from rj_studio_ai.generation import GenerationFailure
from rj_studio_ai.inbound_events import validated_event_time
from rj_studio_ai.knowledge_versions import KnowledgeVersions, LiveKnowledge
from rj_studio_ai.livia_pg import owner_session, pilot
from rj_studio_ai.operational_intelligence import (
    MessageBatchingMixin,
    VersionedContext,
    trace_recorder,
)
from rj_studio_ai.operational_status import ObservedGenerator, ycloud_status
from rj_studio_ai.persistence import DeliveryState, PersistenceUnavailable
from rj_studio_ai.processing import ProcessingExecutor, ProcessingRunner
from rj_studio_ai.providers.base import (
    InvalidWebhookPayload,
    InvalidWebhookSignature,
    OutboundOutcomeUnknown,
    OutboundPermanentError,
    ProviderWebhookRequest,
)
from rj_studio_ai.providers.waha import is_waha_opt_out
from rj_studio_ai.providers.ycloud import (
    YCloudAdapter,
    YCloudAPI,
    YCloudSender,
    encode_message,
    timestamp,
)
from rj_studio_ai.waha_live import BudgetedOpenAI, WahaSettings
from rj_studio_ai.waha_monthly_budget import microbrl
from rj_studio_ai.waha_safety import WahaConversationStore, WahaSafetyError
from rj_studio_ai.whatsapp_policy import ConsentEvidence, InboundWindowEvidence, evaluate_free_form
from rj_studio_ai.ycloud_audio import (
    AudioPreparer,
    AudioStoreMixin,
    OpenAITranscriber,
    decode_audio,
    download_audio,
)
from rj_studio_ai.ycloud_audio_budget import MAX_AUDIO_SECONDS, validate_audio_authorization
from rj_studio_ai.ycloud_continuity import YCloudContinuity
from rj_studio_ai.ycloud_policy import (
    YCloudJournal,
    YCloudModelReservation,
    logical_identity,
    propose_policy,
    validate_audience_authorization,
    validate_policy,
)
from rj_studio_ai.ycloud_reconciliation import reconcile_ycloud


class YCloudSettings(WahaSettings):
    ycloud_operation_mode: Literal["private", "continuous"] = "private"
    ycloud_api_key: str = Field(default="", repr=False, exclude=True)
    ycloud_webhook_secret: str = Field(default="", repr=False, exclude=True)
    ycloud_phone: str = Field(default="", repr=False, exclude=True)
    ycloud_waba_id: str = Field(default="", repr=False, exclude=True)
    ycloud_participants: tuple[str, ...] = Field(default=(), repr=False, exclude=True)
    ycloud_state: Path = Path(".local/ycloud")
    ycloud_provider_root: Path = Path(".local")
    ycloud_authorized_at: datetime
    ycloud_authorized_until: datetime
    ycloud_witness_url: str = ""
    ycloud_witness_runtime_key: str = Field(default="", repr=False, exclude=True)
    ycloud_witness_operator_key: str = Field(default="", repr=False, exclude=True)


class YCloudWitness:
    """External monotonic, single-consumption gate. Never retries a mutation."""

    def __init__(self, settings, *, persistent=False):
        self.settings = settings
        self.policy_id = None
        self.audience_authorization_id = None
        self.audio_authorization_id = None
        if not settings.ycloud_witness_url.startswith("https://"):
            raise ValueError("ycloud_external_witness_required")
        # Keep only a transport per running installation. Never cache a grant,
        # a status response or a signed request. Operator calls remain separate.
        self._runtime = (
            httpx.Client(
                trust_env=False,
                event_hooks={"request": [self._stateless]},
                limits=Limits(max_connections=8, max_keepalive_connections=2, keepalive_expiry=30),
            )
            if persistent
            else None
        )

    @staticmethod
    def _stateless(request):
        request.headers.pop("cookie", None)

    def close(self):
        if self._runtime is not None:
            self._runtime.close()

    def command(self, action, *, identity="", digest="", operator=False, **details):
        key = (
            self.settings.ycloud_witness_operator_key
            if operator
            else self.settings.ycloud_witness_runtime_key
        )
        wire = json.dumps(
            {
                **(
                    {"audience_authorization_id": self.audience_authorization_id}
                    if self.audience_authorization_id
                    else {}
                ),
                **details,
                **(
                    {"audio_authorization_id": self.audio_authorization_id}
                    if self.audio_authorization_id
                    else {}
                ),
                "action": action,
                "identity": identity,
                "digest": digest,
                "time": int(time()),
                "nonce": uuid4().hex,
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
        try:
            # No retries, even on stale keep-alive connections. A lost response
            # can represent an authorization that has already been consumed.
            session = self._runtime if not operator else None
            with (
                nullcontext(session) if session is not None else httpx.Client(trust_env=False) as c
            ):
                r = c.post(
                    self.settings.ycloud_witness_url,
                    content=wire,
                    timeout=5,
                    headers={
                        "Content-Type": "application/json",
                        "X-Livia-Role": "operator" if operator else "runtime",
                        "X-Livia-Signature": hmac.new(
                            key.encode(), wire, hashlib.sha256
                        ).hexdigest(),
                    },
                    follow_redirects=False,
                )
            if r.status_code != 200:
                raise ValueError()
            return r.json()
        except (httpx.HTTPError, ValueError):
            raise OutboundOutcomeUnknown("ycloud_witness_unavailable_or_consumed") from None

    def consume(self, identity, digest):
        self.command(
            "consume",
            identity=identity,
            digest=digest,
            **({"policy_id": self.policy_id} if self.policy_id else {}),
        )


class YCloudStore(AudioStoreMixin, MessageBatchingMixin, WahaConversationStore):
    """The only store admitted at YCloud transport, with a sealed persistence backend."""

    batching_provider = "ycloud"
    inbound_event_clock_skew = timedelta(seconds=1)

    def __init__(self, path, *, journal, settings, witness, pg_dsn=None, profile=None, gate=None):
        self.pg = None
        if pg_dsn is None:
            super().__init__(path, journal=journal)
        else:
            from rj_studio_ai.livia_pg.ycloud import SealedChannel

            self._telnyx_egress_quarantined = True
            self._telnyx_request_signer = None
            self.journal = journal
            self.pg = SealedChannel(pg_dsn, journal, settings, profile, gate)
        self.settings, self.witness = settings, witness
        # Deliberately not persisted: restart never recreates permission to send.
        self._manual_permits = {}
        self._submission_permits = {}

    def initialize(self):
        self._submission_permits.clear()
        self._manual_permits.clear()
        result = super().initialize() if self.pg is None else self.pg.initialize()
        self.suppress_unstarted_generations()
        return result

    def load_recent_context_history(self, **kwargs):
        if self.pg is not None:
            from .livia_pg.history import visible_history

            return visible_history(self, **kwargs)
        return super().load_recent_context_history(**kwargs)

    def _connect(self, timeout_seconds=None):
        if self.pg is None:
            return super()._connect(timeout_seconds)
        return self.pg.connect(timeout_seconds)

    def close(self):
        with self.journal.lock:
            self._submission_permits.clear()
            self._manual_permits.clear()
            try:
                if self.pg is not None:
                    self.pg.close()
            finally:
                if getattr(self, "_owned_witness", False):
                    self.witness.close()

    def _get_or_create_inbound(self, connection, message, timestamp):
        inbound = super()._get_or_create_inbound(connection, message, timestamp)
        if self.pg and self.pg.desk:
            from .livia_pg import crm

            crm.observe(self.pg.desk, connection, inbound)
        return inbound

    def finalize_delivery(self, **kwargs):
        if not self.pg or not self.pg.desk:
            return super().finalize_delivery(**kwargs)
        with self._connect() as db:
            applied = super().finalize_delivery(**kwargs)
            if applied:
                self.record_quote(db, kwargs["delivery_id"])
            return applied

    def record_quote(self, db, delivery):
        if not self.pg or not self.pg.desk:
            return
        from .livia_pg import crm_leads
        from .livia_pg.agenda_catalog import offers

        profile = self.pg.profile
        crm_leads.accepted(db, delivery, offers(profile.edition), profile.version)

    def suppress_unstarted_generations(self):
        """Pause/boot never revives old, unstarted Customer work on activation."""
        with self.journal.lock, self._connect() as c:
            c.execute(
                "UPDATE message_processing SET state='suppressed',updated_at=? "
                "WHERE state='retryable' AND attempt_count=0 AND inbound_message_id IN "
                "(SELECT id FROM messages WHERE provider='ycloud' AND direction='inbound')",
                (datetime.now(UTC).isoformat(),),
            )
        self.suppress_unstarted_audio()

    def record_webhook_events(self, events, **kwargs):
        with self.journal.lock:
            if self.pg is not None:
                self.journal.refresh()
                receipts = self.journal.manual_accepted.values()
                # A signed echo of our own panel message is not a new takeover.
                events = tuple(
                    event
                    for event in events
                    if not (
                        isinstance(event, HumanMessageObserved)
                        and event.provider == "ycloud"
                        and event.channel_id == self.settings.ycloud_phone
                        and pilot.includes(self.settings, event.customer_address)
                        and hashlib.sha256(event.provider_message_id.encode()).hexdigest()
                        in receipts
                    )
                )
            kwargs["suppress_generation"] = (
                self.journal.paused
                or self.journal.manual_only
                or (self.pg is not None and not self.pg.permitted())
            )
            if pilot.supervised(self.settings):
                with self._connect() as db:
                    kwargs["suppress_generation"] |= pilot.blocked(db, self.journal)
            kwargs["generation_admission_after"] = self.journal.admission_after
            return super().record_webhook_events(events, **kwargs)

    def audio_may_run(self, inbound_id):
        return (self.pg is None or self.pg.permitted(audio=True)) and super().audio_may_run(
            inbound_id
        )

    def active(self, *, manual=False):
        lock = self.journal.lock if owner_session.personal(self.settings) else nullcontext()
        with lock:
            return self._active_snapshot(manual)

    def _active_snapshot(self, manual):
        if owner_session.personal(self.settings) and not (
            owner_session.operator_replies(self) if manual else owner_session.current(self)
        ):
            return False
        if not manual and getattr(self.journal, "manual_only", False):
            return False
        if getattr(self.settings, "installation_id", None):
            from rj_studio_ai.livia_pg.recovery import installation_matches

            if not self.settings.free_service_verified or not installation_matches(self):
                return False
        if self.pg is not None and not self.pg.permitted():
            return False
        if not getattr(self, "runtime_available", lambda: True)():
            return False
        if self.settings.ycloud_operation_mode == "continuous":
            return self.journal.permits_generation("global") and self.journal.policy_current()
        return self.settings.ycloud_authorized_at <= datetime.now(
            UTC
        ) < self.settings.ycloud_authorized_until and self.journal.permits_generation("global")

    def recover_finished_unknown_model(self):
        """Startup only: durable terminal processing proves the old request exited.

        An unclosed reserve, active claim, unrelated error or possible outbound
        remains blocked. This never authorizes attendance or revives old work.
        """
        journal = self.journal
        with journal.lock:
            if not journal.unresolved or not journal.continuous_required:
                return
            with self._connect() as c:
                rows = c.execute(
                    "SELECT m.provider_message_id,p.state,g.error_code "
                    "FROM generation_metrics g JOIN messages m ON m.id=g.inbound_message_id "
                    "JOIN message_processing p ON p.inbound_message_id=m.id "
                    "WHERE m.provider='ycloud' ORDER BY g.id DESC LIMIT 1"
                ).fetchall()
                if not rows:
                    return
                identity, state, error = rows[0]
                identity = logical_identity(identity)
                last = journal.model_reservations.get(journal._last_model_identity)
                if last and last["identity"] == identity:
                    identity = journal._last_model_identity
                if (
                    state not in {"completed", "suppressed"}
                    or error
                    not in {
                        "provider_authentication",
                        "provider_timeout",
                        "provider_connection",
                        "provider_rate_limit",
                        "provider_unavailable",
                    }
                    or identity != journal._last_model_identity
                    or identity not in journal.finished_unknown_models
                ):
                    return
                possible = c.execute(
                    "SELECT COUNT(*) FROM outbound_deliveries d WHERE d.provider='ycloud' "
                    "AND (d.state IN ('sending','unknown','failed') OR "
                    "(?='provider_authentication' AND d.state IN ('pending','retryable')))",
                    (error,),
                ).fetchone()[0]
            if not possible:
                journal.retire_finished_unknown_model(identity)

    def list_pending_generations(self, **kwargs):
        if not self.active():
            return []
        if self.settings.ycloud_operation_mode == "continuous" and not (
            self.journal.monthly_budget_status() or {}
        ).get("available"):
            return []
        if pilot.supervised(self.settings):
            with self._connect() as db:
                if pilot.blocked(db, self.journal):
                    return []
        pending = super().list_pending_generations(**kwargs)
        if not pending:
            return []
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT m.id,v.customer_address FROM messages m "
                "JOIN conversations v ON v.id=m.conversation_id "
                "JOIN message_processing p ON p.inbound_message_id=m.id "
                "WHERE m.provider='ycloud' AND p.state IN ('retryable','processing')"
            ).fetchall()
        # Each check replays the authenticated journal. Terminal history and
        # multiple fragments of one Customer must not multiply that work on
        # every executor poll. Submission still revalidates all current gates.
        allowed = {
            customer: self.journal.permits_generation(customer) for customer in {r[1] for r in rows}
        }
        eligible = {identity for identity, customer in rows if allowed[customer]}
        return [c for c in pending if c.inbound_message_id in eligible]

    def generation_channel_is_available(self, **kwargs):
        return self.active() and super().generation_channel_is_available(**kwargs)

    def claim_next_delivery(self, **kwargs):
        if kwargs.get("provider") != "ycloud" or not self.active():
            return None
        if pilot.supervised(self.settings):
            with self._connect() as db:
                if pilot.blocked(db, self.journal):
                    return None
        return super().claim_next_delivery(**kwargs)

    def eligible(self, message, *, manual=False):
        now = datetime.now(UTC)
        s = self.settings
        if (
            not self.active(manual=manual)
            or message.sender_address != s.ycloud_phone
            or not self.allows_customer(message.recipient_address)
            or not self.journal.permits_generation(message.recipient_address)
        ):
            return False
        # Reuse Ticket 10's provider-neutral WhatsApp policy. Event/source times
        # come from the authenticated canonical journal, never webhook arrival alone.
        with self._connect() as c:
            rows = c.execute(
                "SELECT message_occurred_at,occurred_at,received_at FROM inbound_event_receipts "
                "WHERE provider='ycloud' "
                "AND channel_id=? AND customer_address=? ORDER BY received_at DESC LIMIT 50",
                (s.ycloud_phone, message.recipient_address),
            ).fetchall()
        raw_evidence = tuple(
            InboundWindowEvidence(*(timestamp(v) if v else None for v in r)) for r in rows
        )
        evidence = tuple(
            InboundWindowEvidence(item.source_at, effective, item.received_at)
            for item in raw_evidence
            if (
                effective := validated_event_time(
                    item.source_at,
                    item.event_at,
                    item.received_at,
                    envelope_clock_skew=self.inbound_event_clock_skew,
                )
            )
            is not None
        )
        # A previous personal test can leave a valid 24-hour service window.
        # Only an authenticated inbound admitted in *this* test authorizes typing.
        if (
            manual
            and owner_session.personal(s)
            and (not evidence or evidence[0].source_at <= self.journal.admission_after)
        ):
            return False
        consent = ConsentEvidence(
            s.ycloud_phone,
            message.recipient_address,
            (self.journal.persistent_policy or {}).get(
                "id", "owner-authorized-private-test-20261205"
            ),
            datetime.fromtimestamp(self.journal.persistent_policy["approved_at"] / 1000, UTC)
            if s.ycloud_operation_mode == "continuous"
            else s.ycloud_authorized_at,
            datetime.fromtimestamp(self.journal.monthly_budget["valid_until"] / 1000, UTC)
            if s.ycloud_operation_mode == "continuous"
            else s.ycloud_authorized_until,
        )
        if self.journal.audience_authorization or pilot.general(s):
            # A customer's authenticated request permits this service reply, never
            # a marketing opt-in inferred from the owner's commercial approval.
            source = max(
                (
                    e.source_at
                    for e in evidence
                    if e.source_at is not None and e.source_at <= e.event_at <= e.received_at <= now
                ),
                default=None,
            )
            if source is None:
                return False
            consent = ConsentEvidence(
                s.ycloud_phone,
                message.recipient_address,
                "customer-inbound:"
                + (self.journal.audience_authorization or self.journal.persistent_policy)["id"],
                source,
                source + timedelta(hours=24),
            )
        return evaluate_free_form(
            channel_id=s.ycloud_phone,
            customer_address=message.recipient_address,
            evidence=evidence,
            consent=consent,
            now=now,
        ).eligible

    def allows_customer(self, customer):
        with self.journal.lock:
            self.journal.refresh()
            if self.pg is not None:
                return owner_session.includes(self, customer)
            return customer in self.settings.ycloud_participants or bool(
                self.settings.ycloud_operation_mode == "continuous"
                and self.journal.audience_authorization
                and not self.journal.policy_revoked
            )

    def _current_submission(self, c, delivery_id, owner_token, message, *, started):
        if pilot.supervised(self.settings) and pilot.blocked(c, self.journal):
            return None
        if not isinstance(message.submission_key, str) or not message.submission_key:
            return None
        current = c.execute(
            """
            SELECT inbound.provider_message_id FROM outbound_deliveries d
            JOIN messages outbound ON outbound.id=d.outbound_message_id
            JOIN messages inbound ON inbound.id=outbound.in_reply_to_message_id
            JOIN conversations v ON v.id=outbound.conversation_id
            JOIN message_processing p ON p.inbound_message_id=inbound.id
            WHERE d.id=? AND d.owner_token=? AND d.state='sending'
              AND d.provider='ycloud' AND d.provider_channel_id=?
              AND v.provider='ycloud' AND d.recipient_address=v.customer_address
              AND inbound.recipient_address=d.provider_channel_id
              AND v.customer_address=? AND outbound.body=? AND d.submission_key=?
              AND d.submission_key IS NOT NULL AND d.attempt_count=1
              AND d.lease_expires_at>? AND (d.submission_started_at IS NOT NULL)=?
              AND (?=0 OR d.payload_fingerprint=?)
              AND outbound.direction='outbound' AND outbound.provider='ycloud'
              AND inbound.direction='inbound' AND inbound.provider='ycloud'
              AND inbound.conversation_id=outbound.conversation_id AND p.state='completed'
              AND EXISTS (
                SELECT 1 FROM inbound_event_receipts r WHERE r.provider='ycloud'
                AND r.provider_message_id=inbound.provider_message_id
                AND r.channel_id=d.provider_channel_id AND r.customer_address=v.customer_address
                AND r.message_occurred_at IS NOT NULL
              )
              AND EXISTS (
                SELECT 1 FROM delivery_attempts a WHERE a.outbound_delivery_id=d.id
                AND a.owner_token=d.owner_token AND a.outcome='started'
                AND (a.submission_started_at IS NOT NULL)=?
              )
              AND NOT EXISTS (
                SELECT 1 FROM conversation_automation_controls ctl
                WHERE ctl.conversation_id=v.id
                  AND (ctl.paused=1 OR ctl.revision!=p.automation_revision)
              )
              AND p.automation_revision=COALESCE((
                SELECT revision FROM conversation_automation_controls WHERE conversation_id=v.id
              ),0)
              AND (
                (d.handoff_token IS NULL AND NOT EXISTS (
                    SELECT 1 FROM conversation_handoffs h WHERE h.conversation_id=v.id
                    AND h.active=1
                )) OR EXISTS (
                    SELECT 1 FROM conversation_handoffs h WHERE h.conversation_id=v.id
                    AND h.active=1 AND h.owner_token=d.handoff_token
                )
              )
              AND NOT EXISTS (
                SELECT 1 FROM outbound_deliveries conflict JOIN messages m
                ON m.id=conflict.outbound_message_id
                WHERE m.conversation_id=v.id AND conflict.status_conflict=1
              )
              AND NOT EXISTS (
                SELECT 1 FROM messages prior
                JOIN message_processing pp ON pp.inbound_message_id=prior.id
                LEFT JOIN messages reply ON reply.in_reply_to_message_id=prior.id
                  AND reply.direction='outbound'
                LEFT JOIN outbound_deliveries pd ON pd.outbound_message_id=reply.id
                WHERE prior.conversation_id=v.id AND prior.direction='inbound'
                  AND prior.id<inbound.id AND (
                    pp.state NOT IN ('completed','suppressed') OR
                    (pp.state='completed' AND (pd.id IS NULL OR pd.status_conflict=1
                      OR pd.state NOT IN ('accepted','sent','delivered','read',
                                          'accepted_legacy','cancelled')))
                  )
              )
            """,
            (
                delivery_id,
                owner_token,
                message.sender_address,
                message.recipient_address,
                message.body,
                message.submission_key,
                datetime.now(UTC).isoformat(),
                started,
                started,
                hashlib.sha256(encode_message(message)).hexdigest(),
                started,
            ),
        ).fetchone()
        if current and self.pg is not None:
            from .livia_pg.ycloud import audited_submission

            unsent = None if started else (delivery_id, owner_token)
            if not audited_submission(self, c, current[0], message.body, unsent=unsent):
                return None
        return current

    def authorize_delivery_submission(
        self, *, delivery_id, owner_token, message=None, now=None, http_request=None
    ):
        del now  # Strict live authorization always uses the current clock.
        with self.journal.lock:
            self._cancel_stale_unsent()
            if message is None or http_request is not None or not self.eligible(message):
                return False
            with self._connect() as c:
                c.execute("BEGIN IMMEDIATE")
                if self.pg is not None and self.pg.gate.private_test:
                    # Count durable starts, including ambiguous attempts and earlier boots.
                    attempts, failures = c.execute(
                        "SELECT count(first_submission_at), count(*) FILTER "
                        "(WHERE state IN ('failed','unknown')) FROM outbound_deliveries"
                    ).fetchone()
                    if attempts >= 2 or failures:
                        return False
                if not self._current_submission(
                    c, delivery_id, owner_token, message, started=False
                ):
                    return False
                stamp = datetime.now(UTC).isoformat()
                c.execute(
                    "UPDATE outbound_deliveries SET submission_started_at=?,first_submission_at=?,"
                    "payload_fingerprint=? "
                    "WHERE id=? AND owner_token=?",
                    (
                        stamp,
                        stamp,
                        hashlib.sha256(encode_message(message)).hexdigest(),
                        delivery_id,
                        owner_token,
                    ),
                )
                c.execute(
                    "UPDATE delivery_attempts SET submission_started_at=? "
                    "WHERE outbound_delivery_id=? AND owner_token=? AND outcome='started'",
                    (stamp, delivery_id, owner_token),
                )
            self._submission_permits[message.submission_key] = (delivery_id, owner_token, message)
            return True

    @contextmanager
    def submission(self, message, wire):
        # Serializes policy changes with the final checks and the HTTP boundary.
        # No database transaction remains open during witness/provider I/O.
        with self.journal.lock:
            manual = self._manual_permits.pop(message.submission_key, None)
            if manual is not None:
                from .livia_pg.manual import authorize_wire

                with self.pg.fence():
                    authorize_wire(self, manual, message, wire)
                    yield
                return
            permit = self._submission_permits.pop(message.submission_key, None)
            if permit is None or permit[2] != message or wire != encode_message(message):
                raise OutboundPermanentError("ycloud_submission_permit_required")
            delivery_id, owner_token, _ = permit

            def check():
                if not self.eligible(message):
                    raise OutboundPermanentError("ycloud_window_or_scope_closed")
                with self._connect() as c:
                    current = self._current_submission(
                        c, delivery_id, owner_token, message, started=True
                    )
                    if not current:
                        raise OutboundPermanentError(
                            "ycloud_submission_ownership_or_policy_changed"
                        )
                    return current[0]

            inbound_identity = check()
        # Allow local pause/opt-out while the external authority is answering.
        # externalId is correlation only; failure discards this permit forever.
        identity = (
            logical_identity(inbound_identity)
            if (self.settings.ycloud_operation_mode == "continuous")
            else message.submission_key
        )
        if pilot.supervised(self.settings):
            pilot.grant(
                self.witness,
                "consume",
                message.recipient_address,
                identity=identity,
                digest=hashlib.sha256(wire).hexdigest(),
                policy_id=self.witness.policy_id,
            )
        else:
            self.witness.consume(identity, hashlib.sha256(wire).hexdigest())
        with self.journal.lock, self.pg.fence() if self.pg is not None else nullcontext():
            check()
            yield


class WitnessedGenerator:
    def __init__(self, generator, witness):
        self.generator, self.witness = generator, witness

    def is_configured(self):
        return self.generator.is_configured()

    def generate(self, message, **kwargs):
        try:
            # Reserve externally before model I/O; a consumed key never refreshes.
            identity = logical_identity(message.provider_message_id)
            self.witness.command("model", identity=identity, digest=identity)
        except OutboundOutcomeUnknown:
            raise GenerationFailure("ycloud_external_model_reservation_denied") from None
        return self.generator.generate(message, **kwargs)


def channel_scope(s, company):
    scope = {
        "provider": "ycloud",
        "sender": s.ycloud_phone,
        "participants": sorted(s.ycloud_participants),
        "authorized_at": s.ycloud_authorized_at.isoformat(),
        "authorized_until": s.ycloud_authorized_until.isoformat(),
    }
    if getattr(s, "audience_epoch", 0):
        scope["participants"] = [s.ledger_owner]
    elif pilot.supervised(s):
        scope.update(supervised="v1", waba=s.ycloud_waba_id)
    installation = getattr(s, "installation_id", None)
    if installation:
        scope.update(installation=installation, company=company)
    return scope


def create_ycloud_app(
    settings=None,
    *,
    witness=None,
    generator=None,
    api=None,
    budget_clock=None,
    pg_dsn=None,
    profile=None,
    gate=None,
):
    if pg_dsn is not None:
        from rj_studio_ai.livia_pg.gateway import require_gate

        require_gate(profile, gate)
    elif gate is not None:
        raise ValueError("pilot_pg_channel_required")
    if (pg_dsn is None) != (profile is None):
        raise ValueError("pg_channel_profile_required")
    if settings is None:
        path = Path(os.environ["YCLOUD_RUNTIME_CONFIG"])
        if path.stat().st_mode & 0o077:
            raise ValueError("private_ycloud_configuration_required")
        settings = YCloudSettings(_env_file=None, **json.loads(path.read_text()))
    s = settings
    if pilot.supervised(s) and (not pilot.valid(s) or pg_dsn is None or not gate.restricted):
        raise ValueError("supervised_installation_required")
    continuous = s.ycloud_operation_mode == "continuous"
    if continuous:
        s.waha_monthly_budget_required = True
    if len(s.waha_operator_token) < 32 or (api is None and not s.ycloud_api_key):
        raise ValueError("ycloud_private_credentials_required")
    if not (s.ycloud_provider_root / "b1/control/provider-retired").exists():
        raise ValueError("pause_and_retire_waha_before_ycloud")
    if (
        s.ycloud_authorized_at.utcoffset() is None
        or s.ycloud_authorized_until - s.ycloud_authorized_at > timedelta(hours=1)
        or s.ycloud_authorized_until <= s.ycloud_authorized_at
    ):
        raise ValueError("bounded_ycloud_authorization_required")
    s.ycloud_provider_root.mkdir(parents=True, exist_ok=True, mode=0o700)
    lease = (s.ycloud_provider_root / "provider-egress.lock").open("a+")
    try:
        fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        lease.close()
        raise ValueError("another_provider_owns_egress") from None
    adapter = YCloudAdapter(
        secret=s.ycloud_webhook_secret,
        sender=s.ycloud_phone,
        waba_id=s.ycloud_waba_id,
        participants=s.ycloud_participants,
        customer_allowed=lambda customer: store.allows_customer(customer),
        direct_only=owner_session.personal(s),
        audio_enabled=lambda: (
            bool(journal.audio_authorization)
            and (store.pg is None or store.pg.permitted(audio=True))
        ),
    )
    installation = getattr(s, "installation_id", None)
    if installation and (not continuous or pg_dsn is None or not gate.restricted):
        lease.close()
        raise ValueError("isolated_gateway_required")
    scope = channel_scope(s, gate.binding[0] if installation else None)
    journal = YCloudJournal(
        s.ycloud_state / "control",
        s.ycloud_state / "witness/head.json",
        key=s.waha_journal_key,
        scope=scope,
        continuous_required=continuous,
        budget_clock=budget_clock,
    )
    if continuous and pg_dsn is not None and gate.restricted:
        limit = getattr(s, "monthly_brl", None)
        if (
            type(limit) is not int
            or not 1 <= limit <= 50
            or (not s.free_service_verified and not installation)
            or journal.audience_authorization
            or journal.audio_authorization
            or not pilot.valid(s)
        ):
            journal.close()
            lease.close()
            raise ValueError("restricted_policy_required")
        journal.company_limit = limit * 1_000_000
    if journal.persistent_policy is not None and not continuous:
        journal.close()
        lease.close()
        raise ValueError("ycloud_continuous_policy_cannot_downgrade")
    own_witness = witness is None
    store = None
    try:
        if own_witness:
            witness = YCloudWitness(s, persistent=pg_dsn is not None)
        if pilot.supervised(s):
            witness.pilot_binding = (s, journal.scope)
        witness.policy_id = (journal.persistent_policy or {}).get("id")
        witness.audience_authorization_id = (journal.audience_authorization or {}).get("id")
        witness.audio_authorization_id = (journal.audio_authorization or {}).get("id")
        if continuous:
            # Reconcile while still paused, even if the net budget is full.
            YCloudModelReservation(witness).reconcile(journal)
        store = YCloudStore(
            s.ycloud_state / "conversations.db",
            journal=journal,
            settings=s,
            witness=witness,
            pg_dsn=pg_dsn,
            profile=profile,
            gate=gate,
        )
        store._owned_witness = own_witness
        if pilot.supervised(s):
            witness.pilot_store = store
        store.initialize()  # Sealed store always boots paused.
        if pg_dsn and getattr(s, "v2_manager", None):
            from .livia_pg.desk import ChannelDesk

            store.pg.desk = ChannelDesk(store)
            store.pg.desk.initialize()
            if getattr(s, "owner_persona", None):
                from .livia_pg.owner_workspace import staff

                staff(store)
        if continuous:
            store.recover_finished_unknown_model()
    except BaseException:
        if store is not None:
            store.close()
        elif own_witness and witness is not None:
            witness.close()
        journal.close()
        lease.close()
        raise
    api = api or YCloudAPI(s.ycloud_api_key)
    if store.pg is not None:
        from rj_studio_ai.livia_pg.ycloud import ChannelResponder

        if continuous:
            # Allow the full audited turn, with five seconds left before ownership expires.
            store._generation_lease = timedelta(seconds=60)
        responder_type = ChannelResponder
        versions = store.pg
    else:
        responder_type = MessageResponder
        versions = KnowledgeVersions(s.salon_knowledge_versions_path, s.salon_knowledge_path)
    knowledge = LiveKnowledge(versions)
    context = VersionedContext(
        store=store,
        salon_knowledge=knowledge,
        limits=ConversationContextLimits(
            maximum_prior_messages=s.conversation_context_maximum_messages,
            history_token_budget=s.conversation_context_history_token_budget,
            total_input_token_budget=s.llm_input_token_budget,
            use_history_for_knowledge=True,
        ),
    )
    accounting = YCloudModelReservation(witness, defer_reconciliation=True) if continuous else None
    if generator is None:
        budgeted = BudgetedOpenAI(s, journal, reserve_external=accounting)
        if gate is not None:
            budgeted.generator = gate.guard_model(budgeted.generator, journal, s, channel=store)
        generator = budgeted if continuous else WitnessedGenerator(budgeted, witness)
    generator = ObservedGenerator(generator)
    diagnostics = {"account": None, "checked_at": None, "error": None}

    def probe_account():
        diagnostics["checked_at"] = datetime.now(UTC).isoformat()
        try:
            result = api.account(s.ycloud_phone, s.ycloud_waba_id)
        except (ValueError, httpx.HTTPError):
            diagnostics.update(account=None, error="ycloud_connection_unverified")
            raise HTTPException(503, "ycloud_connection_unverified") from None
        diagnostics.update(account=result, error=None)
        return result

    responder = responder_type(
        store=store,
        generator=generator,
        safe_failure_reply="Vou chamar a equipe para te ajudar.",
        context_builder=context,
        completion_delivery_state=DeliveryState.PENDING,
        on_finalized=trace_recorder(versions, journal.scope),
        transient_failure_reply=(
            "Tive uma instabilidade para responder. "
            "Pode me mandar sua mensagem de novo em instantes?"
            if continuous
            else None
        ),
        processing_total_seconds=55.0
        if continuous and store.pg is not None
        else (25.0 if continuous else 10.0),
    )
    sender = YCloudSender(api, store=store)
    outbound = OutboundDeliveryExecutor(
        store=store,
        sender=sender,
        provider="ycloud",
        request_timeout_seconds=5,
        poll_interval_seconds=1.0,
        concurrency=1,
        maximum_attempts=1,
    )
    audio_temp = s.ycloud_state / "voice-temp"
    audio_temp.mkdir(mode=0o700, exist_ok=True)
    audio_temp.chmod(0o700)

    def processing_completed():
        outbound.wake()
        if accounting is not None:
            # The reply and its lifecycle are durable before remote financial
            # I/O. A lost credit receipt retains funds and is retried separately.
            accounting.reconcile(journal)

    processing = ProcessingExecutor(
        runner=ProcessingRunner(
            store,
            responder,
            prepare=AudioPreparer(
                store,
                witness,
                download=lambda url, digest: download_audio(s.ycloud_api_key, url, digest),
                decode=lambda raw: decode_audio(raw, private_root=audio_temp),
                transcriber=OpenAITranscriber(s.openai_api_key),
                validate_context=context.build,
            ),
        ),
        poll_interval_seconds=1.0,
        concurrency=1,
        on_completion=processing_completed,
    )
    runtime = {"phase": "manual"}

    def executor_health():
        started = runtime["phase"] != "manual"
        return {
            "started": started,
            "processing": processing.is_alive() if started else None,
            "outbound": outbound.is_alive() if started else None,
        }

    def runtime_available():
        if getattr(gate, "maintenance", False):
            return False
        health = executor_health()
        return runtime["phase"] == "manual" or (
            runtime["phase"] == "running" and health["processing"] and health["outbound"]
        )

    store.runtime_available = runtime_available

    @asynccontextmanager
    async def lifespan(app):
        processing.start()
        outbound.start()
        runtime["phase"] = "running"
        if store.pg is None or (continuous and store.pg.gate.restricted):
            continuity.start()
        try:
            yield
        finally:
            runtime["phase"] = "stopping"
            continuity.stop()
            journal.change("pause")
            processing.drain()
            outbound.stop()
            store.close()
            journal.close()
            lease.close()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.store, app.state.journal = store, journal
    app.state.suggestion_generator = generator
    app.state.suggestion_context = context
    app.state.account_diagnostics = diagnostics
    if pilot.supervised(s):
        app.state.probe_account = probe_account
    app.state.processing, app.state.outbound = processing, outbound
    app.state.sender, app.state.lease = sender, lease

    @app.middleware("http")
    async def private_ops(request, call_next):
        request_headers = request.scope["headers"]
        for name in (b"ycloud-signature", b"authorization", b"content-type", b"content-length"):
            if sum(k == name for k, _ in request_headers) > 1:
                return Response(status_code=400)
        if request.url.path != "/webhooks/ycloud" and not hmac.compare_digest(
            request.headers.get("authorization", ""), "Bearer " + s.waha_operator_token
        ):
            return Response(status_code=401)
        return await call_next(request)

    @app.exception_handler(WahaSafetyError)
    @app.exception_handler(PersistenceUnavailable)
    @app.exception_handler(OutboundOutcomeUnknown)
    async def unavailable(request, error):
        return Response(status_code=503)

    @app.get("/ready")
    def ready():
        # Replay temporarily reconstructs the base state before adding YCloud's
        # policy/carry. Never expose that intermediate state to the operator.
        with journal.lock:
            return readiness_snapshot()

    def readiness_snapshot():
        journal.refresh()
        policy = journal.persistent_policy
        monthly = journal.monthly_budget_status()
        account = diagnostics["account"]
        checked_at = diagnostics["checked_at"]
        fresh = (
            checked_at is not None
            and (datetime.now(UTC) - datetime.fromisoformat(checked_at)).total_seconds() < 60
        )
        account_current = account if fresh else None
        observed = ycloud_status(
            store,
            generator,
            monthly,
            connection_lost=fresh and bool(diagnostics["error"]),
            executors=executor_health(),
        )
        policy_ready = bool(
            continuous
            and policy is not None
            and not journal.policy_revoked
            and monthly is not None
            and monthly.get("block_reason")
            not in {
                "monthly_budget_clock_unverified",
                "monthly_budget_clock_rollback",
                "monthly_budget_prices_require_review",
                "monthly_budget_invalid_time",
            }
        )
        policy_blocker = (
            "continuous_operation_not_configured"
            if policy is None
            else "continuous_policy_revoked"
            if journal.policy_revoked
            else (monthly or {}).get("block_reason") or "continuous_policy_not_current"
        )
        customer_initiated = bool(journal.audience_authorization or pilot.general(s))
        return {
            "provider": "YCloud",
            "ingress": True,
            "paused": journal.paused,
            "egress": store.active(),
            **observed,
            "connection_diagnostics": {
                "backend_available": True,
                "ycloud_authenticated": True if account_current else None,
                "business_number_validated": True if account_current else None,
                "coexistence_verified": True if account_current else None,
                "account_checked_at": checked_at,
                "account_observation_current": fresh,
                "account_error": diagnostics["error"],
                "webhook_configured": True,
                "webhook_public_available": None,
                "cloudflare_available": None,
                "openai_configured": generator.is_configured(),
                "openai_available": None,
                "attendance_authorized": store.active(),
            },
            "calls_reserved": journal.calls,
            "token_reservation": journal.reserved_tokens,
            "cost_reservation_microusd": journal.reserved_microusd,
            "openai_configured": generator.is_configured(),
            "knowledge_version": versions.get()["id"],
            "scope": journal.scope,
            "operation_mode": s.ycloud_operation_mode,
            "test_expires_at": (
                datetime.fromtimestamp(store.owner_window.limits.until_ms / 1000, UTC).isoformat()
                if owner_session.personal(s) and owner_session.current(store)
                else None
                if continuous
                else s.ycloud_authorized_until.isoformat()
            ),
            "audience": "customer_initiated" if customer_initiated else "allowlist",
            "audience_authorization": journal.audience_authorization,
            "inbound_audio": {
                "enabled": bool(journal.audio_authorization),
                "maximum_seconds": MAX_AUDIO_SECONDS,
                "reply_type": "text",
                "authorization": journal.audio_authorization,
            },
            "commercial_ready": bool(
                customer_initiated
                and policy_ready
                and monthly.get("available")
                and not observed["generation_queue_blocked"]
                and not observed["operational_failure"]
                and not observed["uncertain_deliveries"]
            ),
            "commercial_blockers": (
                ([] if policy_ready else [policy_blocker])
                + ([] if customer_initiated else ["audience_limited_to_authorized_contacts"])
                + (["delivery_review"] if observed["generation_queue_blocked"] else [])
                + (
                    ["ai_budget_unavailable"]
                    if policy_ready and not monthly.get("available")
                    else []
                )
                + (["operational_failure"] if observed["operational_failure"] else [])
                + (
                    ["unknown_delivery_requires_reconciliation"]
                    if observed["uncertain_deliveries"]
                    else []
                )
            ),
            "persistent_policy": None
            if policy is None
            else {
                **policy,
                "revoked": journal.policy_revoked,
            },
            "monthly_ai_budget": monthly,
            "continuous_policy_ready": policy_ready,
            "ar_02": "closed_ycloud_strict_transport",
            "aud_01": "unresolved_owner_accepted_2026_12_05",
            "control_revision": journal.control_revision,
            "unresolved_model_call": journal.unresolved,
            "unconfirmed_model_usage": len(journal.retired_unknown_models),
            "continuity": {
                "enabled": journal.continuity_enabled,
                "attendance_requested": journal.continuity_desired,
                "last_error": continuity.last_error,
            },
        }

    def observe_continuity():
        with journal.lock:
            observed = readiness_snapshot()
            needs_external = journal.paused
            policy_id = (journal.persistent_policy or {}).get("id")
            audience_id = (journal.audience_authorization or {}).get("id")
        observed["external_authorization_current"] = False
        if needs_external:
            external = witness.command("status")
            observed["external_authorization_current"] = bool(
                external.get("active") is True
                and not external.get("revoked")
                and (external.get("policy") or {}).get("id") == policy_id
                and (external.get("audience_authorization") or {}).get("id") == audience_id
            )
        return observed

    def resume_local_continuity():
        if owner_session.personal(s):
            raise ValueError("owner_requires_explicit_activation")
        if store.pg is not None:
            from rj_studio_ai.livia_pg.recovery import reconciled

            if not reconciled(store, witness.command("status")):
                raise ValueError("reconciliation_required")
        store.suppress_unstarted_generations()
        journal.change("resume")
        processing.wake()

    def maintain():
        if owner_session.personal(s):
            with journal.lock:
                journal.refresh()
                if not journal.paused and not owner_session.current(store):
                    control("pause")
        if accounting is not None:
            accounting.reconcile(journal)

    continuity = YCloudContinuity(
        journal,
        observe=observe_continuity,
        probe_account=probe_account,
        resume_local=resume_local_continuity,
        terminate=lambda: os._exit(70),
        maintenance=maintain,
    )
    app.state.continuity = continuity

    @app.post("/ops/continuity")
    async def configure_continuity(request: Request):
        if store.pg is not None:
            from rj_studio_ai.livia_pg.recovery import installation_matches

            if pilot.supervised(s) or not continuous or not installation_matches(store):
                raise HTTPException(409, "automatic_recovery_unavailable_for_pilot")
        body = await request.json()
        with journal.lock:
            if (
                not continuous
                or body.get("confirmed_scope") != journal.scope
                or type(body.get("control_revision")) is not int
                or body["control_revision"] != journal.control_revision
                or type(body.get("enabled")) is not bool
                or body.get("automatic_recovery_authorized") is not True
                or (body["enabled"] and not store.active())
            ):
                raise HTTPException(409, "continuity_requires_current_active_authorization")
            if body["enabled"]:
                probe_account()
            journal.set_continuity(enabled=body["enabled"], desired=body["enabled"])
            return ready()

    @app.post("/webhooks/ycloud")
    async def webhook(request: Request):
        if request.headers.get("content-type", "").split(";")[0] != "application/json":
            return Response(status_code=415)
        body = bytearray()
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body) > 262144:
                return Response(status_code=413)
        try:
            batch = adapter.receive(
                ProviderWebhookRequest(
                    "POST",
                    str(request.url),
                    dict(request.headers),
                    b"",
                    "application/json",
                    bytes(body),
                )
            )

            def persist():
                with journal.lock:
                    if journal.owner_seen and any(
                        isinstance(event, InboundMessageReceived)
                        and logical_identity(event.provider_message_id) in journal.owner_seen
                        and not is_waha_opt_out(event.body)
                        for event in batch.events
                    ):
                        return
                    if owner_session.personal(s):
                        journal.refresh()
                        for event in batch.events:
                            if isinstance(event, InboundMessageReceived):
                                if is_waha_opt_out(event.body):
                                    journal.change("revoke", participant=event.customer_address)
                                    control("pause")
                                    return
                                if not owner_session.admit(
                                    store,
                                    event.metadata.message_occurred_at,
                                    event.customer_address,
                                ):
                                    return
                            if isinstance(event, HumanMessageObserved):
                                sent = event.metadata.message_occurred_at
                                if (
                                    not journal.admission_after
                                    or sent <= journal.admission_after
                                    or not owner_session.current(store)
                                ):
                                    return
                                from .livia_pg.manual import panel_echo

                                if not panel_echo(store, event):
                                    control("pause")
                    for event in batch.events:
                        if isinstance(event, InboundMessageReceived) and is_waha_opt_out(
                            event.body
                        ):
                            journal.change("revoke", participant=event.customer_address)
                    if pilot.supervised(s):
                        for event in batch.events:
                            if isinstance(event, DeliveryStatusReceived):
                                from .livia_pg.manual import recover_signed_update

                                recover_signed_update(
                                    store, event, json.loads(body)["whatsappMessage"]
                                )
                            try:
                                pilot.callback(
                                    store, event, json.loads(body).get("whatsappMessage", {})
                                )
                            except LookupError:
                                raise HTTPException(503, "status_retry") from None
                            except ValueError:
                                raise HTTPException(409, "callback_conflict") from None
                    store.record_webhook_events(batch.events, require_message_provenance=True)
                    for event in batch.events:
                        if (
                            installation
                            and not pilot.supervised(s)
                            and isinstance(event, DeliveryStatusReceived)
                            and len(journal.manual_attempts) != len(journal.manual_accepted)
                        ):
                            from .livia_pg.manual import recover_signed_update

                            recover_signed_update(store, event, json.loads(body)["whatsappMessage"])
                        if isinstance(event, InboundMessageReceived) and is_waha_opt_out(
                            event.body
                        ):
                            lifecycle = store.get_generation(
                                provider=event.provider,
                                provider_message_id=event.provider_message_id,
                            )
                            opaque = store.automation_identifier(lifecycle.inbound_message_id)
                            automation = store.get_automation_state(opaque)
                            if not automation["paused"]:
                                store.change_automation(
                                    opaque,
                                    "pause",
                                    uuid4().hex,
                                    automation["revision"],
                                    "customer-opt-out",
                                )

            await anyio.to_thread.run_sync(persist)
            processing.wake()
            return Response(status_code=204)
        except InvalidWebhookSignature:
            return Response(status_code=403)
        except InvalidWebhookPayload:
            return Response(status_code=422)

    @app.post("/ops/continuous-policy")
    async def continuous_policy(request: Request):
        data = await request.json()

        def configure():
            with journal.lock:
                journal.refresh()
                if (
                    not continuous
                    or not journal.paused
                    or journal.unresolved
                    or journal.policy_revoked
                    or data.get("confirmed_scope") != journal.scope
                    or type(data.get("control_revision")) is not int
                    or data["control_revision"] != journal.control_revision
                    or type(data.get("monthly_limit_brl")) is not int
                    or data.get("monthly_limit_brl") != (s.monthly_brl if installation else 50)
                    or data.get("persistent_operation_authorized") is not True
                    or data.get("acknowledge_joint_rollback") is not True
                ):
                    raise HTTPException(409, "ycloud_policy_requires_current_paused_state")
                with store._connect() as c:
                    if c.execute(
                        "SELECT COUNT(*) FROM outbound_deliveries WHERE provider='ycloud' "
                        "AND state IN ('sending','unknown','failed')"
                    ).fetchone()[0]:
                        raise HTTPException(409, "unknown_delivery_requires_reconciliation")
                    retired = c.execute(
                        "SELECT i.provider_message_id,d.submission_key FROM outbound_deliveries d "
                        "JOIN messages o ON o.id=d.outbound_message_id "
                        "JOIN messages i ON i.id=o.in_reply_to_message_id "
                        "WHERE d.provider='ycloud' AND d.submission_started_at IS NOT NULL"
                    ).fetchall()
                remote = witness.command("pause", operator=True)
                if remote.get("policy"):
                    policy = validate_policy(remote["policy"], journal.scope)
                else:
                    policy = propose_policy(
                        journal.scope, journal.budget_clock(), data.get("prior_reservations")
                    )
                    remote = witness.command(
                        "configure",
                        operator=True,
                        expected_revision=remote["revision"],
                        policy=policy,
                        carry={
                            "models": journal.calls,
                            "submissions": len(retired),
                            "microbrl": microbrl(
                                journal.reserved_microusd + policy["prior_reservations"]["microusd"]
                            ),
                        },
                        retired=[
                            {"identity": logical_identity(identity), "submission_key": key}
                            for identity, key in retired
                        ],
                    )
                    if remote.get("policy") != policy:
                        raise WahaSafetyError("ycloud_external_policy_unverified")
                journal.adopt_policy(
                    policy,
                    control_revision=data["control_revision"],
                    authority_revision=remote["revision"],
                )
                witness.policy_id = policy["id"]
                return ready()

        return await anyio.to_thread.run_sync(configure)

    @app.post("/ops/commercial-audience")
    async def commercial_audience(request: Request):
        data = await request.json()

        def configure():
            with journal.lock:
                journal.refresh()
                if (
                    not continuous
                    or not journal.paused
                    or not runtime_available()
                    or journal.unresolved
                    or not journal.policy_current()
                    or data.get("confirmed_scope") != journal.scope
                    or type(data.get("control_revision")) is not int
                    or data["control_revision"] != journal.control_revision
                    or data.get("customer_initiated_commercial_authorized") is not True
                ):
                    raise HTTPException(409, "ycloud_audience_requires_current_paused_state")
                try:
                    authorization = validate_audience_authorization(
                        data.get("authorization"), journal.persistent_policy
                    )
                except WahaSafetyError:
                    raise HTTPException(409, "ycloud_audience_authorization_invalid") from None
                with store._connect() as c:
                    if c.execute(
                        "SELECT COUNT(*) FROM outbound_deliveries WHERE provider='ycloud' "
                        "AND state IN ('pending','retryable','sending','unknown','failed')"
                    ).fetchone()[0]:
                        raise HTTPException(409, "pending_delivery_requires_review")
                probe_account()
                remote = witness.command("status", operator=True)
                if remote.get("active") or remote.get("policy") != journal.persistent_policy:
                    raise HTTPException(409, "ycloud_external_policy_unverified")
                if remote.get("audience_authorization") is None:
                    remote = witness.command(
                        "authorize_audience",
                        operator=True,
                        expected_revision=remote["revision"],
                        authorization=authorization,
                    )
                if remote.get("audience_authorization") != authorization:
                    raise HTTPException(409, "ycloud_external_audience_unverified")
                journal.adopt_audience(
                    authorization,
                    control_revision=data["control_revision"],
                    authority_revision=remote["revision"],
                )
                witness.audience_authorization_id = authorization["id"]
                return ready()

        try:
            return await anyio.to_thread.run_sync(configure)
        except OutboundOutcomeUnknown:
            raise HTTPException(503, "ycloud_audience_uncertain_check_status") from None

    @app.post("/ops/audio-authorization")
    async def audio_authorization(request: Request):
        data = await request.json()

        def configure():
            with journal.lock:
                journal.refresh()
                if (
                    not continuous
                    or not journal.paused
                    or not runtime_available()
                    or journal.unresolved
                    or not journal.policy_current()
                    or data.get("confirmed_scope") != journal.scope
                    or type(data.get("control_revision")) is not int
                    or data["control_revision"] != journal.control_revision
                    or data.get("inbound_audio_authorized") is not True
                ):
                    raise HTTPException(409, "ycloud_audio_requires_current_paused_state")
                try:
                    authorization = validate_audio_authorization(
                        data.get("authorization"),
                        journal.persistent_policy,
                        journal.audience_authorization,
                    )
                except WahaSafetyError:
                    raise HTTPException(409, "ycloud_audio_authorization_invalid") from None
                with store._connect() as c:
                    if c.execute(
                        "SELECT COUNT(*) FROM outbound_deliveries WHERE provider='ycloud' "
                        "AND state IN ('pending','retryable','sending','unknown','failed')"
                    ).fetchone()[0]:
                        raise HTTPException(409, "pending_delivery_requires_review")
                probe_account()
                remote = witness.command("status", operator=True)
                if (
                    remote.get("active")
                    or remote.get("policy") != journal.persistent_policy
                    or remote.get("audience_authorization") != journal.audience_authorization
                ):
                    raise HTTPException(409, "ycloud_external_policy_unverified")
                if remote.get("audio_authorization") is None:
                    remote = witness.command(
                        "authorize_audio",
                        operator=True,
                        expected_revision=remote["revision"],
                        authorization=authorization,
                    )
                if remote.get("audio_authorization") != authorization:
                    raise HTTPException(409, "ycloud_external_audio_unverified")
                journal.adopt_audio(
                    authorization,
                    control_revision=data["control_revision"],
                    authority_revision=remote["revision"],
                )
                witness.audio_authorization_id = authorization["id"]
                return ready()

        try:
            return await anyio.to_thread.run_sync(configure)
        except OutboundOutcomeUnknown:
            raise HTTPException(503, "ycloud_audio_uncertain_check_status") from None

    @app.post("/ops/monthly-budget")
    async def monthly_budget(request: Request):
        data = await request.json()

        def configure():
            with journal.lock:
                journal.refresh()
                if (
                    not continuous
                    or data.get("confirmed_scope") != journal.scope
                    or type(data.get("control_revision")) is not int
                    or data["control_revision"] != journal.control_revision
                    or journal.persistent_policy is None
                ):
                    raise HTTPException(409, "monthly_budget_requires_current_paused_policy")
                remote = witness.command("status")
                if remote.get("policy") != journal.persistent_policy or remote.get("active"):
                    raise HTTPException(409, "ycloud_external_policy_unverified")
                status = journal.configure_monthly_budget(
                    control_revision=journal.control_revision, authority_revision=remote["revision"]
                )
                return {"configured": True, "active": False, "monthly_ai_budget": status}

        return await anyio.to_thread.run_sync(configure)

    @app.post("/ops/{action}")
    def control(action: str):
        with journal.lock:
            if action in {"pause", "emergency"}:
                if journal.continuity_enabled:
                    journal.set_continuity(enabled=True, desired=False)
                journal.change("emergency" if action == "emergency" else "pause")
                store.suppress_unstarted_generations()
                witness.command("emergency" if action == "emergency" else "pause", operator=True)
            elif action in {"activate", "resume"}:
                if store.pg is not None and not store.pg.permitted():
                    raise HTTPException(409, "pilot_control_blocked")
                if not runtime_available():
                    raise HTTPException(409, "executor_failure_requires_review_and_restart")
                probe_account()
                if continuous and not journal.policy_current():
                    raise HTTPException(409, "monthly_budget_configuration_required")
                if (
                    not continuous
                    and not s.ycloud_authorized_at <= datetime.now(UTC) < s.ycloud_authorized_until
                ):
                    raise HTTPException(409, "ycloud_test_expired")
                with store._connect() as c:
                    if (
                        store.pg is not None
                        and c.execute(
                            "SELECT 1 FROM outbound_deliveries WHERE provider='ycloud' "
                            "AND state IN ('pending','retryable') LIMIT 1"
                        ).fetchone()
                    ):
                        raise HTTPException(409, "pending_delivery_requires_review")
                    unresolved = c.execute(
                        "SELECT COUNT(*) FROM outbound_deliveries WHERE provider='ycloud' "
                        "AND state IN ('sending','unknown','failed')"
                    ).fetchone()[0]
                if unresolved or journal.unresolved:
                    raise HTTPException(409, "unknown_delivery_requires_reconciliation")
                if installation:
                    from rj_studio_ai.livia_pg.recovery import reconciled

                    if not reconciled(store, witness.command("status"), activating=True):
                        raise HTTPException(409, "installation_not_reconciled")
                if owner_session.personal(s):
                    owner_session.activate(store, witness.command("status"))
                else:
                    witness.command(
                        "activate",
                        operator=True,
                        **pilot.binding(s, journal.scope),
                        **({"policy_id": witness.policy_id} if continuous else {}),
                    )
                journal.change("resume")
                if journal.continuity_enabled or (
                    installation and getattr(s, "recover_authorized", False)
                ):
                    journal.set_continuity(enabled=True, desired=True)
            elif action == "test":
                return {
                    **probe_account(),
                    "connection_diagnostics": ready()["connection_diagnostics"],
                }
            else:
                raise HTTPException(404)
            return ready()

    app.state.local_control = control
    app.state.local_status = ready

    @app.post("/ops/reconciliation/{delivery_id}")
    async def reconcile(delivery_id: int, request: Request):
        data = await request.json()
        if data.get("confirmed") is not True or type(data.get("control_revision")) is not int:
            raise HTTPException(409, "ycloud_reconciliation_confirmation_required")
        try:
            return await anyio.to_thread.run_sync(
                lambda: reconcile_ycloud(
                    store,
                    api,
                    delivery_id=delivery_id,
                    provider_message_id=data.get("provider_message_id"),
                    expected_revision=data["control_revision"],
                )
            )
        except (ValueError, httpx.HTTPError, sqlite3.Error):
            raise HTTPException(409, "ycloud_reconciliation_evidence_unverified") from None

    @app.get("/ops/conversations/{opaque}")
    def conversation(opaque: str):
        return store.get_automation_state(opaque)

    @app.post("/ops/conversations/{opaque}/{action}")
    async def change_conversation(opaque: str, action: str, request: Request):
        data = await request.json()
        try:
            if action == "release-handoff":
                if data.get("confirmed") is not True:
                    raise HTTPException(409, "handoff_release_confirmation_required")
                return store.release_operational_handoff(
                    opaque, data.get("revision"), data.get("episode")
                )
            return store.change_automation(
                opaque,
                action,
                data["operation_id"],
                data.get("expected_revision", data.get("revision")),
                "local-console",
            )
        except (OperationConflict, KeyError):
            raise HTTPException(409, "conversation_revision_conflict") from None

    return app
