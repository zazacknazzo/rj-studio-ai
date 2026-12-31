"""Isolated channels. No public operator routes."""

import json
import os
import re
from collections import Counter
from contextlib import AsyncExitStack, ExitStack, asynccontextmanager, nullcontext
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Literal

import anyio
import httpx
import psycopg
from fastapi import FastAPI, Request, Response
from pydantic import Field

from rj_studio_ai.domain import InboundMessageReceived
from rj_studio_ai.generation import GenerationFailure
from rj_studio_ai.livia_local.companies import private_file
from rj_studio_ai.persistence import PersistenceUnavailable
from rj_studio_ai.providers.base import (
    InvalidWebhookPayload,
    InvalidWebhookSignature,
    ProviderWebhookRequest,
)
from rj_studio_ai.providers.waha import _unique_object, is_waha_opt_out
from rj_studio_ai.providers.ycloud import YCloudAdapter
from rj_studio_ai.ycloud_live import YCloudSettings, create_ycloud_app

from . import owner_session, pilot
from .cluster import dsn_for, provision_db
from .store import PgStore
from .studio import Published, budget, integrations
from .ycloud import migrate_channel


class MigrationRequired(ValueError):
    pass


class ChannelSettings(YCloudSettings):
    linked_owner_only: bool = Field(default=False, strict=True)
    owner_persona: str | None = Field(default=None, pattern=r"^[a-f0-9]{32}$")
    v2_manager: str | None = Field(default=None, pattern=r"^[a-z0-9._+-]+@[a-z0-9.-]+\.[a-z]{2,}$")
    v2_zone: str = "America/Sao_Paulo"
    v2_schedule: Literal["external", "internal"] = "external"
    v2_reply: Literal["legacy", "free"] = "legacy"
    v2_plan_output_tokens: int = Field(default=1024, ge=1024, le=2048, strict=True)
    openai_reasoning_effort: Literal["low"] = "low"
    # An upgraded audience uses a new revision over the original financial ledger.
    ledger_owner: str | None = Field(default=None, repr=False, exclude=True)
    audience_epoch: int = Field(default=0, strict=True, ge=0, le=2147483647)
    general_inbound: bool = Field(default=False, strict=True)
    supervised_pilot: bool = Field(default=False, strict=True)
    llm_input_token_budget: int = Field(default=32768, ge=1, le=128000)
    conversation_context_history_token_budget: int = Field(default=10000, ge=1)
    conversation_context_maximum_messages: int = Field(default=60, ge=1, le=500)
    # Accepted for reading existing installation files. Never selects another renderer.
    allow_native_replies: bool = Field(default=False, strict=True)
    installation_id: str | None = Field(default=None, pattern=r"^[a-f0-9]{32}$")
    monthly_brl: int | None = Field(default=None, strict=True, ge=1, le=50)
    recover_authorized: bool = Field(default=False, strict=True)
    free_service_verified: bool = Field(default=False, strict=True)

    @classmethod
    def settings_customise_sources(cls, settings_cls, init_settings, **kwargs):
        # The host environment and dotfiles can belong to a different company.
        return (init_settings,)


class CompanyGate:
    """A pause or plan change invalidates the entire private authorization window."""

    def __init__(self, store, key, *, private_test=False, restricted=False, maintenance=False):
        self.team_freeze = None
        self.maintenance = maintenance
        self.private_test = private_test
        self.restricted = restricted
        self.stopped = False
        if (
            not isinstance(store, PgStore)
            or not isinstance(store.profile, Published)
            or store.profile.store is not store
            or store.channel != "simulation-" + key
        ):
            raise ValueError("company_profile_mismatch")
        self.store = store
        self.lock = store.journal.lock
        self.profile = store.profile
        with self.lock:
            self.revision = store.revision
            self.plan = integrations(store)
            self.binding = (key, store._db.info.dbname, self.revision, self.plan["revision"])
            if not self.permitted():
                raise ValueError("company_not_enabled")

    def permitted(self, *, audio=False):
        with self.lock:
            return bool(
                not self.stopped
                and not (
                    self.team_freeze
                    and (self.team_freeze.exists() or self.team_freeze.is_symlink())
                )
                and (self.store.running or self.maintenance)
                and self.store.profile is self.profile
                and not self.store.paused
                and not self.store.pause_file.exists()
                and self.store.revision == self.revision
                and self.store.channel == "simulation-" + self.binding[0]
                and self.plan["model"]
                and self.plan["whatsapp"]
                and (not audio or self.plan["audio"])
                and integrations(self.store) == self.plan
            )

    def guard_model(self, generator, journal, settings, *, channel=None):
        # Hold only the company lock at the final model I/O boundary. Budget and
        # witness calls keep their own order and never run inside this lock.
        class Guarded:
            def is_configured(inner):
                return generator.is_configured()

            def infer(inner, wire, remaining_budget):
                # Channel before company, as in the turn fence. Release both
                # before waiting on the personal provider.
                lock = journal.lock if owner_session.personal(settings) else nullcontext()
                with lock, self.lock:
                    if not self.permitted() or self.private_test:
                        raise GenerationFailure("channel_disabled")
                    if owner_session.personal(settings):
                        if channel is None or not owner_session.current(channel):
                            raise GenerationFailure("channel_disabled")
                    elif (
                        pilot.draft_authority.get() is None
                        and getattr(settings, "v2_reply", None) != "free"
                    ):
                        return generator.infer(wire, remaining_budget)
                # Accept a correction or opt-out while waiting for inference.
                # Recheck ownership, revision and eligibility after every call.
                return generator.infer(wire, remaining_budget)

            def generate(inner, *args, **kwargs):
                with self.lock:
                    if not self.permitted():
                        raise GenerationFailure("channel_disabled")
                    if self.private_test and (
                        journal.calls > 2
                        or journal.reserved_microusd > 500000
                        or not settings.ycloud_authorized_at
                        <= datetime.now(UTC)
                        < settings.ycloud_authorized_until
                    ):
                        self.stopped = True
                        raise GenerationFailure("private_test_budget")
                    try:
                        return generator.generate(*args, **kwargs)
                    except Exception:
                        if self.private_test:
                            self.stopped = True
                        raise

        return Guarded()


