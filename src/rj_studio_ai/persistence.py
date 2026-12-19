import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from pathlib import Path
from uuid import uuid4

from rj_studio_ai.appointment_intake import AppointmentIntake, AppointmentIntakeUpdate
from rj_studio_ai.channel_lifecycle import (
    TelnyxChannelBinding,
    apply_pending_lifecycle,
    bind_channel,
    channel_allows_automation,
    validate_lifecycle_scope,
)
from rj_studio_ai.deadline import ExecutionDeadline
from rj_studio_ai.delivery_status_events import (
    reconcile_statuses,
    record_status,
    validate_status,
)
from rj_studio_ai.domain import (
    ChannelAvailabilityChanged,
    DeliveryStatus,
    DeliveryStatusReceived,
    HumanMessageObserved,
    InboundAudioReceived,
    InboundMessage,
    InboundMessageReceived,
    MessageRecord,
    OutboundMessage,
    ProviderWebhookEvent,
)
from rj_studio_ai.generation import GenerationMetric
from rj_studio_ai.generation_pause import apply_pending_human_pauses
from rj_studio_ai.handoff import HandoffReason
from rj_studio_ai.human_message_context import record_human_text
from rj_studio_ai.inbound_events import (
    record_inbound_event,
    validate_message_scope,
    validated_event_time,
)
from rj_studio_ai.migrations import MigrationManager
from rj_studio_ai.operational_events import OPERATIONAL_EVENT_TYPES, record_operational_event
from rj_studio_ai.sqlite import (
    DEFAULT_BUSY_TIMEOUT_SECONDS,
    SqliteDurabilityError,
    SqliteDurabilityState,
    apply_sqlite_connection_pragmas,
    busy_timeout_milliseconds,
    configure_sqlite_connection,
    inspect_sqlite_connection,
    require_file_backed_database,
)
from rj_studio_ai.telnyx_request import TelnyxRequest, TelnyxRequestSigner, bind_http_request
from rj_studio_ai.telnyx_submission import RetryEvidence, SubmissionAssessment, assess_submission
from rj_studio_ai.whatsapp_policy import payload_fingerprint


class PersistenceUnavailable(RuntimeError):
    """Raised when SQLite cannot complete a persistence operation."""


class GenerationRecoveryNotAvailable(RuntimeError):
    """Raised when an operator selects a Message that cannot be recovered."""


class GenerationRecoveryBlocked(GenerationRecoveryNotAvailable):
    """Raised when an earlier non-terminal Message prevents recovery."""


class GenerationState(StrEnum):
    PROCESSING = "processing"
    RETRYABLE = "retryable"
    COMPLETED = "completed"
    SUPPRESSED = "suppressed"


class DeliveryState(StrEnum):
    PENDING = "pending"
    SENDING = "sending"
    RETRYABLE = "retryable"
    UNKNOWN = "unknown"
    ACCEPTED = "accepted"
    SENT = "sent"
    DELIVERED = "delivered"
    READ = "read"
    FAILED = "failed"
    CANCELLED = "cancelled"
    ACCEPTED_LEGACY = "accepted_legacy"


class DeliveryStatusDisposition(StrEnum):
    APPLIED = "applied"
    BUFFERED = "buffered"
    IGNORED = "ignored"


@dataclass(frozen=True, slots=True)
class GenerationClaimResult:
    acquired: bool
    inbound_message_id: int
    state: GenerationState
    attempt_count: int
    owner_token: str | None
    lease_expires_at: datetime | None
    reply_body: str | None
    inbound_body: str
    blocked_by_predecessor: bool = False


@dataclass(frozen=True, slots=True)
class PurgeResult:
    messages_deleted: int
    conversations_deleted: int


@dataclass(frozen=True, slots=True)
class ConversationDeletionResult:
    messages_deleted: int
    conversations_deleted: int


@dataclass(frozen=True, slots=True)
class GenerationMetricRecord:
    attempt_number: int
    provider: str
    model: str
    configuration: str
    latency_ms: int
    input_tokens: int | None
    output_tokens: int | None
    total_tokens: int | None
    estimated_cost_microusd: int | None
    outcome: str
    error_code: str | None
    cached_input_tokens: int | None = None
    cache_write_tokens: int | None = None
    reasoning_tokens: int | None = None
    response_status: str | None = None
    incomplete_reason: str | None = None


@dataclass(frozen=True, slots=True)
class RecentContextHistory:
    """Bounded canonical turns plus whether older turns were omitted."""

    records: tuple[MessageRecord, ...]
    has_omitted_messages: bool


@dataclass(frozen=True, slots=True)
class PendingGeneration:
    """Safe operational metadata for a non-terminal inbound Message."""

    inbound_message_id: int
    conversation_id: int
    state: GenerationState
    attempt_count: int
    created_at: datetime
    lease_expires_at: datetime | None
    is_stale: bool
    blocked_by_predecessor: bool


@dataclass(frozen=True, slots=True)
class OutboundDeliveryRecord:
    delivery_id: int
    outbound_message_id: int
    inbound_message_id: int
    provider: str
    provider_channel_id: str
    recipient_address: str
    body: str
    state: DeliveryState
    attempt_count: int
    owner_token: str | None
    lease_expires_at: datetime | None
    next_attempt_at: datetime | None
    provider_message_id: str | None
    safe_error_code: str | None
    accepted_at: datetime | None
    created_at: datetime
    updated_at: datetime
    handoff_token: str | None = None
    submission_key: str | None = None
    first_submission_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class HumanHandoffRecord:
    conversation_id: int
    active: bool
    owner_token: str
    reason_code: HandoffReason
    activated_at: datetime
    released_at: datetime | None


@dataclass(frozen=True, slots=True)
class DeliveryAttemptRecord:
    attempt_number: int
    outcome: str
    provider_message_id: str | None
    safe_error_code: str | None
    started_at: datetime
    completed_at: datetime | None
    submission_started_at: datetime | None = None
    retry_evidence: str | None = None


@dataclass(frozen=True, slots=True)
class DeliveryMetricRecord:
    provider: str
    state: DeliveryState
    attempt_count: int
    acceptance_latency_ms: int | None
    latest_attempt_latency_ms: int | None
    safe_error_code: str | None


@dataclass(frozen=True, slots=True)
class BlockedDelivery:
    delivery_id: int
    conversation_id: int
    provider: str
    state: DeliveryState
    attempt_count: int
    safe_error_code: str
    updated_at: datetime