def require_gate(profile, gate):
    if (
        type(gate) is not CompanyGate
        or gate.profile is not profile
        or profile.store is not gate.store
        or not gate.permitted()
    ):
        raise ValueError("pilot_company_gate_required")


def _settings(folder):
    if folder.is_symlink() or folder.stat().st_mode & 0o077 or folder.stat().st_uid != os.getuid():
        raise PermissionError("private_channel_directory_required")
    path = folder / "channel.json"
    private_file(path)
    if path.stat().st_mode & 0o077:
        raise PermissionError("private_channel_file_required")
    try:
        values = json.loads(path.read_bytes(), object_pairs_hook=_unique_object)
        if not isinstance(values, dict) or any(
            key.startswith("_") or key not in ChannelSettings.model_fields for key in values
        ):
            raise ValueError()
        if values.get("openai_model", "gpt-6-luna") != "gpt-6-luna":
            raise MigrationRequired("luna_policy_migration_required")
        s = ChannelSettings(
            _env_file=None,
            ycloud_state=folder / "state",
            ycloud_provider_root=folder / "provider",
            **values,
        )
        return s
    except MigrationRequired:
        raise
    except (TypeError, ValueError, UnicodeError):
        raise ValueError("invalid_private_channel") from None


def _valid(s):
    from . import interpret

    if getattr(s, "v2_reply", "legacy") == "free" and (
        not s.v2_manager
        or s.v2_schedule != "internal"
        or s.owner_persona
        or not pilot.supervised(s)
        or s.llm_input_token_budget < 32768
        or s.openai_max_output_tokens < 1024
        or interpret.mode() != "contextual"
    ):
        return False
    if owner_session.personal(s) and not owner_session.configured(s):
        return False
    if getattr(s, "v2_manager", None) and (
        not s.installation_id or s.ycloud_operation_mode != "continuous"
    ):
        return False
    if s.ycloud_operation_mode == "continuous" and (
        s.monthly_brl is None or (not s.free_service_verified and not s.installation_id)
    ):
        return False
    if s.ycloud_authorized_at.utcoffset() is None or s.ycloud_authorized_until.utcoffset() is None:
        return False
    if (
        not timedelta(0)
        < s.ycloud_authorized_until - s.ycloud_authorized_at
        <= timedelta(minutes=30)
    ):
        return False
    return all(
        (
            s.ycloud_api_key,
            len(s.waha_operator_token) >= 32,
            len(s.waha_journal_key) >= 32,
            s.ycloud_webhook_secret,
            s.ycloud_phone,
            s.ycloud_waba_id,
            pilot.valid(s),
            s.ycloud_phone not in s.ycloud_participants,
            s.ycloud_authorized_at.utcoffset() is not None,
            s.ycloud_authorized_until.utcoffset() is not None,
            s.openai_api_key,
            s.ycloud_witness_runtime_key,
            s.ycloud_witness_operator_key,
            s.ycloud_witness_url.startswith("https://"),
        )
    )


def admitted(state, sent, customer=None):
    now = datetime.now(UTC)
    s = state.store.settings
    if s.ycloud_operation_mode == "private":
        return s.ycloud_authorized_at <= sent <= now < s.ycloud_authorized_until
    with state.journal.lock:
        state.journal.refresh()
        if owner_session.personal(s):
            return owner_session.admit(state.store, sent, customer)
        cutoff = state.journal.admission_after
        if (
            not cutoff
            or not cutoff < sent <= now
            or now - sent > timedelta(minutes=5)
            or state.journal.audience_authorization
            or state.journal.audio_authorization
        ):
            return False
        # An in-flight draft never blocks its customer's own correction or PARE.
        # The outstanding durable reservation still excludes other model calls.
        drafting = False
        if customer and state.journal.unresolved and pilot.supervised(s):
            item = state.journal.model_reservations.get(state.journal._last_model_identity, {})
            drafting = getattr(state.store, "drafting", {}).get(item.get("identity")) == customer
            if not drafting and getattr(s, "v2_reply", None) == "free":
                from rj_studio_ai.ycloud_policy import logical_identity

                # Only the owner of the outstanding turn can interrupt it.
                # Admission persists the new input, never a second paid request.
                with state.store._connect() as db:
                    turns = db.execute(
                        "SELECT m.provider_message_id FROM messages m "
                        "JOIN conversations c ON c.id=m.conversation_id "
                        "JOIN message_processing p ON p.inbound_message_id=m.id "
                        "WHERE m.provider='ycloud' AND m.direction='inbound' "
                        "AND c.customer_address=? AND m.recipient_address=? "
                        "AND p.state='processing' AND p.lease_expires_at>?",
                        (customer, s.ycloud_phone, now.isoformat()),
                    ).fetchall()
                drafting = any(logical_identity(mid) == item.get("identity") for (mid,) in turns)
        if s.installation_id and (
            drafting
            or state.journal.paused
            or state.journal.manual_only
            or (state.journal.unresolved and not pilot.supervised(s))
        ):
            # Store new input during a single-participant reservation too. Paid work
            # remains gated. Under manual control the store suppresses it atomically.
            from .recovery import installation_matches

            return not state.journal.policy_revoked and installation_matches(state.store)
        return bool(
            state.store.active() and (state.journal.monthly_budget_status() or {}).get("available")
        )