class SqliteConversationStore:
    _generation_lease = timedelta(seconds=30)
    _delivery_lease = timedelta(seconds=30)
    _maximum_generation_attempts = 2

    inbound_event_clock_skew = timedelta(0)

    def __init__(
        self,
        database_path: Path,
        *,
        busy_timeout_seconds: float = DEFAULT_BUSY_TIMEOUT_SECONDS,
        telnyx_request_signer: TelnyxRequestSigner | None = None,
        telnyx_egress_quarantined: bool = False,
    ) -> None:
        self._database_path = database_path
        self._busy_timeout_seconds = busy_timeout_seconds
        # Process configuration, deliberately not read from a restoreable SQLite row.
        # Operational release/antirollback infrastructure is NOT implemented here.
        self._telnyx_request_signer = telnyx_request_signer
        self._telnyx_egress_quarantined = telnyx_egress_quarantined
        self._migrations = MigrationManager(
            database_path,
            busy_timeout_seconds=busy_timeout_seconds,
        )

    def initialize(self) -> None:
        self._migrations.upgrade()
        try:
            with self._connect() as connection:
                connection.execute("BEGIN IMMEDIATE")
                apply_pending_human_pauses(connection, timestamp=self._utc_time(None).isoformat())
                apply_pending_lifecycle(connection, self._utc_time(None).isoformat())
        except sqlite3.Error:
            raise PersistenceUnavailable("Operational pause recovery is unavailable") from None

    def get_appointment_intake(
        self,
        *,
        conversation_id: int | None = None,
        inbound_message_id: int | None = None,
        lock_timeout: float | None = None,
    ) -> AppointmentIntake | None:
        """Explicit inspection of three preferences; no full Message or address."""
        if (conversation_id is None) == (inbound_message_id is None):
            raise ValueError("Select one Conversation or inbound Message")
        try:
            with self._connect(lock_timeout) as connection:
                row = connection.execute(
                    "SELECT * FROM appointment_intakes WHERE conversation_id = "
                    + (
                        "?"
                        if conversation_id is not None
                        else "(SELECT conversation_id FROM messages "
                        "WHERE id = ? AND direction = 'inbound')"
                    ),
                    (conversation_id if conversation_id is not None else inbound_message_id,),
                ).fetchone()
                return (
                    None
                    if row is None
                    else AppointmentIntake(
                        conversation_id=int(row[0]),
                        episode_token=str(row[1]),
                        state=str(row[2]),
                        desired_service=row[3],
                        preferred_time=row[4],
                        professional_preference=row[5],
                        clarification_count=int(row[6]),
                        awaiting_field=row[7],
                        last_inbound_message_id=int(row[8]),
                        handoff_token=row[9],
                        updated_at=datetime.fromisoformat(row[10]),
                        preferred_day=row[11],
                        request_kind=row[12],
                        recovery_offered=bool(row[13]),
                    )
                )
        except sqlite3.Error as error:
            raise PersistenceUnavailable("Appointment intake persistence is unavailable") from error

    def list_active_handoffs(self) -> list[HumanHandoffRecord]:
        """Operational metadata only: no Customer address or Message body."""
        try:
            with self._connect() as connection:
                rows = connection.execute(
                    "SELECT conversation_id, active, owner_token, reason_code, activated_at, "
                    "released_at FROM conversation_handoffs WHERE active = 1 "
                    "ORDER BY conversation_id"
                ).fetchall()
                return [self._handoff_record(row) for row in rows]
        except sqlite3.Error as error:
            raise PersistenceUnavailable("Human Handoff persistence is unavailable") from error

    def release_handoff(
        self,
        *,
        conversation_id: int,
        owner_token: str,
        now: datetime | None = None,
    ) -> bool:
        """Release only the selected episode; never revive suppressed Messages."""
        if not owner_token.strip():
            raise ValueError("Handoff owner token must not be empty")
        try:
            with self._connect() as connection:
                connection.execute("BEGIN IMMEDIATE")
                timestamp = self._utc_time(now).isoformat()
                updated = connection.execute(
                    """
                    UPDATE conversation_handoffs SET active = 0, released_at = ?
                    WHERE conversation_id = ? AND active = 1 AND owner_token = ?
                    """,
                    (timestamp, conversation_id, owner_token),
                ).rowcount
                if not updated:
                    return False
                connection.execute(
                    "UPDATE appointment_intakes SET state = 'released', updated_at = ? "
                    "WHERE conversation_id = ? AND state = 'handoff' AND handoff_token = ?",
                    (timestamp, conversation_id, owner_token),
                )
                self._cancel_unsent_deliveries(connection, conversation_id, timestamp)
                connection.execute(
                    "UPDATE conversations SET updated_at = ? WHERE id = ?",
                    (timestamp, conversation_id),
                )
                return True
        except sqlite3.Error as error:
            raise PersistenceUnavailable("Human Handoff persistence is unavailable") from error

    @staticmethod
    def _handoff_record(row: sqlite3.Row | tuple[object, ...]) -> HumanHandoffRecord:
        return HumanHandoffRecord(
            conversation_id=int(row[0]),
            active=bool(row[1]),
            owner_token=str(row[2]),
            reason_code=HandoffReason(str(row[3])),
            activated_at=datetime.fromisoformat(str(row[4])),
            released_at=None if row[5] is None else datetime.fromisoformat(str(row[5])),
        )

    @staticmethod
    def _cancel_unsent_deliveries(
        connection: sqlite3.Connection,
        conversation_id: int,
        timestamp: str,
        *,
        except_handoff_token: str | None = None,
    ) -> None:
        rows = connection.execute(
            """
            SELECT delivery.id FROM outbound_deliveries AS delivery
            JOIN messages AS outbound ON outbound.id = delivery.outbound_message_id
            WHERE outbound.conversation_id = ?
              AND (? IS NULL OR delivery.handoff_token IS NOT ?)
              AND (
                delivery.state IN ('pending', 'retryable')
                OR (delivery.state = 'sending' AND delivery.submission_started_at IS NULL)
                OR (delivery.state = 'unknown' AND delivery.safe_error_code = 'legacy_unverified'
                    AND delivery.submission_started_at IS NULL AND delivery.attempt_count = 0
                    AND (delivery.provider!='telnyx' OR EXISTS (
                        SELECT 1 FROM eligible_telnyx_channels
                        WHERE channel_id=delivery.provider_channel_id
                    ))
                    AND NOT EXISTS (
                        SELECT 1 FROM conversation_automation_controls
                        WHERE conversation_id = outbound.conversation_id AND paused = 1
                    ))
              )
            """,
            (conversation_id, except_handoff_token, except_handoff_token),
        ).fetchall()
        for row in rows:
            connection.execute(
                """
                UPDATE delivery_attempts SET outcome = 'failed',
                    safe_error_code = 'handoff_cancelled_before_submission', completed_at = ?
                WHERE outbound_delivery_id = ? AND outcome = 'started'
                """,
                (timestamp, row[0]),
            )
            connection.execute(
                """
                UPDATE outbound_deliveries SET state = 'cancelled', owner_token = NULL,
                    lease_expires_at = NULL, next_attempt_at = NULL,
                    safe_error_code = 'handoff_cancelled_before_submission', updated_at = ?
                WHERE id = ?
                """,
                (timestamp, row[0]),
            )

    def migrations_are_current(self) -> bool:
        return self._migrations.is_current()

    def sqlite_durability_checks(self) -> dict[str, str]:
        checks = {
            "sqlite_storage": "failed",
            "sqlite_journal_mode": "failed",
            "sqlite_synchronous": "failed",
            "sqlite_foreign_keys": "failed",
            "sqlite_busy_timeout": "failed",
        }
        try:
            require_file_backed_database(self._database_path)
            if not self._database_path.is_file():
                return checks
            checks["sqlite_storage"] = "ok"
            with closing(
                sqlite3.connect(
                    self._database_path,
                    timeout=self._busy_timeout_seconds,
                )
            ) as connection:
                apply_sqlite_connection_pragmas(
                    connection,
                    busy_timeout_seconds=self._busy_timeout_seconds,
                    set_journal_mode=False,
                )
                state = inspect_sqlite_connection(connection)
            checks.update(
                state.readiness_checks(
                    expected_busy_timeout_ms=busy_timeout_milliseconds(self._busy_timeout_seconds)
                )
            )
        except (sqlite3.Error, SqliteDurabilityError):
            return checks
        return checks

    def connection_durability_state(self) -> SqliteDurabilityState:
        with self._connect() as connection:
            return inspect_sqlite_connection(connection)

    def is_writable(self) -> bool:
        if not self._database_path.is_file():
            return False
        try:
            with self._connect() as connection:
                connection.execute("BEGIN IMMEDIATE")
                connection.execute("UPDATE alembic_version SET version_num = version_num")
                connection.rollback()
        except (sqlite3.Error, SqliteDurabilityError):
            return False
        return True

    def get_or_create_reply(self, message: InboundMessage, reply_body: str) -> str:
        try:
            return self._get_or_create_reply(message, reply_body)
        except sqlite3.Error as error:
            raise PersistenceUnavailable("Conversation persistence is unavailable") from error

    def claim_generation(
        self,
        message: InboundMessage,
        *,
        now: datetime | None = None,
        lock_timeout: float | None = None,
    ) -> GenerationClaimResult:
        try:
            return self._claim_generation(message, now, lock_timeout)
        except sqlite3.Error as error:
            raise PersistenceUnavailable("Conversation persistence is unavailable") from error

    def admit_generation(
        self,
        message: InboundMessage,
        *,
        now: datetime | None = None,
        lock_timeout: float | None = None,
    ) -> GenerationClaimResult:
        """Persist an inbound Message without acquiring its generation claim."""
        try:
            with self._connect(lock_timeout) as connection:
                connection.execute("BEGIN IMMEDIATE")
                current_time = self._utc_time(now)
                inbound_message_id = self._get_or_create_inbound(
                    connection,
                    message,
                    current_time.isoformat(),
                )
                return self._generation_result(
                    connection,
                    inbound_message_id,
                    acquired=False,
                )
        except sqlite3.Error as error:
            raise PersistenceUnavailable("Conversation persistence is unavailable") from error

    def generation_channel_is_available(
        self, *, inbound_message_id: int, lock_timeout: float | None = None
    ) -> bool:
        """Recheck the durable channel immediately before starting generation I/O."""
        try:
            with self._connect(lock_timeout) as connection:
                row = connection.execute(
                    "SELECT provider,recipient_address FROM messages "
                    "WHERE id=? AND direction='inbound'",
                    (inbound_message_id,),
                ).fetchone()
                return row is not None and channel_allows_automation(connection, *row)
        except sqlite3.Error:
            raise PersistenceUnavailable("Channel eligibility is unavailable") from None

    def record_webhook_events(
        self,
        events: tuple[ProviderWebhookEvent, ...],
        *,
        now: datetime | None = None,
        lock_timeout: float | None = None,
        deadline: ExecutionDeadline | None = None,
        require_message_provenance: bool = False,
        channel_binding: TelnyxChannelBinding | None = None,
        suppress_generation: bool = False,
        generation_admission_after: datetime | None = None,
    ) -> None:
        """Persist one authenticated provider batch atomically before its ACK."""
        for event in events:
            if isinstance(event, DeliveryStatusReceived):
                self._validate_delivery_status(event)
            elif (
                not isinstance(event, InboundMessage) and type(event) not in OPERATIONAL_EVENT_TYPES
            ):
                raise ValueError("Unsupported canonical provider event")

        def require_budget() -> None:
            if deadline is not None and deadline.is_expired():
                raise PersistenceUnavailable("Webhook ingress deadline expired")

        require_budget()
        if deadline is not None:
            remaining = deadline.remaining_budget()
            lock_timeout = remaining if lock_timeout is None else min(lock_timeout, remaining)
        try:
            with self._connect(lock_timeout) as connection:
                if deadline is not None:
                    connection.set_progress_handler(lambda: int(deadline.is_expired()), 1000)
                connection.execute("BEGIN IMMEDIATE")
                timestamp = self._utc_time(now).isoformat()
                require_budget()
                if channel_binding is not None:
                    bind_channel(connection, channel_binding, timestamp)
                for event in events:
                    require_budget()
                    if isinstance(event, ChannelAvailabilityChanged) and event.provider == "telnyx":
                        validate_lifecycle_scope(connection, event)
                    elif require_message_provenance and not isinstance(
                        event, DeliveryStatusReceived
                    ):
                        validate_message_scope(connection, event)
                    if isinstance(event, DeliveryStatusReceived):
                        self._record_delivery_status_in_transaction(
                            connection,
                            event=event,
                            timestamp=timestamp,
                        )
                    elif type(event) in OPERATIONAL_EVENT_TYPES:
                        record_operational_event(connection, event, received_at=timestamp)
                        if (
                            isinstance(event, ChannelAvailabilityChanged)
                            and event.provider == "telnyx"
                        ):
                            apply_pending_lifecycle(connection, timestamp)
                        if isinstance(event, HumanMessageObserved):
                            apply_pending_human_pauses(
                                connection,
                                timestamp=timestamp,
                                provider=event.provider,
                                customer_address=event.customer_address,
                            )
                            record_human_text(connection, event, timestamp)
                            if (
                                require_message_provenance
                                and connection.execute(
                                    "SELECT 1 FROM human_pause_effects WHERE provider=? "
                                    "AND channel_id=? AND customer_address=? "
                                    "AND provider_message_id=?",
                                    (
                                        event.provider,
                                        event.channel_id,
                                        event.customer_address,
                                        event.provider_message_id,
                                    ),
                                ).fetchone()
                                is None
                            ):
                                raise ValueError("Unresolved human activity")
                    else:
                        if (
                            isinstance(event, InboundMessageReceived)
                            and require_message_provenance
                            and not record_inbound_event(connection, event, received_at=timestamp)
                        ):
                            continue
                        inbound_id = self._get_or_create_inbound(connection, event, timestamp)
                        metadata = getattr(event, "metadata", None)
                        source = None if metadata is None else metadata.message_occurred_at
                        admitted = generation_admission_after is None or (
                            source is not None
                            and generation_admission_after < source
                            and validated_event_time(
                                source,
                                metadata.occurred_at,
                                datetime.fromisoformat(timestamp),
                                envelope_clock_skew=self.inbound_event_clock_skew,
                            )
                            is not None
                        )
                        if suppress_generation or not admitted:
                            connection.execute(
                                "UPDATE message_processing SET state='suppressed',updated_at=? "
                                "WHERE inbound_message_id=? AND state='retryable' "
                                "AND attempt_count=0",
                                (timestamp, inbound_id),
                            )
                        if isinstance(event, InboundAudioReceived):
                            connection.execute(
                                "INSERT OR IGNORE INTO ycloud_audio_jobs "
                                "(inbound_message_id,media_url,mime_type,"
                                "expected_sha256,state,updated_at) "
                                "VALUES(?,?,?,?,?,?)",
                                (
                                    inbound_id,
                                    event.attachment.url,
                                    event.attachment.mime_type,
                                    event.attachment.sha256,
                                    "suppressed"
                                    if suppress_generation or not admitted
                                    else "pending",
                                    timestamp,
                                ),
                            )
                require_budget()
        except sqlite3.Error:
            # SQL errors may contain external identifiers (including trigger messages).
            raise PersistenceUnavailable("Provider webhook persistence is unavailable") from None

    def record_telnyx_ingress_rejection(
        self, *, deadline: ExecutionDeadline, now: datetime
    ) -> None:
        """One aggregate observation per rejected request, never an event receipt."""
        try:
            if deadline.is_expired():
                raise PersistenceUnavailable("Webhook ingress deadline expired")
            with self._connect(deadline.remaining_budget()) as connection:
                connection.execute("BEGIN IMMEDIATE")
                timestamp = self._utc_time(now).isoformat()
                connection.execute(
                    "INSERT INTO telnyx_ingress_rejections VALUES('payload_rejected',1,?,?) "
                    "ON CONFLICT(reason) DO UPDATE SET observations="
                    "MIN(observations,9223372036854775806)+1,last_seen_at=excluded.last_seen_at",
                    (timestamp, timestamp),
                )
                if deadline.is_expired():
                    raise PersistenceUnavailable("Webhook ingress deadline expired")
        except sqlite3.Error:
            raise PersistenceUnavailable("Ingress rejection observation unavailable") from None

    def meta_free_form_is_eligible(
        self,
        message: OutboundMessage,
        *,
        now: datetime | None = None,
        service_window: timedelta = timedelta(hours=24),
    ) -> bool:
        """Return whether a durable Meta inbound keeps the free-form window open."""
        current_time = self._utc_time(now)
        cutoff = current_time - service_window
        try:
            with self._connect() as connection:
                row = connection.execute(
                    """
                    SELECT EXISTS(
                        SELECT 1
                        FROM messages AS inbound
                        JOIN conversations AS conversation
                          ON conversation.id = inbound.conversation_id
                        WHERE inbound.direction = 'inbound'
                          AND inbound.provider = 'meta'
                          AND inbound.recipient_address = ?
                          AND conversation.customer_address = ?
                          AND inbound.created_at >= ?
                          AND inbound.created_at <= ?
                    )
                    """,
                    (
                        message.sender_address,
                        message.recipient_address,
                        cutoff.isoformat(),
                        current_time.isoformat(),
                    ),
                ).fetchone()
        except sqlite3.Error as error:
            raise PersistenceUnavailable("Meta channel eligibility is unavailable") from error
        return bool(row[0])

    def mark_generation_retryable(
        self,
        *,
        inbound_message_id: int,
        owner_token: str,
        now: datetime | None = None,
        lock_timeout: float | None = None,
    ) -> bool:
        if not owner_token.strip():
            raise ValueError("Generation owner token must not be empty")
        try:
            with self._connect(lock_timeout) as connection:
                connection.execute("BEGIN IMMEDIATE")
                current_time = self._utc_time(now)
                updated = connection.execute(
                    """
                    UPDATE message_processing
                    SET state = 'retryable',
                        owner_token = NULL,
                        lease_expires_at = NULL,
                        updated_at = ?
                    WHERE inbound_message_id = ?
                      AND state = 'processing'
                      AND owner_token = ?
                      AND lease_expires_at > ?
                    """,
                    (
                        current_time.isoformat(),
                        inbound_message_id,
                        owner_token,
                        current_time.isoformat(),
                    ),
                ).rowcount
            return updated == 1
        except sqlite3.Error as error:
            raise PersistenceUnavailable("Conversation persistence is unavailable") from error

    def complete_generation(
        self,
        *,
        inbound_message_id: int,
        owner_token: str,
        reply_body: str,
        delivery_state: DeliveryState = DeliveryState.UNKNOWN,
        handoff_reason: HandoffReason | str | None = None,
        appointment_intake: AppointmentIntakeUpdate | None = None,
        now: datetime | None = None,
        lock_timeout: float | None = None,
    ) -> bool:
        if not owner_token.strip():
            raise ValueError("Generation owner token must not be empty")
        try:
            return self._complete_generation(
                inbound_message_id=inbound_message_id,
                owner_token=owner_token,
                reply_body=reply_body,
                delivery_state=delivery_state,
                handoff_reason=None if handoff_reason is None else HandoffReason(handoff_reason),
                appointment_intake=appointment_intake,
                now=now,
                lock_timeout=lock_timeout,
            )
        except sqlite3.Error as error:
            raise PersistenceUnavailable("Conversation persistence is unavailable") from error

    def get_delivery_for_inbound(
        self,
        inbound_message_id: int,
    ) -> OutboundDeliveryRecord | None:
        try:
            with self._connect() as connection:
                row = connection.execute(
                    f"""
                    {self._delivery_select()}
                    WHERE outbound.in_reply_to_message_id = ?
                    """,
                    (inbound_message_id,),
                ).fetchone()
        except sqlite3.Error as error:
            raise PersistenceUnavailable("Outbound Delivery persistence is unavailable") from error
        return None if row is None else self._delivery_record(row)

    def get_delivery_for_provider_inbound(
        self,
        *,
        provider: str,
        provider_message_id: str,
        lock_timeout: float | None = None,
    ) -> OutboundDeliveryRecord | None:
        try:
            with self._connect(lock_timeout) as connection:
                row = connection.execute(
                    f"""
                    {self._delivery_select()}
                    JOIN messages AS inbound ON inbound.id = outbound.in_reply_to_message_id
                    WHERE inbound.provider = ?
                      AND inbound.provider_message_id = ?
                      AND inbound.direction = 'inbound'
                    """,
                    (provider, provider_message_id),
                ).fetchone()
        except sqlite3.Error as error:
            raise PersistenceUnavailable("Outbound Delivery persistence is unavailable") from error
        return None if row is None else self._delivery_record(row)

    def legacy_delivery_mode_is_safe(self) -> bool:
        """Reject rollback while proactive work could be stranded or duplicated."""
        try:
            with self._connect() as connection:
                row = connection.execute(
                    """
                    SELECT NOT EXISTS(
                        SELECT 1
                        FROM outbound_deliveries
                        WHERE state IN ('pending', 'sending', 'retryable')
                           OR (
                                state = 'unknown'
                                AND safe_error_code != 'legacy_unverified'
                           )
                    ) AND NOT EXISTS(
                        SELECT 1 FROM message_processing
                        WHERE state IN ('retryable', 'processing')
                    )
                    """
                ).fetchone()
        except sqlite3.Error as error:
            raise PersistenceUnavailable("Delivery mode safety is unavailable") from error
        return bool(row[0])

    def get_delivery(self, delivery_id: int) -> OutboundDeliveryRecord | None:
        try:
            with self._connect() as connection:
                row = connection.execute(
                    f"""
                    {self._delivery_select()}
                    WHERE delivery.id = ?
                    """,
                    (delivery_id,),
                ).fetchone()
        except sqlite3.Error as error:
            raise PersistenceUnavailable("Outbound Delivery persistence is unavailable") from error
        return None if row is None else self._delivery_record(row)

    def get_delivery_attempts(self, delivery_id: int) -> list[DeliveryAttemptRecord]:
        try:
            with self._connect() as connection:
                rows = connection.execute(
                    """
                    SELECT
                        attempt_number,
                        outcome,
                        provider_message_id,
                        safe_error_code,
                        started_at,
                        completed_at, submission_started_at, retry_evidence
                    FROM delivery_attempts
                    WHERE outbound_delivery_id = ?
                    ORDER BY attempt_number
                    """,
                    (delivery_id,),
                ).fetchall()
        except sqlite3.Error as error:
            raise PersistenceUnavailable("Outbound Delivery persistence is unavailable") from error
        return [
            DeliveryAttemptRecord(
                attempt_number=int(row[0]),
                outcome=str(row[1]),
                provider_message_id=None if row[2] is None else str(row[2]),
                safe_error_code=None if row[3] is None else str(row[3]),
                started_at=datetime.fromisoformat(str(row[4])),
                completed_at=None if row[5] is None else datetime.fromisoformat(str(row[5])),
                submission_started_at=None
                if row[6] is None
                else datetime.fromisoformat(str(row[6])),
                retry_evidence=None if row[7] is None else str(row[7]),
            )
            for row in rows
        ]

    def get_delivery_metric(self, delivery_id: int) -> DeliveryMetricRecord | None:
        """Return privacy-safe latency and outcome data for one delivery."""
        try:
            with self._connect() as connection:
                row = connection.execute(
                    """
                    SELECT
                        delivery.provider,
                        delivery.state,
                        delivery.attempt_count,
                        inbound.created_at,
                        delivery.accepted_at,
                        delivery.safe_error_code,
                        attempt.started_at,
                        attempt.completed_at
                    FROM outbound_deliveries AS delivery
                    JOIN messages AS outbound ON outbound.id = delivery.outbound_message_id
                    JOIN messages AS inbound ON inbound.id = outbound.in_reply_to_message_id
                    LEFT JOIN delivery_attempts AS attempt
                      ON attempt.outbound_delivery_id = delivery.id
                     AND attempt.attempt_number = delivery.attempt_count
                    WHERE delivery.id = ?
                    """,
                    (delivery_id,),
                ).fetchone()
        except sqlite3.Error as error:
            raise PersistenceUnavailable("Outbound Delivery metrics are unavailable") from error
        if row is None:
            return None
        inbound_at = datetime.fromisoformat(str(row[3]))
        accepted_at = None if row[4] is None else datetime.fromisoformat(str(row[4]))
        attempt_started = None if row[6] is None else datetime.fromisoformat(str(row[6]))
        attempt_completed = None if row[7] is None else datetime.fromisoformat(str(row[7]))
        return DeliveryMetricRecord(
            provider=str(row[0]),
            state=DeliveryState(str(row[1])),
            attempt_count=int(row[2]),
            acceptance_latency_ms=(
                None
                if accepted_at is None
                else max(0, round((accepted_at - inbound_at).total_seconds() * 1_000))
            ),
            latest_attempt_latency_ms=(
                None
                if attempt_started is None or attempt_completed is None
                else max(
                    0,
                    round((attempt_completed - attempt_started).total_seconds() * 1_000),
                )
            ),
            safe_error_code=None if row[5] is None else str(row[5]),
        )

    def list_blocked_deliveries(self) -> list[BlockedDelivery]:
        """List operational metadata for deliveries requiring human recovery."""
        try:
            with self._connect() as connection:
                rows = connection.execute(
                    """
                    SELECT
                        delivery.id,
                        outbound.conversation_id,
                        delivery.provider,
                        delivery.state,
                        delivery.attempt_count,
                        delivery.safe_error_code,
                        delivery.updated_at
                    FROM outbound_deliveries AS delivery
                    JOIN messages AS outbound ON outbound.id = delivery.outbound_message_id
                    WHERE delivery.state IN ('unknown', 'failed') OR delivery.status_conflict = 1
                    ORDER BY delivery.updated_at, delivery.id
                    """
                ).fetchall()
        except sqlite3.Error as error:
            raise PersistenceUnavailable("Blocked Outbound Deliveries are unavailable") from error
        return [
            BlockedDelivery(
                delivery_id=int(row[0]),
                conversation_id=int(row[1]),
                provider=str(row[2]),
                state=DeliveryState(str(row[3])),
                attempt_count=int(row[4]),
                safe_error_code=str(row[5]),
                updated_at=datetime.fromisoformat(str(row[6])),
            )
            for row in rows
        ]

    def claim_next_delivery(
        self,
        *,
        provider: str | None = None,
        only_delivery_id: int | None = None,
        now: datetime | None = None,
        lock_timeout: float | None = None,
    ) -> OutboundDeliveryRecord | None:
        try:
            with self._connect(lock_timeout) as connection:
                connection.execute("BEGIN IMMEDIATE")
                current_time = self._utc_time(now)
                timestamp = current_time.isoformat()
                self._expire_ambiguous_delivery_claims(connection, timestamp)
                candidate = connection.execute(
                    """
                    SELECT delivery.id
                    FROM outbound_deliveries AS delivery
                    JOIN messages AS outbound ON outbound.id = delivery.outbound_message_id
                    JOIN messages AS inbound ON inbound.id = outbound.in_reply_to_message_id
                    JOIN message_processing AS processing
                      ON processing.inbound_message_id = inbound.id
                    WHERE delivery.state IN ('pending', 'retryable')
                      AND (? IS NULL OR delivery.provider = ?)
                      AND (? IS NULL OR delivery.id = ?)
                      AND delivery.next_attempt_at <= ?
                      AND processing.state = 'completed'
                      AND (delivery.provider!='telnyx' OR EXISTS (
                        SELECT 1 FROM eligible_telnyx_channels
                        WHERE channel_id=delivery.provider_channel_id
                      ))
                      AND NOT EXISTS (
                        SELECT 1 FROM conversation_automation_controls
                        WHERE conversation_id = outbound.conversation_id AND paused = 1
                      )
                      AND (
                        (delivery.handoff_token IS NULL AND NOT EXISTS (
                            SELECT 1 FROM conversation_handoffs WHERE active = 1
                              AND conversation_id = outbound.conversation_id
                        )) OR EXISTS (
                            SELECT 1 FROM conversation_handoffs WHERE active = 1
                              AND conversation_id = outbound.conversation_id
                              AND owner_token = delivery.handoff_token
                        )
                      )
                      AND NOT EXISTS (
                          SELECT 1
                          FROM messages AS predecessor
                          JOIN message_processing AS predecessor_processing
                            ON predecessor_processing.inbound_message_id = predecessor.id
                          LEFT JOIN messages AS predecessor_reply
                            ON predecessor_reply.in_reply_to_message_id = predecessor.id
                           AND predecessor_reply.direction = 'outbound'
                          LEFT JOIN outbound_deliveries AS predecessor_delivery
                            ON predecessor_delivery.outbound_message_id = predecessor_reply.id
                          WHERE predecessor.conversation_id = inbound.conversation_id
                            AND predecessor.direction = 'inbound'
                            AND predecessor.id < inbound.id
                            AND (
                                predecessor_processing.state NOT IN ('completed', 'suppressed')
                                OR (
                                    predecessor_processing.state = 'completed'
                                    AND (
                                        predecessor_delivery.id IS NULL
                                        OR predecessor_delivery.status_conflict = 1
                                        OR predecessor_delivery.state NOT IN (
                                            'accepted', 'sent', 'delivered', 'read',
                                            'accepted_legacy', 'cancelled'
                                        )
                                    )
                                )
                            )
                      )
                    ORDER BY delivery.next_attempt_at, delivery.id
                    LIMIT 1
                    """,
                    (provider, provider, only_delivery_id, only_delivery_id, timestamp),
                ).fetchone()
                if candidate is None:
                    return None
                delivery_id = int(candidate[0])
                owner_token = uuid4().hex
                lease_expires_at = (current_time + self._delivery_lease).isoformat()
                updated = connection.execute(
                    """
                    UPDATE outbound_deliveries
                    SET state = 'sending',
                        submission_started_at = NULL,
                        owner_token = ?,
                        lease_expires_at = ?,
                        attempt_count = attempt_count + 1,
                        next_attempt_at = NULL,
                        safe_error_code = NULL,
                        updated_at = ?
                    WHERE id = ?
                      AND state IN ('pending', 'retryable')
                      AND next_attempt_at <= ?
                    """,
                    (owner_token, lease_expires_at, timestamp, delivery_id, timestamp),
                ).rowcount
                if updated != 1:
                    raise sqlite3.IntegrityError("Outbound Delivery claim changed")
                attempt_number = int(
                    connection.execute(
                        "SELECT attempt_count FROM outbound_deliveries WHERE id = ?",
                        (delivery_id,),
                    ).fetchone()[0]
                )
                connection.execute(
                    """
                    INSERT INTO delivery_attempts (
                        outbound_delivery_id,
                        attempt_number,
                        owner_token,
                        outcome,
                        started_at
                    ) VALUES (?, ?, ?, 'started', ?)
                    """,
                    (delivery_id, attempt_number, owner_token, timestamp),
                )
                row = connection.execute(
                    f"""
                    {self._delivery_select()}
                    WHERE delivery.id = ?
                    """,
                    (delivery_id,),
                ).fetchone()
                if row is None:
                    raise sqlite3.IntegrityError("Claimed Outbound Delivery is unavailable")
                return self._delivery_record(row)
        except sqlite3.Error as error:
            raise PersistenceUnavailable("Outbound Delivery persistence is unavailable") from error

    def delivery_claim_is_current(
        self,
        *,
        delivery_id: int,
        owner_token: str,
        now: datetime | None = None,
    ) -> bool:
        if not owner_token.strip():
            return False
        try:
            with self._connect() as connection:
                row = connection.execute(
                    """
                    SELECT EXISTS(
                        SELECT 1 FROM outbound_deliveries AS delivery
                        JOIN messages AS outbound ON outbound.id = delivery.outbound_message_id
                        WHERE delivery.id = ?
                          AND delivery.state = 'sending'
                          AND delivery.owner_token = ?
                          AND delivery.lease_expires_at > ?
                          AND (delivery.provider!='telnyx' OR EXISTS (
                            SELECT 1 FROM eligible_telnyx_channels
                            WHERE channel_id=delivery.provider_channel_id
                          ))
                          AND NOT EXISTS (
                            SELECT 1 FROM conversation_automation_controls
                            WHERE conversation_id = outbound.conversation_id AND paused = 1
                          )
                          AND (
                            (delivery.handoff_token IS NULL AND NOT EXISTS (
                                SELECT 1 FROM conversation_handoffs WHERE active = 1
                                  AND conversation_id = outbound.conversation_id
                            )) OR EXISTS (
                                SELECT 1 FROM conversation_handoffs WHERE active = 1
                                  AND conversation_id = outbound.conversation_id
                                  AND owner_token = delivery.handoff_token
                            )
                          )
                    )
                    """,
                    (delivery_id, owner_token, self._utc_time(now).isoformat()),
                ).fetchone()
        except sqlite3.Error as error:
            raise PersistenceUnavailable("Outbound Delivery persistence is unavailable") from error
        return bool(row[0])

    def assess_telnyx_submission(
        self,
        *,
        delivery_id: int,
        owner_token: str,
        message: OutboundMessage | None = None,
        now: datetime | None = None,
    ) -> SubmissionAssessment:
        """Offline assessment; authorization must repeat it before possible submission."""
        try:
            with self._connect() as connection:
                connection.execute("BEGIN IMMEDIATE")
                return assess_submission(
                    connection,
                    delivery_id=delivery_id,
                    owner_token=owner_token,
                    message=message,
                    now=self._utc_time(now),
                )
        except sqlite3.Error:
            raise PersistenceUnavailable("Submission assessment unavailable") from None

    def authorize_delivery_submission(
        self,
        *,
        delivery_id: int,
        owner_token: str,
        now: datetime | None = None,
        message: OutboundMessage | None = None,
        http_request: TelnyxRequest | None = None,
    ) -> bool:
        """Fence owner, lease, handoff and operational pause before irreversible HTTP."""
        try:
            with self._connect() as connection:
                connection.execute("BEGIN IMMEDIATE")
                current_time = self._utc_time(now)
                timestamp = current_time.isoformat()
                provider = connection.execute(
                    "SELECT provider FROM outbound_deliveries WHERE id=?", (delivery_id,)
                ).fetchone()
                # YCloud requires its strict store and an ephemeral transport permit.
                # Neither a generic composition nor recovery may mint that permit.
                if provider is not None and provider[0] == "ycloud":
                    return False
                if provider is not None and provider[0] == "telnyx":
                    if self._telnyx_egress_quarantined:
                        return False
                    if self._telnyx_request_signer is not None and (
                        not isinstance(http_request, TelnyxRequest)
                        or not self._telnyx_request_signer.verify(http_request)
                    ):
                        return False
                    assessment = assess_submission(
                        connection,
                        delivery_id=delivery_id,
                        owner_token=owner_token,
                        message=message,
                        now=current_time,
                    )
                    if not assessment.eligible:
                        return False
                    if http_request is not None and (
                        message is None or not bind_http_request(connection, http_request, message)
                    ):
                        return False
                elif http_request is not None:
                    return False
                updated = connection.execute(
                    """
                    UPDATE outbound_deliveries AS delivery SET submission_started_at = ?
                    WHERE id = ? AND state = 'sending' AND owner_token = ?
                      AND lease_expires_at > ? AND submission_started_at IS NULL
                      AND EXISTS (
                        SELECT 1 FROM messages AS outbound
                        WHERE outbound.id = delivery.outbound_message_id
                        AND (delivery.provider!='telnyx' OR EXISTS (
                            SELECT 1 FROM eligible_telnyx_channels
                            WHERE channel_id=delivery.provider_channel_id
                        ))
                        AND NOT EXISTS (
                            SELECT 1 FROM outbound_deliveries AS conflict
                            JOIN messages AS prior ON prior.id=conflict.outbound_message_id
                            WHERE prior.conversation_id=outbound.conversation_id
                              AND conflict.status_conflict=1
                        )
                        AND NOT EXISTS (
                            SELECT 1 FROM conversation_automation_controls
                            WHERE conversation_id = outbound.conversation_id AND (
                                paused = 1 OR revision != (
                                    SELECT automation_revision FROM message_processing
                                    WHERE inbound_message_id = outbound.in_reply_to_message_id
                                )
                            )
                        )
                        AND (
                            (delivery.handoff_token IS NULL AND NOT EXISTS (
                                SELECT 1 FROM conversation_handoffs WHERE active = 1
                                  AND conversation_id = outbound.conversation_id
                            )) OR EXISTS (
                                SELECT 1 FROM conversation_handoffs WHERE active = 1
                                  AND conversation_id = outbound.conversation_id
                                  AND owner_token = delivery.handoff_token
                            )
                        )
                      )
                    """,
                    (timestamp, delivery_id, owner_token, timestamp),
                ).rowcount
                if updated == 1 and provider[0] == "telnyx":
                    connection.execute(
                        "UPDATE outbound_deliveries "
                        "SET first_submission_at=COALESCE(first_submission_at,?) "
                        "WHERE id=?",
                        (timestamp, delivery_id),
                    )
                    marked = connection.execute(
                        "UPDATE delivery_attempts SET submission_started_at=? "
                        "WHERE outbound_delivery_id=? AND owner_token=? AND outcome='started' "
                        "AND submission_started_at IS NULL",
                        (timestamp, delivery_id, owner_token),
                    ).rowcount
                    if marked != 1:
                        raise sqlite3.IntegrityError("Attempt submission ownership changed")
                if updated != 1 and http_request is not None:
                    connection.rollback()
                return updated == 1
        except sqlite3.Error:
            raise PersistenceUnavailable(
                "Outbound submission authorization is unavailable"
            ) from None

    def authorize_legacy_reply(
        self, *, delivery_id: int, lock_timeout: float | None = None
    ) -> bool:
        """Fence rollback-mode HTTP with handoff and operational pause policy."""
        try:
            with self._connect(lock_timeout) as connection:
                connection.execute("BEGIN IMMEDIATE")
                timestamp = self._utc_time(None).isoformat()
                updated = connection.execute(
                    """
                    UPDATE outbound_deliveries AS delivery
                    SET submission_started_at = COALESCE(submission_started_at, ?)
                    WHERE id = ? AND provider NOT IN ('telnyx', 'ycloud') AND (
                        state = 'accepted_legacy'
                        OR (state = 'unknown' AND safe_error_code = 'legacy_unverified')
                    ) AND EXISTS (
                        SELECT 1 FROM messages AS outbound
                        WHERE outbound.id = delivery.outbound_message_id
                        AND (delivery.provider!='telnyx' OR EXISTS (
                            SELECT 1 FROM eligible_telnyx_channels
                            WHERE channel_id=delivery.provider_channel_id
                        ))
                        AND NOT EXISTS (
                            SELECT 1 FROM outbound_deliveries AS conflict
                            JOIN messages AS prior ON prior.id=conflict.outbound_message_id
                            WHERE prior.conversation_id=outbound.conversation_id
                              AND conflict.status_conflict=1
                        )
                        AND NOT EXISTS (
                            SELECT 1 FROM conversation_automation_controls
                            WHERE conversation_id = outbound.conversation_id AND (
                                paused = 1 OR revision != (
                                    SELECT automation_revision FROM message_processing
                                    WHERE inbound_message_id = outbound.in_reply_to_message_id
                                )
                            )
                        )
                        AND (
                            (delivery.handoff_token IS NULL AND NOT EXISTS (
                                SELECT 1 FROM conversation_handoffs WHERE active = 1
                                  AND conversation_id = outbound.conversation_id
                            )) OR EXISTS (
                                SELECT 1 FROM conversation_handoffs WHERE active = 1
                                  AND conversation_id = outbound.conversation_id
                                  AND owner_token = delivery.handoff_token
                            )
                        )
                    )
                    """,
                    (timestamp, delivery_id),
                ).rowcount
                return updated == 1
        except sqlite3.Error as error:
            raise PersistenceUnavailable("Legacy reply authorization is unavailable") from error

    def change_automation(
        self,
        opaque_id: str,
        action: str,
        operation_id: str,
        expected_revision: int,
        operator_id: str,
        *,
        now: datetime | None = None,
    ) -> dict:
        from rj_studio_ai.automation_operations import apply_operation

        try:
            with self._connect() as connection:
                connection.execute("BEGIN IMMEDIATE")
                return apply_operation(
                    connection,
                    opaque_id,
                    action,
                    operation_id,
                    expected_revision,
                    operator_id,
                    self._utc_time(now).isoformat(),
                )
        except sqlite3.Error as error:
            raise PersistenceUnavailable("Operational change unavailable") from error

    def automation_identifier(self, inbound_message_id: int) -> str:
        try:
            with self._connect() as connection:
                row = connection.execute(
                    "SELECT opaque_id FROM conversation_operation_ids JOIN messages "
                    "USING(conversation_id) WHERE messages.id=?",
                    (inbound_message_id,),
                ).fetchone()
                if row is None:
                    raise LookupError("conversation_not_found")
                return str(row[0])
        except sqlite3.Error as error:
            raise PersistenceUnavailable("Operational state unavailable") from error

    def get_automation_state(self, opaque_id: str) -> dict:
        from rj_studio_ai.automation_operations import automation_state

        try:
            with self._connect() as connection:
                connection.execute("BEGIN")
                return automation_state(connection, opaque_id)
        except sqlite3.Error as error:
            raise PersistenceUnavailable("Operational state unavailable") from error

    def finalize_delivery(
        self,
        *,
        delivery_id: int,
        owner_token: str,
        outcome: DeliveryState,
        provider_message_id: str | None = None,
        safe_error_code: str | None = None,
        retry_at: datetime | None = None,
        retry_exhausted: bool = False,
        retry_evidence: RetryEvidence | None = None,
        now: datetime | None = None,
        lock_timeout: float | None = None,
    ) -> bool:
        if not owner_token.strip():
            raise ValueError("Delivery owner token must not be empty")
        if outcome not in {
            DeliveryState.ACCEPTED,
            DeliveryState.RETRYABLE,
            DeliveryState.UNKNOWN,
            DeliveryState.FAILED,
        }:
            raise ValueError("Invalid Outbound Delivery finalization outcome")
        if retry_exhausted and outcome is not DeliveryState.RETRYABLE:
            raise ValueError("Retry exhaustion requires a proven retryable outcome")
        if outcome is DeliveryState.ACCEPTED:
            if provider_message_id is None or not provider_message_id.strip():
                raise ValueError("Provider Acceptance requires a provider Message ID")
            safe_error_code = None
        elif safe_error_code is None or not safe_error_code.strip():
            raise ValueError("Delivery failure requires a safe error code")
        try:
            with self._connect(lock_timeout) as connection:
                connection.execute("BEGIN IMMEDIATE")
                current_time = self._utc_time(now)
                timestamp = current_time.isoformat()
                if outcome is DeliveryState.RETRYABLE:
                    if retry_at is None:
                        raise ValueError("Retryable delivery requires a retry time")
                    retry_time = self._utc_time(retry_at)
                    if retry_time <= current_time:
                        raise ValueError("Delivery retry time must be in the future")
                    next_attempt_at = retry_time.isoformat()
                else:
                    if retry_at is not None:
                        raise ValueError("Only retryable delivery can have a retry time")
                    next_attempt_at = None
                current = connection.execute(
                    """
                    SELECT delivery.attempt_count, delivery.provider, EXISTS (
                        SELECT 1 FROM conversation_automation_controls AS control
                        JOIN messages AS outbound
                          ON outbound.conversation_id = control.conversation_id
                        WHERE outbound.id = delivery.outbound_message_id AND (
                            control.paused = 1 OR control.revision != (
                                SELECT automation_revision FROM message_processing
                                WHERE inbound_message_id = outbound.in_reply_to_message_id
                            )
                        )
                    ) OR (delivery.provider='telnyx' AND NOT EXISTS (
                        SELECT 1 FROM eligible_telnyx_channels
                        WHERE channel_id=delivery.provider_channel_id
                    )) AS paused, delivery.submission_started_at
                    FROM outbound_deliveries AS delivery
                    WHERE delivery.id = ?
                      AND delivery.state = 'sending'
                      AND delivery.owner_token = ?
                      AND delivery.lease_expires_at > ?
                    """,
                    (delivery_id, owner_token, timestamp),
                ).fetchone()
                if current is None:
                    return False
                if (
                    current[1] == "telnyx"
                    and outcome is DeliveryState.RETRYABLE
                    and (
                        retry_evidence is not RetryEvidence.NOT_SUBMITTED or current[3] is not None
                    )
                ):
                    outcome = DeliveryState.UNKNOWN
                    safe_error_code = "submission_outcome_unproven"
                    next_attempt_at = None
                    retry_exhausted = False
                    retry_evidence = None
                # Resolve exhaustion against pause in this same writer transaction.
                # A paused proven-retryable result retains its attempt evidence;
                # the ready-state trigger cancels the delivery before commit.
                if retry_exhausted and not current[2]:
                    outcome = DeliveryState.FAILED
                    safe_error_code = "provider_retry_exhausted"
                    next_attempt_at = None
                attempt_number = int(current[0])
                provider = str(current[1])
                accepted_at = timestamp if outcome is DeliveryState.ACCEPTED else None
                updated = connection.execute(
                    """
                    UPDATE delivery_attempts
                    SET outcome = ?,
                        provider_message_id = ?,
                        safe_error_code = ?,
                        completed_at = ?, retry_evidence = ?
                    WHERE outbound_delivery_id = ?
                      AND attempt_number = ?
                      AND owner_token = ?
                      AND outcome = 'started'
                    """,
                    (
                        outcome,
                        provider_message_id,
                        safe_error_code,
                        timestamp,
                        retry_evidence
                        if provider == "telnyx" and outcome is DeliveryState.RETRYABLE
                        else None,
                        delivery_id,
                        attempt_number,
                        owner_token,
                    ),
                ).rowcount
                if updated != 1:
                    raise sqlite3.IntegrityError("Delivery Attempt ownership changed")
                delivery_updated = connection.execute(
                    """
                    UPDATE outbound_deliveries
                    SET state = ?,
                        owner_token = NULL,
                        lease_expires_at = NULL,
                        next_attempt_at = ?,
                        provider_message_id = ?,
                        safe_error_code = ?,
                        accepted_at = ?,
                        updated_at = ?
                    WHERE id = ?
                      AND state = 'sending'
                      AND owner_token = ?
                      AND lease_expires_at > ?
                    """,
                    (
                        outcome,
                        next_attempt_at,
                        provider_message_id,
                        safe_error_code,
                        accepted_at,
                        timestamp,
                        delivery_id,
                        owner_token,
                        timestamp,
                    ),
                ).rowcount
                if delivery_updated != 1:
                    raise sqlite3.IntegrityError("Outbound Delivery ownership changed")
                if outcome is DeliveryState.RETRYABLE:
                    policy = connection.execute(
                        """
                        SELECT outbound.conversation_id, delivery.handoff_token,
                               handoff.active, handoff.owner_token
                        FROM outbound_deliveries AS delivery
                        JOIN messages AS outbound ON outbound.id = delivery.outbound_message_id
                        LEFT JOIN conversation_handoffs AS handoff
                          ON handoff.conversation_id = outbound.conversation_id
                        WHERE delivery.id = ?
                        """,
                        (delivery_id,),
                    ).fetchone()
                    if policy is not None and (
                        (policy[1] is None and policy[2] == 1)
                        or (policy[1] is not None and (policy[2] != 1 or policy[1] != policy[3]))
                    ):
                        self._cancel_unsent_deliveries(
                            connection,
                            int(policy[0]),
                            timestamp,
                            except_handoff_token=str(policy[3]) if policy[2] == 1 else None,
                        )
                if (
                    outcome is DeliveryState.ACCEPTED
                    and provider_message_id is not None
                    and provider == "telnyx"
                ):
                    reconcile_statuses(connection, provider, provider_message_id, timestamp)
                if (
                    outcome is DeliveryState.ACCEPTED
                    and provider_message_id is not None
                    and provider != "telnyx"
                ):
                    pending_status = connection.execute(
                        """
                        SELECT status, safe_error_code
                        FROM pending_delivery_statuses
                        WHERE provider = ? AND provider_message_id = ?
                        """,
                        (provider, provider_message_id),
                    ).fetchone()
                    if pending_status is not None:
                        self._apply_delivery_status(
                            connection,
                            delivery_id=delivery_id,
                            status=DeliveryStatus(str(pending_status[0])),
                            safe_error_code=(
                                None if pending_status[1] is None else str(pending_status[1])
                            ),
                            timestamp=timestamp,
                        )
                        connection.execute(
                            """
                            DELETE FROM pending_delivery_statuses
                            WHERE provider = ? AND provider_message_id = ?
                            """,
                            (provider, provider_message_id),
                        )
            return True
        except sqlite3.Error:
            raise PersistenceUnavailable("Outbound Delivery persistence is unavailable") from None

    def record_delivery_status(
        self,
        event: DeliveryStatusReceived,
        *,
        now: datetime | None = None,
        lock_timeout: float | None = None,
    ) -> DeliveryStatusDisposition:
        self._validate_delivery_status(event)
        try:
            with self._connect(lock_timeout) as connection:
                connection.execute("BEGIN IMMEDIATE")
                timestamp = self._utc_time(now).isoformat()
                return self._record_delivery_status_in_transaction(
                    connection,
                    event=event,
                    timestamp=timestamp,
                )
        except sqlite3.Error:
            raise PersistenceUnavailable("Delivery status persistence is unavailable") from None

    @staticmethod
    def _validate_delivery_status(event: DeliveryStatusReceived) -> None:
        if event.provider == "telnyx":
            validate_status(event)
        elif event.status is DeliveryStatus.UNKNOWN:
            raise ValueError("Unsupported delivery status")
        if not event.provider.strip() or not event.provider_message_id.strip():
            raise ValueError("Delivery status requires provider identity")
        if event.status is DeliveryStatus.FAILED:
            if event.safe_error_code is None or not event.safe_error_code.strip():
                raise ValueError("Failed delivery status requires a safe error code")
        elif event.safe_error_code is not None:
            raise ValueError("Successful delivery status cannot carry an error code")

    def _record_delivery_status_in_transaction(
        self,
        connection: sqlite3.Connection,
        *,
        event: DeliveryStatusReceived,
        timestamp: str,
    ) -> DeliveryStatusDisposition:
        if event.provider == "telnyx":
            return DeliveryStatusDisposition(record_status(connection, event, timestamp))
        delivery = connection.execute(
            """
            SELECT id
            FROM outbound_deliveries
            WHERE provider = ? AND provider_message_id = ?
            """,
            (event.provider, event.provider_message_id),
        ).fetchone()
        if delivery is not None:
            applied = self._apply_delivery_status(
                connection,
                delivery_id=int(delivery[0]),
                status=event.status,
                safe_error_code=event.safe_error_code,
                timestamp=timestamp,
            )
            if applied:
                return DeliveryStatusDisposition.APPLIED
            return DeliveryStatusDisposition.IGNORED

        existing = connection.execute(
            """
            SELECT status
            FROM pending_delivery_statuses
            WHERE provider = ? AND provider_message_id = ?
            """,
            (event.provider, event.provider_message_id),
        ).fetchone()
        if existing is None:
            connection.execute(
                """
                INSERT INTO pending_delivery_statuses (
                    provider, provider_message_id, status, safe_error_code,
                    received_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    event.provider,
                    event.provider_message_id,
                    event.status,
                    event.safe_error_code,
                    timestamp,
                    timestamp,
                ),
            )
            return DeliveryStatusDisposition.BUFFERED

        current_status = DeliveryStatus(str(existing[0]))
        if self._delivery_status_rank(event.status) <= self._delivery_status_rank(current_status):
            return DeliveryStatusDisposition.IGNORED
        connection.execute(
            """
            UPDATE pending_delivery_statuses
            SET status = ?, safe_error_code = ?, updated_at = ?
            WHERE provider = ? AND provider_message_id = ?
            """,
            (
                event.status,
                event.safe_error_code,
                timestamp,
                event.provider,
                event.provider_message_id,
            ),
        )
        return DeliveryStatusDisposition.BUFFERED

    @staticmethod
    def _delivery_status_rank(status: DeliveryStatus) -> int:
        return {
            DeliveryStatus.SENT: 1,
            DeliveryStatus.DELIVERED: 2,
            DeliveryStatus.READ: 3,
            DeliveryStatus.FAILED: 4,
        }[status]

    @staticmethod
    def _apply_delivery_status(
        connection: sqlite3.Connection,
        *,
        delivery_id: int,
        status: DeliveryStatus,
        safe_error_code: str | None,
        timestamp: str,
    ) -> bool:
        current = connection.execute(
            "SELECT state FROM outbound_deliveries WHERE id = ?",
            (delivery_id,),
        ).fetchone()
        if current is None:
            raise sqlite3.IntegrityError("Outbound Delivery is unavailable")
        current_state = DeliveryState(str(current[0]))
        allowed = {
            DeliveryState.ACCEPTED: {
                DeliveryStatus.SENT,
                DeliveryStatus.DELIVERED,
                DeliveryStatus.READ,
                DeliveryStatus.FAILED,
            },
            DeliveryState.SENT: {
                DeliveryStatus.DELIVERED,
                DeliveryStatus.READ,
                DeliveryStatus.FAILED,
            },
            DeliveryState.DELIVERED: {DeliveryStatus.READ, DeliveryStatus.FAILED},
            DeliveryState.READ: {DeliveryStatus.FAILED},
        }
        if status not in allowed.get(current_state, set()):
            return False
        connection.execute(
            """
            UPDATE outbound_deliveries
            SET state = ?, safe_error_code = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                status,
                safe_error_code if status is DeliveryStatus.FAILED else None,
                timestamp,
                delivery_id,
            ),
        )
        return True

    def reconcile_legacy_delivery(
        self,
        *,
        delivery_id: int,
        resolution: DeliveryState,
        now: datetime | None = None,
    ) -> bool:
        if resolution not in {DeliveryState.ACCEPTED_LEGACY, DeliveryState.CANCELLED}:
            raise ValueError("Legacy reconciliation must accept or cancel the delivery")
        try:
            with self._connect() as connection:
                connection.execute("BEGIN IMMEDIATE")
                timestamp = self._utc_time(now).isoformat()
                accepted_at = timestamp if resolution is DeliveryState.ACCEPTED_LEGACY else None
                safe_error_code = (
                    None if resolution is DeliveryState.ACCEPTED_LEGACY else "legacy_cancelled"
                )
                updated = connection.execute(
                    """
                    UPDATE outbound_deliveries
                    SET state = ?,
                        safe_error_code = ?,
                        accepted_at = ?,
                        updated_at = ?
                    WHERE id = ?
                      AND state = 'unknown'
                      AND safe_error_code = 'legacy_unverified'
                      AND attempt_count = 0
                      AND owner_token IS NULL
                      AND lease_expires_at IS NULL
                    """,
                    (
                        resolution,
                        safe_error_code,
                        accepted_at,
                        timestamp,
                        delivery_id,
                    ),
                ).rowcount
            return updated == 1
        except sqlite3.Error as error:
            raise PersistenceUnavailable("Outbound Delivery persistence is unavailable") from error

    def confirm_legacy_delivery(
        self,
        *,
        provider: str,
        inbound_provider_message_id: str,
        now: datetime | None = None,
        lock_timeout: float | None = None,
    ) -> bool:
        """Record that the synchronous legacy reply was rendered successfully."""
        try:
            with self._connect(lock_timeout) as connection:
                connection.execute("BEGIN IMMEDIATE")
                row = connection.execute(
                    """
                    SELECT delivery.id, delivery.state
                    FROM outbound_deliveries AS delivery
                    JOIN messages AS outbound
                      ON outbound.id = delivery.outbound_message_id
                    JOIN messages AS inbound
                      ON inbound.id = outbound.in_reply_to_message_id
                    WHERE inbound.provider = ?
                      AND inbound.provider_message_id = ?
                      AND inbound.direction = 'inbound'
                    """,
                    (provider, inbound_provider_message_id),
                ).fetchone()
                if row is None:
                    return False
                if str(row[1]) == DeliveryState.ACCEPTED_LEGACY:
                    return True
                timestamp = self._utc_time(now).isoformat()
                updated = connection.execute(
                    """
                    UPDATE outbound_deliveries
                    SET state = 'accepted_legacy',
                        safe_error_code = NULL,
                        accepted_at = ?,
                        updated_at = ?
                    WHERE id = ?
                      AND state = 'unknown'
                      AND safe_error_code = 'legacy_unverified'
                      AND attempt_count = 0
                      AND owner_token IS NULL
                      AND lease_expires_at IS NULL
                    """,
                    (timestamp, timestamp, int(row[0])),
                ).rowcount
                return updated == 1
        except sqlite3.Error as error:
            raise PersistenceUnavailable("Outbound Delivery persistence is unavailable") from error

    def claim_exhausted_finalization(
        self,
        *,
        inbound_message_id: int,
        now: datetime | None = None,
        lock_timeout: float | None = None,
    ) -> GenerationClaimResult:
        """Claim only terminalization after both generation attempts are unavailable."""
        try:
            return self._claim_exhausted_finalization(
                inbound_message_id=inbound_message_id,
                now=now,
                lock_timeout=lock_timeout,
            )
        except sqlite3.Error as error:
            raise PersistenceUnavailable("Conversation persistence is unavailable") from error

    def suppress_generation(
        self,
        message: InboundMessage,
        *,
        now: datetime | None = None,
    ) -> GenerationClaimResult:
        try:
            with self._connect() as connection:
                connection.execute("BEGIN IMMEDIATE")
                current_time = self._utc_time(now)
                inbound_message_id = self._get_or_create_inbound(
                    connection,
                    message,
                    current_time.isoformat(),
                )
                current = self._generation_result(
                    connection,
                    inbound_message_id,
                    acquired=False,
                )
                if current.state is GenerationState.RETRYABLE and current.attempt_count == 0:
                    connection.execute(
                        """
                        UPDATE message_processing
                        SET state = 'suppressed', updated_at = ?
                        WHERE inbound_message_id = ?
                        """,
                        (current_time.isoformat(), inbound_message_id),
                    )
                    return self._generation_result(
                        connection,
                        inbound_message_id,
                        acquired=False,
                    )
                return current
        except sqlite3.Error as error:
            raise PersistenceUnavailable("Conversation persistence is unavailable") from error

    def get_generation(
        self,
        *,
        provider: str,
        provider_message_id: str,
    ) -> GenerationClaimResult | None:
        try:
            with self._connect() as connection:
                row = connection.execute(
                    """
                    SELECT processing.inbound_message_id
                    FROM message_processing AS processing
                    JOIN messages AS inbound
                      ON inbound.id = processing.inbound_message_id
                    WHERE inbound.provider = ?
                      AND inbound.provider_message_id = ?
                      AND inbound.direction = 'inbound'
                    """,
                    (provider, provider_message_id),
                ).fetchone()
                if row is None:
                    return None
                return self._generation_result(connection, int(row[0]), acquired=False)
        except sqlite3.Error as error:
            raise PersistenceUnavailable("Conversation persistence is unavailable") from error

    def list_pending_generations(self, *, now: datetime | None = None) -> list[PendingGeneration]:
        """List retryable or lease-expired work without exposing Customer content."""
        try:
            with self._connect() as connection:
                current_time = self._utc_time(now)
                rows = connection.execute(
                    """
                    SELECT
                        inbound.id,
                        inbound.conversation_id,
                        processing.state,
                        processing.attempt_count,
                        inbound.created_at,
                        processing.lease_expires_at,
                        EXISTS (
                            SELECT 1
                            FROM messages AS predecessor
                            JOIN message_processing AS predecessor_processing
                              ON predecessor_processing.inbound_message_id = predecessor.id
                            LEFT JOIN messages AS predecessor_reply
                              ON predecessor_reply.in_reply_to_message_id = predecessor.id
                             AND predecessor_reply.direction = 'outbound'
                            LEFT JOIN outbound_deliveries AS predecessor_delivery
                              ON predecessor_delivery.outbound_message_id = predecessor_reply.id
                            WHERE predecessor.conversation_id = inbound.conversation_id
                              AND predecessor.direction = 'inbound'
                              AND predecessor.id < inbound.id
                              AND (
                                  predecessor_processing.state NOT IN ('completed', 'suppressed')
                                  OR (
                                      predecessor_processing.state = 'completed'
                                      AND (
                                          predecessor_delivery.id IS NULL
                                          OR predecessor_delivery.status_conflict = 1
                                          OR predecessor_delivery.state NOT IN (
                                              'accepted', 'sent', 'delivered', 'read',
                                              'accepted_legacy', 'cancelled'
                                          )
                                      )
                                  )
                              )
                        ) AS blocked_by_predecessor
                    FROM message_processing AS processing
                    JOIN messages AS inbound ON inbound.id = processing.inbound_message_id
                    WHERE processing.state = 'retryable'
                       OR (
                            processing.state = 'processing'
                        AND processing.lease_expires_at <= ?
                       )
                    ORDER BY inbound.id
                    """,
                    (current_time.isoformat(),),
                ).fetchall()
        except sqlite3.Error as error:
            raise PersistenceUnavailable("Conversation persistence is unavailable") from error
        return [
            PendingGeneration(
                inbound_message_id=int(row[0]),
                conversation_id=int(row[1]),
                state=GenerationState(str(row[2])),
                attempt_count=int(row[3]),
                created_at=datetime.fromisoformat(str(row[4])),
                lease_expires_at=None if row[5] is None else datetime.fromisoformat(str(row[5])),
                is_stale=GenerationState(str(row[2])) is GenerationState.PROCESSING,
                blocked_by_predecessor=bool(row[6]),
            )
            for row in rows
        ]

    def load_recoverable_inbound_message(
        self,
        *,
        inbound_message_id: int,
        now: datetime | None = None,
    ) -> InboundMessage:
        """Return one selected eligible inbound Message without changing its lifecycle."""
        try:
            with self._connect() as connection:
                connection.execute("BEGIN IMMEDIATE")
                current_time = self._utc_time(now)
                row = connection.execute(
                    """
                    SELECT
                        inbound.provider,
                        inbound.provider_message_id,
                        conversation.customer_address,
                        inbound.recipient_address,
                        inbound.body,
                        processing.state,
                        processing.lease_expires_at,
                        EXISTS (
                            SELECT 1
                            FROM messages AS predecessor
                            JOIN message_processing AS predecessor_processing
                              ON predecessor_processing.inbound_message_id = predecessor.id
                            LEFT JOIN messages AS predecessor_reply
                              ON predecessor_reply.in_reply_to_message_id = predecessor.id
                             AND predecessor_reply.direction = 'outbound'
                            LEFT JOIN outbound_deliveries AS predecessor_delivery
                              ON predecessor_delivery.outbound_message_id = predecessor_reply.id
                            WHERE predecessor.conversation_id = inbound.conversation_id
                              AND predecessor.direction = 'inbound'
                              AND predecessor.id < inbound.id
                              AND (
                                  predecessor_processing.state NOT IN ('completed', 'suppressed')
                                  OR (
                                      predecessor_processing.state = 'completed'
                                      AND (
                                          predecessor_delivery.id IS NULL
                                          OR predecessor_delivery.status_conflict = 1
                                          OR predecessor_delivery.state NOT IN (
                                              'accepted', 'sent', 'delivered', 'read',
                                              'accepted_legacy', 'cancelled'
                                          )
                                      )
                                  )
                              )
                        ) AS blocked_by_predecessor
                    FROM messages AS inbound
                    JOIN conversations AS conversation ON conversation.id = inbound.conversation_id
                    JOIN message_processing AS processing
                      ON processing.inbound_message_id = inbound.id
                    WHERE inbound.id = ? AND inbound.direction = 'inbound'
                    """,
                    (inbound_message_id,),
                ).fetchone()
                if row is None:
                    raise GenerationRecoveryNotAvailable("Inbound Message is unavailable")
                state = GenerationState(str(row[5]))
                lease_expires_at = None if row[6] is None else datetime.fromisoformat(str(row[6]))
                if state in {GenerationState.COMPLETED, GenerationState.SUPPRESSED}:
                    raise GenerationRecoveryNotAvailable("Inbound Message is terminal")
                if (
                    state is GenerationState.PROCESSING
                    and lease_expires_at is not None
                    and lease_expires_at > current_time
                ):
                    raise GenerationRecoveryNotAvailable("Inbound Message has an active claim")
                if bool(row[7]):
                    raise GenerationRecoveryBlocked("Inbound Message is blocked by a predecessor")
                provider_message_id = row[1]
                if provider_message_id is None:
                    raise GenerationRecoveryNotAvailable(
                        "Inbound Message has no provider identifier"
                    )
                return InboundMessage(
                    provider=str(row[0]),
                    provider_message_id=str(provider_message_id),
                    customer_address=str(row[2]),
                    recipient_address=str(row[3]),
                    body=str(row[4]),
                )
        except sqlite3.Error as error:
            raise PersistenceUnavailable("Conversation persistence is unavailable") from error

    def record_generation_metric(
        self,
        *,
        inbound_message_id: int,
        attempt_number: int,
        metric: GenerationMetric,
        now: datetime | None = None,
        lock_timeout: float | None = None,
    ) -> None:
        try:
            with self._connect(lock_timeout) as connection:
                connection.execute("BEGIN IMMEDIATE")
                connection.execute(
                    """
                    INSERT INTO generation_metrics (
                        inbound_message_id, attempt_number, provider, model, configuration,
                        latency_ms, input_tokens, output_tokens, total_tokens,
                        estimated_cost_microusd, outcome, error_code, created_at,
                        cached_input_tokens, cache_write_tokens, reasoning_tokens,
                        response_status, incomplete_reason
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        inbound_message_id,
                        attempt_number,
                        metric.provider,
                        metric.model,
                        metric.configuration,
                        metric.latency_ms,
                        metric.input_tokens,
                        metric.output_tokens,
                        metric.total_tokens,
                        metric.estimated_cost_microusd,
                        metric.outcome,
                        metric.error_code,
                        self._utc_time(now).isoformat(),
                        metric.cached_input_tokens,
                        metric.cache_write_tokens,
                        metric.reasoning_tokens,
                        metric.response_status,
                        metric.incomplete_reason,
                    ),
                )
        except sqlite3.Error as error:
            raise PersistenceUnavailable("Generation metric persistence is unavailable") from error

    def get_generation_metrics(self, *, inbound_message_id: int) -> list[GenerationMetricRecord]:
        try:
            with self._connect() as connection:
                rows = connection.execute(
                    """
                    SELECT
                        attempt_number, provider, model, configuration, latency_ms,
                        input_tokens, output_tokens, total_tokens, estimated_cost_microusd,
                        outcome, error_code, cached_input_tokens, cache_write_tokens,
                        reasoning_tokens, response_status, incomplete_reason
                    FROM generation_metrics
                    WHERE inbound_message_id = ?
                    ORDER BY attempt_number
                    """,
                    (inbound_message_id,),
                ).fetchall()
        except sqlite3.Error as error:
            raise PersistenceUnavailable("Generation metric persistence is unavailable") from error
        return [
            GenerationMetricRecord(
                attempt_number=int(row[0]),
                provider=str(row[1]),
                model=str(row[2]),
                configuration=str(row[3]),
                latency_ms=int(row[4]),
                input_tokens=None if row[5] is None else int(row[5]),
                output_tokens=None if row[6] is None else int(row[6]),
                total_tokens=None if row[7] is None else int(row[7]),
                estimated_cost_microusd=None if row[8] is None else int(row[8]),
                outcome=str(row[9]),
                error_code=None if row[10] is None else str(row[10]),
                cached_input_tokens=None if row[11] is None else int(row[11]),
                cache_write_tokens=None if row[12] is None else int(row[12]),
                reasoning_tokens=None if row[13] is None else int(row[13]),
                response_status=None if row[14] is None else str(row[14]),
                incomplete_reason=None if row[15] is None else str(row[15]),
            )
            for row in rows
        ]

    def purge_messages_older_than(self, cutoff: datetime) -> PurgeResult:
        if cutoff.utcoffset() is None:
            raise ValueError("Retention cutoff must include a timezone")
        cutoff_text = cutoff.astimezone(UTC).isoformat()
        try:
            with self._connect() as connection:
                connection.execute("BEGIN IMMEDIATE")
                self._delete_terminal_delivery_lifecycle_before_cutoff(
                    connection,
                    cutoff_text,
                )
                connection.execute(
                    "DELETE FROM appointment_intakes WHERE updated_at < ?", (cutoff_text,)
                )
                connection.execute(
                    "DELETE FROM human_message_context WHERE received_at < ?", (cutoff_text,)
                )
                messages_deleted = connection.execute(
                    "DELETE FROM messages WHERE created_at < ?",
                    (cutoff_text,),
                ).rowcount
                conversations_deleted = connection.execute(
                    """
                    DELETE FROM conversations
                    WHERE NOT EXISTS (
                        SELECT 1 FROM messages
                        WHERE messages.conversation_id = conversations.id
                    )
                    AND NOT EXISTS (
                        SELECT 1 FROM conversation_handoffs
                        WHERE conversation_id = conversations.id AND active = 1
                    )
                    AND NOT EXISTS (
                        SELECT 1 FROM conversation_automation_controls
                        WHERE conversation_id = conversations.id
                    )
                    """
                ).rowcount
        except sqlite3.Error as error:
            raise PersistenceUnavailable("Conversation persistence is unavailable") from error
        return PurgeResult(
            messages_deleted=messages_deleted,
            conversations_deleted=conversations_deleted,
        )

    def delete_conversation(
        self,
        *,
        provider: str,
        customer_address: str,
    ) -> ConversationDeletionResult:
        try:
            with self._connect() as connection:
                connection.execute("BEGIN IMMEDIATE")
                row = connection.execute(
                    """
                    SELECT id FROM conversations
                    WHERE provider = ? AND customer_address = ?
                    """,
                    (provider, customer_address),
                ).fetchone()
                if row is None:
                    return ConversationDeletionResult(0, 0)
                conversation_id = int(row[0])
                nonterminal_delivery = connection.execute(
                    """
                    SELECT EXISTS(
                        SELECT 1
                        FROM outbound_deliveries AS delivery
                        JOIN messages AS outbound
                          ON outbound.id = delivery.outbound_message_id
                        WHERE outbound.conversation_id = ?
                          AND (delivery.status_conflict = 1 OR delivery.state NOT IN (
                              'accepted', 'sent', 'delivered', 'read',
                              'failed', 'cancelled', 'accepted_legacy'
                          ))
                    )
                    """,
                    (conversation_id,),
                ).fetchone()
                if bool(nonterminal_delivery[0]):
                    raise sqlite3.IntegrityError(
                        "Conversation has nonterminal Outbound Delivery work"
                    )
                messages_deleted = int(
                    connection.execute(
                        "SELECT COUNT(*) FROM messages WHERE conversation_id = ?",
                        (conversation_id,),
                    ).fetchone()[0]
                )
                connection.execute(
                    """
                    DELETE FROM message_processing
                    WHERE inbound_message_id IN (
                        SELECT outbound.in_reply_to_message_id
                        FROM outbound_deliveries AS delivery
                        JOIN messages AS outbound
                          ON outbound.id = delivery.outbound_message_id
                        WHERE outbound.conversation_id = ?
                    )
                    """,
                    (conversation_id,),
                )
                connection.execute(
                    """
                    DELETE FROM outbound_deliveries
                    WHERE outbound_message_id IN (
                        SELECT id FROM messages WHERE conversation_id = ?
                    )
                    """,
                    (conversation_id,),
                )
                conversations_deleted = connection.execute(
                    "DELETE FROM conversations WHERE id = ?",
                    (conversation_id,),
                ).rowcount
        except sqlite3.Error as error:
            raise PersistenceUnavailable("Conversation persistence is unavailable") from error
        return ConversationDeletionResult(
            messages_deleted=messages_deleted,
            conversations_deleted=conversations_deleted,
        )

    @staticmethod
    def _delete_terminal_delivery_lifecycle_before_cutoff(
        connection: sqlite3.Connection,
        cutoff: str,
    ) -> None:
        eligible = """
            SELECT outbound.in_reply_to_message_id
            FROM outbound_deliveries AS delivery
            JOIN messages AS outbound ON outbound.id = delivery.outbound_message_id
            JOIN messages AS inbound ON inbound.id = outbound.in_reply_to_message_id
            WHERE inbound.created_at < ?
              AND outbound.created_at < ?
              AND delivery.status_conflict = 0
              AND delivery.state IN (
                  'accepted', 'sent', 'delivered', 'read',
                  'cancelled', 'accepted_legacy'
              )
        """
        connection.execute(
            f"""
            DELETE FROM message_processing
            WHERE inbound_message_id IN ({eligible})
            """,
            (cutoff, cutoff),
        )
        connection.execute(
            """
            DELETE FROM outbound_deliveries
            WHERE outbound_message_id IN (
                SELECT outbound.id
                FROM outbound_deliveries AS delivery
                JOIN messages AS outbound
                  ON outbound.id = delivery.outbound_message_id
                JOIN messages AS inbound
                  ON inbound.id = outbound.in_reply_to_message_id
                WHERE inbound.created_at < ?
                  AND outbound.created_at < ?
                  AND delivery.status_conflict = 0
                  AND delivery.state IN (
                      'accepted', 'sent', 'delivered', 'read',
                      'cancelled', 'accepted_legacy'
                  )
            )
            """,
            (cutoff, cutoff),
        )

    def _get_or_create_reply(self, message: InboundMessage, reply_body: str) -> str:
        timestamp = datetime.now(UTC).isoformat()
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            inbound_message_id = self._get_or_create_inbound(
                connection,
                message,
                timestamp,
            )
            existing = connection.execute(
                """
                SELECT inbound.conversation_id, outbound.body
                FROM messages AS inbound
                LEFT JOIN messages AS outbound
                  ON outbound.in_reply_to_message_id = inbound.id
                 AND outbound.direction = 'outbound'
                WHERE inbound.id = ?
                """,
                (inbound_message_id,),
            ).fetchone()
            if existing is None:
                raise sqlite3.IntegrityError("Persisted inbound Message is unavailable")
            conversation_id = int(existing[0])
            if existing[1] is not None:
                return str(existing[1])

            outbound_message_id = int(
                connection.execute(
                    """
                INSERT INTO messages (
                    conversation_id, provider, provider_message_id,
                    direction, body, created_at, in_reply_to_message_id
                ) VALUES (?, ?, NULL, 'outbound', ?, ?, ?)
                RETURNING id
                """,
                    (
                        conversation_id,
                        message.provider,
                        reply_body,
                        timestamp,
                        inbound_message_id,
                    ),
                ).fetchone()[0]
            )
            self._insert_delivery(
                connection,
                outbound_message_id=outbound_message_id,
                provider=message.provider,
                provider_channel_id=message.recipient_address,
                recipient_address=message.customer_address,
                delivery_state=DeliveryState.UNKNOWN,
                timestamp=timestamp,
            )
            processing_updated = connection.execute(
                """
                UPDATE message_processing
                SET state = 'completed',
                    owner_token = NULL,
                    lease_expires_at = NULL,
                    updated_at = ?
                WHERE inbound_message_id = ?
                  AND state = 'retryable'
                  AND attempt_count = 0
                """,
                (timestamp, inbound_message_id),
            ).rowcount
            if processing_updated != 1:
                raise sqlite3.IntegrityError(
                    "Automatic Reply cannot overwrite generation processing state"
                )
            connection.execute(
                """
                UPDATE conversations SET updated_at = ? WHERE id = ?
                """,
                (timestamp, conversation_id),
            )
        return reply_body

    def _claim_generation(
        self,
        message: InboundMessage,
        now: datetime | None,
        lock_timeout: float | None,
    ) -> GenerationClaimResult:
        with self._connect(lock_timeout) as connection:
            connection.execute("BEGIN IMMEDIATE")
            current_time = self._utc_time(now)
            timestamp = current_time.isoformat()
            lease_expires_at = current_time + self._generation_lease
            inbound_message_id = self._get_or_create_inbound(
                connection,
                message,
                timestamp,
            )
            current = self._generation_result(
                connection,
                inbound_message_id,
                acquired=False,
            )
            if current.state in {GenerationState.COMPLETED, GenerationState.SUPPRESSED}:
                return current
            if current.state is GenerationState.PROCESSING:
                if current.lease_expires_at is not None and current.lease_expires_at > current_time:
                    return current
                if current.attempt_count >= self._maximum_generation_attempts:
                    connection.execute(
                        """
                        UPDATE message_processing
                        SET state = 'retryable',
                            owner_token = NULL,
                            lease_expires_at = NULL,
                            updated_at = ?
                        WHERE inbound_message_id = ?
                        """,
                        (timestamp, inbound_message_id),
                    )
                    return self._generation_result(
                        connection,
                        inbound_message_id,
                        acquired=False,
                    )
            predecessor = connection.execute(
                """
                SELECT predecessor.id
                FROM messages AS current
                JOIN messages AS predecessor
                  ON predecessor.conversation_id = current.conversation_id
                 AND predecessor.direction = 'inbound'
                 AND predecessor.id < current.id
                JOIN message_processing AS predecessor_processing
                  ON predecessor_processing.inbound_message_id = predecessor.id
                LEFT JOIN messages AS predecessor_reply
                  ON predecessor_reply.in_reply_to_message_id = predecessor.id
                 AND predecessor_reply.direction = 'outbound'
                LEFT JOIN outbound_deliveries AS predecessor_delivery
                  ON predecessor_delivery.outbound_message_id = predecessor_reply.id
                WHERE current.id = ?
                  AND (
                      predecessor_processing.state NOT IN ('completed', 'suppressed')
                      OR (
                          predecessor_processing.state = 'completed'
                          AND (
                              predecessor_delivery.id IS NULL
                              OR predecessor_delivery.status_conflict = 1
                              OR predecessor_delivery.state NOT IN (
                                  'accepted', 'sent', 'delivered', 'read',
                                  'accepted_legacy', 'cancelled'
                              )
                          )
                      )
                  )
                ORDER BY predecessor.id
                LIMIT 1
                """,
                (inbound_message_id,),
            ).fetchone()
            if predecessor is not None:
                return self._generation_result(
                    connection,
                    inbound_message_id,
                    acquired=False,
                    blocked_by_predecessor=True,
                )
            if current.attempt_count >= self._maximum_generation_attempts:
                return current

            owner_token = uuid4().hex
            connection.execute(
                """
                UPDATE message_processing
                SET state = 'processing',
                    automation_revision = COALESCE((
                        SELECT control.revision FROM conversation_automation_controls AS control
                        JOIN messages ON messages.conversation_id = control.conversation_id
                        WHERE messages.id = message_processing.inbound_message_id
                    ), 0),
                    owner_token = ?,
                    lease_expires_at = ?,
                    attempt_count = attempt_count + 1,
                    updated_at = ?
                WHERE inbound_message_id = ?
                """,
                (owner_token, lease_expires_at.isoformat(), timestamp, inbound_message_id),
            )
            return self._generation_result(
                connection,
                inbound_message_id,
                acquired=True,
                acquired_owner_token=owner_token,
            )

    def _complete_generation(
        self,
        *,
        inbound_message_id: int,
        owner_token: str,
        reply_body: str,
        delivery_state: DeliveryState,
        handoff_reason: HandoffReason | None,
        appointment_intake: AppointmentIntakeUpdate | None,
        now: datetime | None,
        lock_timeout: float | None,
    ) -> bool:
        with self._connect(lock_timeout) as connection:
            connection.execute("BEGIN IMMEDIATE")
            current_time = self._utc_time(now)
            timestamp = current_time.isoformat()
            inbound = connection.execute(
                """
                SELECT
                    inbound.conversation_id,
                    inbound.provider,
                    inbound.recipient_address,
                    conversation.customer_address
                FROM messages AS inbound
                JOIN conversations AS conversation ON conversation.id = inbound.conversation_id
                WHERE inbound.id = ? AND inbound.direction = 'inbound'
                """,
                (inbound_message_id,),
            ).fetchone()
            if inbound is None:
                return False
            processing = connection.execute(
                """
                SELECT state, owner_token, lease_expires_at, automation_revision
                FROM message_processing
                WHERE inbound_message_id = ?
                """,
                (inbound_message_id,),
            ).fetchone()
            if (
                processing is None
                or processing[0] != GenerationState.PROCESSING
                or processing[1] != owner_token
                or processing[2] is None
                or datetime.fromisoformat(str(processing[2])) <= current_time
            ):
                return False

            if not channel_allows_automation(connection, str(inbound[1]), str(inbound[2])):
                return False
            conversation_id = int(inbound[0])
            control = connection.execute(
                "SELECT paused, revision FROM conversation_automation_controls "
                "WHERE conversation_id = ?",
                (conversation_id,),
            ).fetchone()
            if (control is not None and control[0]) or processing[3] != (
                0 if control is None else control[1]
            ):
                return False
            if connection.execute(
                "SELECT 1 FROM conversation_handoffs WHERE conversation_id = ? AND active = 1",
                (conversation_id,),
            ).fetchone():
                return False
            handoff_token = uuid4().hex if handoff_reason is not None else None
            if appointment_intake is not None:
                existing = connection.execute(
                    "SELECT episode_token, last_inbound_message_id FROM appointment_intakes "
                    "WHERE conversation_id = ?",
                    (conversation_id,),
                ).fetchone()
                expected = (
                    appointment_intake.expected_episode_token,
                    appointment_intake.expected_last_inbound_message_id,
                )
                if (None if existing is None else tuple(existing)) != (
                    None if expected == (None, None) else expected
                ):
                    return False
                connection.execute(
                    """
                    INSERT INTO appointment_intakes (
                        conversation_id, episode_token, state, desired_service, preferred_time,
                        professional_preference, clarification_count, awaiting_field,
                        last_inbound_message_id, handoff_token, updated_at,
                        preferred_day, request_kind, recovery_offered
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(conversation_id) DO UPDATE SET
                        episode_token = excluded.episode_token, state = excluded.state,
                        desired_service = excluded.desired_service,
                        preferred_time = excluded.preferred_time,
                        professional_preference = excluded.professional_preference,
                        clarification_count = excluded.clarification_count,
                        awaiting_field = excluded.awaiting_field,
                        last_inbound_message_id = excluded.last_inbound_message_id,
                        handoff_token = excluded.handoff_token, updated_at = excluded.updated_at,
                        preferred_day = excluded.preferred_day,
                        request_kind = excluded.request_kind,
                        recovery_offered = excluded.recovery_offered
                    """,
                    (
                        conversation_id,
                        appointment_intake.episode_token,
                        "handoff" if handoff_token is not None else "collecting",
                        appointment_intake.desired_service,
                        appointment_intake.preferred_time,
                        appointment_intake.professional_preference,
                        appointment_intake.clarification_count,
                        None if handoff_token is not None else appointment_intake.awaiting_field,
                        inbound_message_id,
                        handoff_token,
                        timestamp,
                        appointment_intake.preferred_day,
                        appointment_intake.request_kind,
                        int(appointment_intake.recovery_offered),
                    ),
                )
            outbound_message_id = int(
                connection.execute(
                    """
                INSERT INTO messages (
                    conversation_id, provider, provider_message_id,
                    direction, body, created_at, in_reply_to_message_id
                ) VALUES (?, ?, NULL, 'outbound', ?, ?, ?)
                RETURNING id
                """,
                    (conversation_id, str(inbound[1]), reply_body, timestamp, inbound_message_id),
                ).fetchone()[0]
            )
            self._insert_delivery(
                connection,
                outbound_message_id=outbound_message_id,
                provider=str(inbound[1]),
                provider_channel_id=str(inbound[2]),
                recipient_address=str(inbound[3]),
                delivery_state=delivery_state,
                timestamp=timestamp,
                handoff_token=handoff_token,
            )
            updated = connection.execute(
                """
                UPDATE message_processing
                SET state = 'completed',
                    owner_token = NULL,
                    lease_expires_at = NULL,
                    updated_at = ?
                WHERE inbound_message_id = ?
                  AND state = 'processing'
                  AND owner_token = ?
                  AND lease_expires_at > ?
                """,
                (timestamp, inbound_message_id, owner_token, timestamp),
            ).rowcount
            if updated != 1:
                raise sqlite3.IntegrityError("Generation ownership changed during completion")
            connection.execute(
                "UPDATE conversations SET updated_at = ? WHERE id = ?",
                (timestamp, conversation_id),
            )
            if handoff_token is not None:
                connection.execute(
                    "UPDATE appointment_intakes SET state = 'handoff', awaiting_field = NULL, "
                    "handoff_token = ?, last_inbound_message_id = ?, updated_at = ? "
                    "WHERE conversation_id = ? AND state = 'collecting'",
                    (handoff_token, inbound_message_id, timestamp, conversation_id),
                )
                connection.execute(
                    """
                    INSERT INTO conversation_handoffs (
                        conversation_id, active, owner_token, reason_code, activated_at, released_at
                    ) VALUES (?, 1, ?, ?, ?, NULL)
                    ON CONFLICT(conversation_id) DO UPDATE SET active = 1,
                        owner_token = excluded.owner_token, reason_code = excluded.reason_code,
                        activated_at = excluded.activated_at, released_at = NULL
                    """,
                    (conversation_id, handoff_token, handoff_reason, timestamp),
                )
                self._cancel_unsent_deliveries(
                    connection, conversation_id, timestamp, except_handoff_token=handoff_token
                )
                connection.execute(
                    """
                    UPDATE message_processing SET state = 'suppressed', updated_at = ?
                    WHERE state = 'retryable' AND attempt_count = 0
                      AND inbound_message_id IN (
                        SELECT id FROM messages WHERE conversation_id = ? AND direction = 'inbound'
                      )
                    """,
                    (timestamp, conversation_id),
                )
        return True

    @staticmethod
    def _insert_delivery(
        connection: sqlite3.Connection,
        *,
        outbound_message_id: int,
        provider: str,
        provider_channel_id: str,
        recipient_address: str,
        delivery_state: DeliveryState,
        timestamp: str,
        handoff_token: str | None = None,
    ) -> int:
        if delivery_state not in {
            DeliveryState.PENDING,
            DeliveryState.UNKNOWN,
            DeliveryState.ACCEPTED_LEGACY,
        }:
            raise ValueError("Invalid initial Outbound Delivery state")
        next_attempt_at = timestamp if delivery_state is DeliveryState.PENDING else None
        safe_error_code = "legacy_unverified" if delivery_state is DeliveryState.UNKNOWN else None
        accepted_at = timestamp if delivery_state is DeliveryState.ACCEPTED_LEGACY else None
        submission_key = str(uuid4()) if provider in {"telnyx", "ycloud"} else None
        fingerprint = None
        if provider == "telnyx":
            body = connection.execute(
                "SELECT body FROM messages WHERE id=?", (outbound_message_id,)
            ).fetchone()[0]
            fingerprint = payload_fingerprint(
                OutboundMessage(provider_channel_id, recipient_address, body)
            )
        return int(
            connection.execute(
                """
                INSERT INTO outbound_deliveries (
                    outbound_message_id,
                    provider,
                    provider_channel_id,
                    recipient_address,
                    state,
                    owner_token,
                    lease_expires_at,
                    attempt_count,
                    next_attempt_at,
                    provider_message_id,
                    safe_error_code,
                    accepted_at,
                    created_at,
                    updated_at, handoff_token, submission_key, payload_fingerprint
                ) VALUES (?, ?, ?, ?, ?, NULL, NULL, 0, ?, NULL, ?, ?, ?, ?, ?, ?, ?)
                RETURNING id
                """,
                (
                    outbound_message_id,
                    provider,
                    provider_channel_id,
                    recipient_address,
                    delivery_state,
                    next_attempt_at,
                    safe_error_code,
                    accepted_at,
                    timestamp,
                    timestamp,
                    handoff_token,
                    submission_key,
                    fingerprint,
                ),
            ).fetchone()[0]
        )

    @staticmethod
    def _expire_ambiguous_delivery_claims(
        connection: sqlite3.Connection,
        timestamp: str,
    ) -> None:
        connection.execute(
            """
            UPDATE delivery_attempts
            SET outcome = 'unknown',
                safe_error_code = 'sending_lease_expired',
                completed_at = ?
            WHERE outcome = 'started'
              AND EXISTS (
                  SELECT 1
                  FROM outbound_deliveries AS delivery
                  WHERE delivery.id = delivery_attempts.outbound_delivery_id
                    AND delivery.state = 'sending'
                    AND delivery.lease_expires_at <= ?
                    AND delivery.owner_token = delivery_attempts.owner_token
                    AND delivery.attempt_count = delivery_attempts.attempt_number
              )
            """,
            (timestamp, timestamp),
        )
        connection.execute(
            """
            UPDATE outbound_deliveries
            SET state = 'unknown',
                owner_token = NULL,
                lease_expires_at = NULL,
                next_attempt_at = NULL,
                safe_error_code = 'sending_lease_expired',
                updated_at = ?
            WHERE state = 'sending'
              AND lease_expires_at <= ?
            """,
            (timestamp, timestamp),
        )

    @staticmethod
    def _delivery_select() -> str:
        return """
            SELECT
                delivery.id,
                delivery.outbound_message_id,
                outbound.in_reply_to_message_id,
                delivery.provider,
                delivery.provider_channel_id,
                delivery.recipient_address,
                outbound.body,
                delivery.state,
                delivery.attempt_count,
                delivery.owner_token,
                delivery.lease_expires_at,
                delivery.next_attempt_at,
                delivery.provider_message_id,
                delivery.safe_error_code,
                delivery.accepted_at,
                delivery.created_at,
                delivery.updated_at, delivery.handoff_token,
                delivery.submission_key, delivery.first_submission_at
            FROM outbound_deliveries AS delivery
            JOIN messages AS outbound ON outbound.id = delivery.outbound_message_id
        """

    @staticmethod
    def _delivery_record(row: sqlite3.Row | tuple[object, ...]) -> OutboundDeliveryRecord:
        return OutboundDeliveryRecord(
            delivery_id=int(row[0]),
            outbound_message_id=int(row[1]),
            inbound_message_id=int(row[2]),
            provider=str(row[3]),
            provider_channel_id=str(row[4]),
            recipient_address=str(row[5]),
            body=str(row[6]),
            state=DeliveryState(str(row[7])),
            attempt_count=int(row[8]),
            owner_token=None if row[9] is None else str(row[9]),
            lease_expires_at=(None if row[10] is None else datetime.fromisoformat(str(row[10]))),
            next_attempt_at=(None if row[11] is None else datetime.fromisoformat(str(row[11]))),
            provider_message_id=None if row[12] is None else str(row[12]),
            safe_error_code=None if row[13] is None else str(row[13]),
            accepted_at=None if row[14] is None else datetime.fromisoformat(str(row[14])),
            created_at=datetime.fromisoformat(str(row[15])),
            updated_at=datetime.fromisoformat(str(row[16])),
            handoff_token=None if row[17] is None else str(row[17]),
            submission_key=None if row[18] is None else str(row[18]),
            first_submission_at=None if row[19] is None else datetime.fromisoformat(str(row[19])),
        )

    def _claim_exhausted_finalization(
        self,
        *,
        inbound_message_id: int,
        now: datetime | None,
        lock_timeout: float | None,
    ) -> GenerationClaimResult:
        with self._connect(lock_timeout) as connection:
            connection.execute("BEGIN IMMEDIATE")
            current_time = self._utc_time(now)
            timestamp = current_time.isoformat()
            current = self._generation_result(
                connection,
                inbound_message_id,
                acquired=False,
            )
            if current.state in {GenerationState.COMPLETED, GenerationState.SUPPRESSED}:
                return current
            if current.attempt_count < self._maximum_generation_attempts:
                return current
            if (
                current.state is GenerationState.PROCESSING
                and current.lease_expires_at is not None
                and current.lease_expires_at > current_time
            ):
                return current

            owner_token = uuid4().hex
            lease_expires_at = current_time + self._generation_lease
            updated = connection.execute(
                """
                UPDATE message_processing
                SET state = 'processing',
                    automation_revision = COALESCE((
                        SELECT control.revision FROM conversation_automation_controls AS control
                        JOIN messages ON messages.conversation_id = control.conversation_id
                        WHERE messages.id = message_processing.inbound_message_id
                    ), 0),
                    owner_token = ?,
                    lease_expires_at = ?,
                    updated_at = ?
                WHERE inbound_message_id = ?
                  AND attempt_count = 2
                  AND (
                    (state = 'retryable' AND owner_token IS NULL AND lease_expires_at IS NULL)
                    OR
                    (state = 'processing' AND lease_expires_at <= ?)
                  )
                  AND NOT EXISTS (
                      SELECT 1
                      FROM messages AS current_message
                      JOIN messages AS predecessor
                        ON predecessor.conversation_id = current_message.conversation_id
                       AND predecessor.direction = 'inbound'
                       AND predecessor.id < current_message.id
                      JOIN message_processing AS predecessor_processing
                        ON predecessor_processing.inbound_message_id = predecessor.id
                      LEFT JOIN messages AS predecessor_reply
                        ON predecessor_reply.in_reply_to_message_id = predecessor.id
                       AND predecessor_reply.direction = 'outbound'
                      LEFT JOIN outbound_deliveries AS predecessor_delivery
                        ON predecessor_delivery.outbound_message_id = predecessor_reply.id
                      WHERE current_message.id = message_processing.inbound_message_id
                        AND (
                            predecessor_processing.state NOT IN ('completed', 'suppressed')
                            OR (
                                predecessor_processing.state = 'completed'
                                AND (
                                    predecessor_delivery.id IS NULL
                                    OR predecessor_delivery.status_conflict = 1
                                    OR predecessor_delivery.state NOT IN (
                                        'accepted', 'sent', 'delivered', 'read',
                                        'accepted_legacy', 'cancelled'
                                    )
                                )
                            )
                        )
                  )
                """,
                (
                    owner_token,
                    lease_expires_at.isoformat(),
                    timestamp,
                    inbound_message_id,
                    timestamp,
                ),
            ).rowcount
            if updated != 1:
                return self._generation_result(
                    connection,
                    inbound_message_id,
                    acquired=False,
                    blocked_by_predecessor=True,
                )
            return self._generation_result(
                connection,
                inbound_message_id,
                acquired=True,
                acquired_owner_token=owner_token,
            )

    def _get_or_create_inbound(
        self,
        connection: sqlite3.Connection,
        message: InboundMessage,
        timestamp: str,
    ) -> int:
        control = connection.execute(
            "SELECT control.channel_id FROM conversation_automation_controls AS control "
            "JOIN conversations ON conversations.id = control.conversation_id "
            "WHERE conversations.provider = ? AND conversations.customer_address = ?",
            (message.provider, message.customer_address),
        ).fetchone()
        if control is not None and control[0] != message.recipient_address:
            raise sqlite3.IntegrityError("Controlled Conversation channel mismatch")
        existing = connection.execute(
            """
            SELECT id
            FROM messages
            WHERE provider = ?
              AND provider_message_id = ?
              AND direction = 'inbound'
            """,
            (message.provider, message.provider_message_id),
        ).fetchone()
        if existing is not None:
            return int(existing[0])

        connection.execute(
            """
            INSERT INTO conversations (
                provider, customer_address, created_at, updated_at
            ) VALUES (?, ?, ?, ?)
            ON CONFLICT(provider, customer_address)
            DO NOTHING
            """,
            (message.provider, message.customer_address, timestamp, timestamp),
        )
        conversation_id = int(
            connection.execute(
                """
                SELECT id FROM conversations
                WHERE provider = ? AND customer_address = ?
                """,
                (message.provider, message.customer_address),
            ).fetchone()[0]
        )
        inbound_message_id = int(
            connection.execute(
                """
                INSERT INTO messages (
                    conversation_id, provider, provider_message_id, recipient_address,
                    direction, body, created_at
                ) VALUES (?, ?, ?, ?, 'inbound', ?, ?)
                RETURNING id
                """,
                (
                    conversation_id,
                    message.provider,
                    message.provider_message_id,
                    message.recipient_address,
                    message.body,
                    timestamp,
                ),
            ).fetchone()[0]
        )
        connection.execute(
            "UPDATE conversations SET updated_at = ? WHERE id = ?",
            (timestamp, conversation_id),
        )
        apply_pending_human_pauses(
            connection,
            timestamp=timestamp,
            provider=message.provider,
            customer_address=message.customer_address,
        )
        cutoff = connection.execute(
            "SELECT resumed_at FROM conversation_automation_controls WHERE conversation_id=?",
            (conversation_id,),
        ).fetchone()
        if cutoff is not None and cutoff[0] is not None:
            metadata = getattr(message, "metadata", None)
            source = None if metadata is None else metadata.message_occurred_at
            if not (
                source is not None
                and datetime.fromisoformat(cutoff[0]) < source
                and validated_event_time(
                    source,
                    metadata.occurred_at,
                    datetime.fromisoformat(timestamp),
                    envelope_clock_skew=self.inbound_event_clock_skew,
                )
                is not None
            ):
                connection.execute(
                    "UPDATE message_processing SET state='suppressed', owner_token=NULL, "
                    "lease_expires_at=NULL WHERE inbound_message_id=? AND state='retryable'",
                    (inbound_message_id,),
                )
        return inbound_message_id

    def _generation_result(
        self,
        connection: sqlite3.Connection,
        inbound_message_id: int,
        *,
        acquired: bool,
        acquired_owner_token: str | None = None,
        blocked_by_predecessor: bool = False,
    ) -> GenerationClaimResult:
        row = connection.execute(
            """
            SELECT
                processing.state,
                processing.attempt_count,
                processing.lease_expires_at,
                outbound.body,
                inbound.body
            FROM message_processing AS processing
            JOIN messages AS inbound
              ON inbound.id = processing.inbound_message_id
            LEFT JOIN messages AS outbound
              ON outbound.in_reply_to_message_id = processing.inbound_message_id
             AND outbound.direction = 'outbound'
            WHERE processing.inbound_message_id = ?
            """,
            (inbound_message_id,),
        ).fetchone()
        if row is None:
            raise sqlite3.IntegrityError("Inbound Message has no processing lifecycle")
        lease_expires_at = None if row[2] is None else datetime.fromisoformat(str(row[2]))
        return GenerationClaimResult(
            acquired=acquired,
            inbound_message_id=inbound_message_id,
            state=GenerationState(str(row[0])),
            attempt_count=int(row[1]),
            owner_token=acquired_owner_token if acquired else None,
            lease_expires_at=lease_expires_at,
            reply_body=None if row[3] is None else str(row[3]),
            inbound_body=str(row[4]),
            blocked_by_predecessor=blocked_by_predecessor,
        )

    @staticmethod
    def _utc_time(value: datetime | None) -> datetime:
        resolved = value or datetime.now(UTC)
        if resolved.utcoffset() is None:
            raise ValueError("Generation time must include a timezone")
        return resolved.astimezone(UTC)

    def get_history(
        self,
        *,
        provider: str,
        customer_address: str,
    ) -> list[MessageRecord]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT messages.direction, messages.body
                FROM messages
                JOIN conversations ON conversations.id = messages.conversation_id
                WHERE conversations.provider = ?
                  AND conversations.customer_address = ?
                ORDER BY messages.id
                """,
                (provider, customer_address),
            ).fetchall()
        return [MessageRecord(direction=row[0], body=row[1]) for row in rows]

    def load_recent_context_history(
        self,
        *,
        inbound_message_id: int,
        maximum_age: timedelta,
        maximum_messages: int,
        lock_timeout: float | None = None,
        after_inbound: int = 0,
    ) -> RecentContextHistory:
        """Return bounded canonical prior turns in logical Conversation order."""
        if maximum_age <= timedelta():
            raise ValueError("Conversation context age must be positive")
        if maximum_messages < 1:
            raise ValueError("Conversation context Message limit must be positive")
        try:
            with self._connect(lock_timeout) as connection:
                current = connection.execute(
                    """
                    SELECT conversation_id, created_at
                    FROM messages
                    WHERE id = ? AND direction = 'inbound'
                    """,
                    (inbound_message_id,),
                ).fetchone()
                if current is None:
                    raise sqlite3.IntegrityError("Current inbound Message is unavailable")
                cutoff = datetime.fromisoformat(str(current[1])) - maximum_age
                rows = connection.execute(
                    """
                    SELECT candidate.direction,
                        CASE WHEN audio.state='transcribed'
                             THEN '[Áudio transcrito] ' || audio.transcript
                             ELSE candidate.body END, candidate.created_at,
                        CASE WHEN candidate.direction='inbound' THEN candidate.id
                             ELSE COALESCE((
                                 SELECT MAX(b.member_id) FROM waha_message_batches b
                                 WHERE b.leader_id=candidate.in_reply_to_message_id AND ?=1
                             ),candidate.in_reply_to_message_id) END AS turn_id,
                        CASE candidate.direction WHEN 'outbound' THEN 1 ELSE 0 END
                    FROM messages AS candidate
                    LEFT JOIN ycloud_audio_jobs AS audio ON audio.inbound_message_id=candidate.id
                    WHERE candidate.conversation_id = ?
                      AND candidate.created_at >= ?
                      AND (
                            (candidate.direction = 'inbound' AND candidate.id < ?)
                         OR (candidate.direction = 'outbound'
                             AND candidate.in_reply_to_message_id < ?)
                      )
                      AND (
                            candidate.direction = 'inbound'
                         OR EXISTS (
                                SELECT 1
                                FROM outbound_deliveries AS delivery
                                WHERE delivery.outbound_message_id = candidate.id
                                  AND delivery.state IN (
                                      'accepted', 'sent', 'delivered', 'read',
                                      'accepted_legacy'
                                  )
                            )
                      )
                    ORDER BY turn_id DESC,
                        CASE candidate.direction WHEN 'outbound' THEN 1 ELSE 0 END DESC
                    LIMIT ?
                    """,
                    (
                        int(getattr(self, "commercial", False) is True),
                        int(current[0]),
                        cutoff.isoformat(),
                        inbound_message_id,
                        inbound_message_id,
                        maximum_messages + 1,
                    ),
                ).fetchall()
                if segments := getattr(self, "accepted_segments", None):
                    rows.extend(
                        ("outbound", body, at, inbound, 1)
                        for at, body, _, inbound in segments(
                            connection, int(current[0]), before=inbound_message_id,
                            cutoff=cutoff.isoformat(), limit=maximum_messages + 1,
                        )
                    )
                older_message_exists = connection.execute(
                    """
                    SELECT EXISTS(
                        SELECT 1
                        FROM messages AS candidate
                        WHERE candidate.conversation_id = ?
                          AND candidate.created_at < ?
                          AND (
                                (candidate.direction = 'inbound' AND candidate.id < ?)
                             OR (candidate.direction = 'outbound'
                                 AND candidate.in_reply_to_message_id < ?)
                          )
                          AND (
                                candidate.direction = 'inbound'
                             OR EXISTS (
                                    SELECT 1
                                    FROM outbound_deliveries AS delivery
                                    WHERE delivery.outbound_message_id = candidate.id
                                      AND delivery.state IN (
                                          'accepted', 'sent', 'delivered', 'read',
                                          'accepted_legacy'
                                      )
                                )
                          )
                    )
                    """,
                    (
                        int(current[0]),
                        cutoff.isoformat(),
                        inbound_message_id,
                        inbound_message_id,
                    ),
                ).fetchone()
                human_rows = connection.execute(
                    "SELECT 'outbound',h.body,h.received_at,COALESCE(("
                    "SELECT MAX(m.id) FROM messages m WHERE m.conversation_id=h.conversation_id "
                    "AND m.direction='inbound' AND m.created_at<=h.received_at),0),2 "
                    "FROM human_message_context h WHERE h.conversation_id=? "
                    "AND h.received_at>=? AND h.received_at<? AND h.occurred_at<=? "
                    "AND NOT EXISTS (SELECT 1 FROM outbound_deliveries d "
                    "WHERE d.provider=h.provider AND d.provider_channel_id=h.channel_id "
                    "AND d.provider_message_id=h.provider_message_id) "
                    "ORDER BY h.received_at DESC,h.id DESC LIMIT ?",
                    (
                        int(current[0]),
                        cutoff.isoformat(),
                        current[1],
                        current[1],
                        maximum_messages + 1,
                    ),
                ).fetchall()
                human_older = connection.execute(
                    "SELECT EXISTS(SELECT 1 FROM human_message_context "
                    "WHERE conversation_id=? AND received_at<?)",
                    (int(current[0]), cutoff.isoformat()),
                ).fetchone()[0]
        except (sqlite3.Error, ValueError) as error:
            raise PersistenceUnavailable(
                "Conversation context persistence is unavailable"
            ) from error
        rows = sorted([*rows, *human_rows], key=lambda r: (r[3], r[4], r[2]), reverse=True)
        # The ordering key binds replies, additional accepted segments and operator
        # messages to the source inbound. Keep the journal separate from recall.
        if after_inbound:
            rows = [row for row in rows if row[3] > after_inbound]
        has_omitted_messages = (
            bool(after_inbound)
            or len(rows) > maximum_messages
            or bool(older_message_exists[0])
            or bool(human_older)
        )
        history: list[MessageRecord] = []
        try:
            for direction, body, created_at, _, position in reversed(rows[:maximum_messages]):
                timestamp = datetime.fromisoformat(str(created_at))
                if timestamp.utcoffset() is None:
                    raise ValueError("Stored timestamp has no timezone")
                if position == 2:
                    body = "[Mensagem da equipe pelo WhatsApp] " + body
                history.append(
                    MessageRecord(
                        direction=str(direction),
                        body=str(body),
                        source="human" if position == 2 else None,
                    )
                )
        except ValueError as error:
            raise PersistenceUnavailable(
                "Conversation context has an invalid Message timestamp"
            ) from error
        return RecentContextHistory(
            records=tuple(history),
            has_omitted_messages=has_omitted_messages,
        )

    @contextmanager
    def _connect(
        self,
        timeout_seconds: float | None = None,
    ) -> Iterator[sqlite3.Connection]:
        require_file_backed_database(self._database_path)
        timeout = (
            self._busy_timeout_seconds
            if timeout_seconds is None
            else min(self._busy_timeout_seconds, max(0.0, timeout_seconds))
        )
        connection = sqlite3.connect(self._database_path, timeout=timeout)
        try:
            configure_sqlite_connection(
                connection,
                busy_timeout_seconds=timeout,
                set_journal_mode=False,
            )
        except Exception:
            connection.close()
            raise
        try:
            with connection:
                yield connection
        finally:
            connection.close()