def create_gateway(root: Path, stores: dict, *, maintenance=False, provision=True):
    """Build after the local stores start. Only provision explicitly configured channels."""
    if root.is_symlink() or root.stat().st_mode & 0o077 or root.stat().st_uid != os.getuid():
        raise PermissionError("private_gateway_directory_required")
    channels, validators, status = {}, {}, {}
    candidates = {}
    identities = Counter()
    for key, store in stores.items():
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", key):
            raise ValueError("invalid_company")
        folder = root / key
        if not (folder / "channel.json").exists():
            status[key] = "unconfigured"
            continue
        # A malformed file or an unavailable V2 channel must never downgrade
        # an operator to the unscoped legacy console.
        store.requires_desk = True
        try:
            settings = _settings(folder)
        except MigrationRequired:
            status[key] = "Migração para Luna necessária"
            continue
        except (ValueError, OSError):
            status[key] = "invalid"
            continue
        store.requires_desk = bool(settings.v2_manager)
        if store.requires_desk:
            marker = store.pause_file.with_name("v2-required")
            if not marker.exists() and not marker.is_symlink():
                marker.touch(mode=0o600, exist_ok=False)
        # Reject both sides of a collision, even if a peer has a broken model key.
        scope = tuple(
            (field, getattr(settings, field))
            for field in (
                "installation_id",
                "ycloud_witness_url",
                "ycloud_phone",
                "ycloud_webhook_secret",
                "waha_journal_key",
                "waha_operator_token",
                "ycloud_witness_runtime_key",
                "ycloud_witness_operator_key",
                "ycloud_api_key",
                "openai_api_key",
            )
            if getattr(settings, field)
        )
        identities.update(scope)
        candidates[key] = (store, settings, scope)

    with ExitStack() as cleanup:
        for key, (store, settings, scope) in candidates.items():
            if any(identities[item] != 1 for item in scope):
                status[key] = "ambiguous"
                continue
            if not _valid(settings) or (not provision and settings.v2_reply != "free"):
                status[key] = "invalid"
                continue
            try:
                gate = CompanyGate(
                    store,
                    key,
                    restricted=True,
                    maintenance=maintenance,
                    private_test=settings.ycloud_operation_mode == "private",
                )
                if settings.owner_persona:
                    from .owner_workspace import panel_matches

                    if not panel_matches(store, key):
                        raise ValueError("owner_panel_required")
                if not gate.private_test:
                    configured = budget(store)["brl"]
                    if configured is None or configured > settings.monthly_brl:
                        raise ValueError("company_budget_requires_approval")
                    settings.monthly_brl = configured
                validator = YCloudAdapter(
                    secret=settings.ycloud_webhook_secret,
                    sender=settings.ycloud_phone,
                    waba_id=settings.ycloud_waba_id,
                    participants=settings.ycloud_participants,
                    customer_allowed=lambda customer, key=key: owner_session.includes(
                        channels[key].state.store, customer
                    ),
                    audio_enabled=lambda: False,
                    direct_only=owner_session.personal(settings),
                )
                migrate = migrate_channel
                if settings.v2_manager:
                    from .desk import provision as provision_desk

                    migrate = provision_desk
                child = create_ycloud_app(
                    settings,
                    pg_dsn=provision_db(
                        root / key,
                        "owner-" + settings.owner_persona if settings.owner_persona else "channel",
                        migrate,
                    )
                    if provision
                    else dsn_for(root / key, "channel"),
                    profile=store.profile,
                    gate=gate,
                )
            except (ValueError, OSError, PersistenceUnavailable, psycopg.Error):
                status[key] = "unavailable"
                continue
            for resource in (child.state.lease, child.state.journal, child.state.store):
                cleanup.callback(resource.close)
            channels[key] = child
            validators[key] = validator
            status[key] = "ready"
        resources = cleanup.pop_all()

    @asynccontextmanager
    async def lifespan(app):
        if maintenance:
            raise RuntimeError("offline_only")
        with resources:
            async with AsyncExitStack() as stack:
                for channel in channels.values():
                    await stack.enter_async_context(channel.router.lifespan_context(channel))
                try:
                    for key, channel in channels.items():
                        stores[key].external_channel = channel
                    yield
                finally:
                    for key in channels:
                        stores[key].external_channel = None

    app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None, lifespan=lifespan)
    app.state.channels = channels
    app.state.channel_status = status

    @app.post("/webhooks/ycloud")
    async def webhook(request: Request):
        names = ("ycloud-signature", "content-type", "content-length")
        if any(len(request.headers.getlist(name)) > 1 for name in names) or request.url.query:
            return Response(status_code=400)
        if request.headers.get("content-type", "").split(";")[0] != "application/json":
            return Response(status_code=415)
        body = bytearray()
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body) > 262144:
                return Response(status_code=413)
        headers = {name: request.headers.get(name, "") for name in names[:2]}
        raw = ProviderWebhookRequest(
            "POST", request.url.path, headers, b"", "application/json", bytes(body)
        )
        matches = []
        ignored = False
        for key, validator in validators.items():
            try:
                events = validator.receive(raw).events
                if len(events) != 1:
                    # Authenticated but out-of-scope notifications must not cause
                    # retries that can disable an otherwise healthy subscription.
                    if not events and channels[key].state.store.settings.installation_id:
                        ignored = True
                    continue
                event = events[0]
                if isinstance(event, InboundMessageReceived):
                    s = channels[key].state.store.settings
                    sent = event.metadata.message_occurred_at if event.metadata else None
                    state = channels[key].state
                    if (
                        not owner_session.includes(state.store, event.customer_address)
                        or sent is None
                    ):
                        continue
                    accepted = await anyio.to_thread.run_sync(
                        admitted, state, sent, event.customer_address
                    )
                    if not accepted and owner_session.personal(s):
                        if is_waha_opt_out(event.body):
                            # A signed opt-out can stop a paused owner too.
                            matches.append(key)
                        else:
                            ignored = True
                        continue
                    if not accepted and pilot.supervised(s):
                        # Never silently acknowledge a concurrent transient reservation.
                        def unavailable(journal=state.journal, inbound=event, stamp=sent):
                            with journal.lock:
                                journal.refresh()
                                if is_waha_opt_out(inbound.body):
                                    journal.change("revoke", participant=inbound.customer_address)
                                return bool(
                                    not journal.paused
                                    and journal.admission_after
                                    and journal.admission_after < stamp <= datetime.now(UTC)
                                    and datetime.now(UTC) - stamp <= timedelta(minutes=5)
                                )

                        if await anyio.to_thread.run_sync(unavailable):
                            return Response(status_code=503)
                    if not accepted:
                        if s.installation_id:
                            ignored = True
                        continue
                matches.append(key)
            except InvalidWebhookSignature:
                continue
            except InvalidWebhookPayload:
                return Response(status_code=422)
        if not matches and ignored:
            return Response(status_code=204)
        if len(matches) != 1:
            return Response(status_code=403)
        # Revalidate original bytes and all current provider gates inside the
        # selected runtime. ASGITransport is in-process only.
        transport = httpx.ASGITransport(app=channels[matches[0]], raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport, trust_env=False) as client:
            try:
                result = await client.post(
                    "http://gateway.invalid/webhooks/ycloud", content=raw.body, headers=headers
                )
            except PersistenceUnavailable:
                return Response(status_code=503)
        return Response(status_code=result.status_code)

    return app
