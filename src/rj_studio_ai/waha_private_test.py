"""Explicit bounded private test. Same-host rollback risk was accepted by the user.

This is not the independent B3 authority and never closes AUD-01/AR-02.
The canonical strict store/sender keep identity, consent, handoff and unknown fences.
"""

import hashlib
import hmac
import json
import os
from copy import deepcopy
from pathlib import Path
from threading import RLock
from time import monotonic, time
from types import SimpleNamespace
from uuid import uuid4

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse

from rj_studio_ai.delivery import OutboundDeliveryExecutor
from rj_studio_ai.waha_authority import AuthorityClosed, encoded
from rj_studio_ai.waha_cloudflare import (
    AnchoredWahaJournal,
    AuthorizedWahaSender,
    CloudflareWahaStore,
)
from rj_studio_ai.waha_live import WahaSettings, build_waha_pipeline, create_waha_app
from rj_studio_ai.waha_monthly_budget import (
    LIMIT_MICROBRL,
    PROFILE,
    MonthlyBudgetError,
    microbrl,
    period,
    validate_configuration,
)
from rj_studio_ai.waha_safety import (
    WahaSafetyError,
    validate_persistent_caps,
    validate_persistent_policy,
)


def require(value, message):
    if not value:
        raise AuthorityClosed(message)


class LocalTestAuthority:
    """HMAC/fsync ledger; protects ordinary restarts, NOT joint backup rollback."""

    def __init__(self, path, *, key, scope):
        self.path, self.key = Path(path), key.encode()
        self.config = SimpleNamespace(scope=scope)
        self.lock, self.state = RLock(), None
        self.boot_id, self.epoch = uuid4().hex, None
        self.last_mac = "0" * 64
        self.submission_valid_until = None

    @classmethod
    def prepare(
        cls,
        path,
        *,
        key,
        scope,
        head,
        sequence,
        participant,
        deadline,
        audience="allowlist",
        operation_mode="private",
        risk_authorization=None,
    ):
        require(audience in {"allowlist", "all_direct"}, "invalid_audience")
        authority = cls(path, key=key, scope=scope)
        authority.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        state = dict(
            revision=0,
            epoch=0,
            boot=None,
            scope=scope,
            head=head,
            sequence=sequence,
            paused=True,
            killed=True,
            enabled=False,
            revoked=[],
            intents={},
            grant=None,
            participant=participant,
            audience=audience,
            deadline=deadline,
            operation_mode=operation_mode,
            risk_authorization=risk_authorization,
        )
        authority._append(state, exclusive=True)
        return authority

    def _append(self, state, *, exclusive=False):
        unsigned = {"prior": self.last_mac, "state": state}
        mac = hmac.new(self.key, encoded(unsigned), hashlib.sha256).hexdigest()
        flags = os.O_WRONLY | (os.O_CREAT | os.O_EXCL if exclusive else os.O_APPEND)
        fd = os.open(self.path, flags, 0o600)
        with os.fdopen(fd, "ab") as file:
            file.write(encoded({**unsigned, "mac": mac}) + b"\n")
            file.flush()
            os.fsync(file.fileno())
        if exclusive:
            directory = os.open(self.path.parent, os.O_RDONLY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
        self.state, self.last_mac = deepcopy(state), mac

    def read(self):
        with self.lock:
            try:
                require(
                    self.path.is_file() and not self.path.stat().st_mode & 0o077,
                    "private_test_ledger_missing_or_insecure",
                )
                prior, state = "0" * 64, None
                for revision, line in enumerate(self.path.read_bytes().splitlines()):
                    record = json.loads(line)
                    unsigned = {k: record[k] for k in ("prior", "state")}
                    mac = hmac.new(self.key, encoded(unsigned), hashlib.sha256).hexdigest()
                    require(
                        record["prior"] == prior
                        and hmac.compare_digest(mac, record["mac"])
                        and record["state"]["revision"] == revision
                        and record["state"]["scope"] == self.config.scope,
                        "private_test_ledger_integrity",
                    )
                    state, prior = record["state"], mac
                require(state is not None, "private_test_ledger_empty")
                if self.state is not None:
                    require(
                        state["revision"] >= self.state["revision"]
                        and (state["revision"] != self.state["revision"] or prior == self.last_mac),
                        "private_test_live_rollback",
                    )
                self.state, self.last_mac = state, prior
                return deepcopy(state)
            except (OSError, ValueError, KeyError, TypeError):
                raise AuthorityClosed("private_test_ledger_unverified") from None

    def _change(self, mutation):
        with self.lock:
            state = self.read()
            next_state = deepcopy(state)
            mutation(next_state)
            next_state["revision"] += 1
            self._append(next_state)
            return deepcopy(next_state)

    def boot(self, head, sequence):
        def mutate(s):
            require((s["head"], s["sequence"]) == (head, sequence), "private_test_local_restore")
            s.update(
                epoch=s["epoch"] + 1,
                boot=self.boot_id,
                paused=True,
                killed=True,
                enabled=False,
                grant=None,
            )

        self.epoch = self._change(mutate)["epoch"]

    def current(self):
        state = self.read()
        require(
            state["boot"] == self.boot_id and state["epoch"] == self.epoch,
            "private_test_boot_superseded",
        )
        return state

    @staticmethod
    def policy_current(s):
        policy = s.get("persistent_policy")
        return bool(
            policy
            and not s.get("policy_revoked", False)
            and policy["scope"] == s["scope"]
            and policy["operation_mode"] == s.get("operation_mode")
            and policy["audience"] == s.get("audience")
        )

    @classmethod
    def authorization_current(cls, s):
        if s.get("persistent_policy") is not None:
            return cls.policy_current(s)
        return s["deadline"] > time() * 1000

    @staticmethod
    def intent_cap(s):
        policy = s.get("persistent_policy")
        return policy["caps"]["intents"] if policy else 20

    @staticmethod
    def within_policy_budget(s):
        policy = s.get("persistent_policy")
        if policy is None:
            return True
        usage = s["usage"]
        return not s.get("usage_unresolved", False) and all(
            usage[name] <= policy["caps"][name] for name in ("calls", "tokens", "microusd")
        )

    @classmethod
    def active(cls, s):
        return (
            s["enabled"]
            and not s["paused"]
            and not s["killed"]
            and cls.authorization_current(s)
            and cls.within_policy_budget(s)
            and len(s["intents"]) < cls.intent_cap(s)
            and not any(v["outcome"] == "unknown" for v in s["intents"].values())
        )

    def activate(self):
        def mutate(s):
            if s.get("operation_mode", "private") == "supervised":
                require(
                    s.get("audience") == "all_direct"
                    and isinstance(s.get("risk_authorization"), dict)
                    and s["risk_authorization"].get("joint_rollback_accepted") is True
                    and s["risk_authorization"].get("commercial_supervised_authorized") is True,
                    "commercial_risk_authorization_required",
                )
            require(
                s["boot"] == self.boot_id
                and s["epoch"] == self.epoch
                and self.authorization_current(s)
                and self.within_policy_budget(s)
                and len(s["intents"]) < self.intent_cap(s)
                and (
                    s.get("audience", "allowlist") == "all_direct"
                    or s["participant"] not in s["revoked"]
                )
                and not any(v["outcome"] == "unknown" for v in s["intents"].values()),
                "private_test_activation_denied",
            )
            s.update(enabled=True, paused=False, killed=False, grant=None)

        return self._change(mutate)

    def deactivate(self, *, emergency=False):
        def mutate(s):
            require(
                s["boot"] == self.boot_id and s["epoch"] == self.epoch,
                "private_test_boot_superseded",
            )
            s.update(enabled=False, paused=True, grant=None)
            if emergency:
                s["killed"] = True
                s["deadline"] = 0
                if s.get("persistent_policy") is not None:
                    s["policy_revoked"] = True

        return self._change(mutate)

    @staticmethod
    def permits_participant(state, participant):
        return (
            isinstance(participant, str)
            and len(participant) == 64
            and participant not in state["revoked"]
            and (
                state.get("audience", "allowlist") == "all_direct"
                or participant == state["participant"]
            )
        )

    def permit(self, intent, participant, head):
        def mutate(s):
            require(
                self.active(s)
                and s["head"] == head
                and s["boot"] == self.boot_id
                and self.permits_participant(s, participant),
                "private_test_permit_denied",
            )
            require(
                intent not in s["intents"] or s["intents"][intent]["outcome"] == "registered",
                "private_test_intent_consumed",
            )
            s["grant"] = dict(
                intent=intent,
                participant=participant,
                expires_at=int(time() * 1000) + 120000
                if s.get("persistent_policy") is not None
                else min(s["deadline"], int(time() * 1000) + 120000),
                policy_id=(s.get("persistent_policy") or {}).get("id"),
            )

        return self._change(mutate)

    def advance(self, prior, head, sequence, entry):
        return self.runtime_command(
            "advance", prior=prior, head=head, sequence=sequence, entry=entry
        )

    def runtime_command(self, action, **args):
        def mutate(s):
            require(
                s["boot"] == self.boot_id and s["epoch"] == self.epoch,
                "private_test_boot_superseded",
            )
            if action == "advance":
                require(
                    s["head"] == args["prior"] and args["sequence"] == s["sequence"] + 1,
                    "private_test_anchor_conflict",
                )
                s.update(head=args["head"], sequence=args["sequence"])
                entry = args["entry"]
                if entry["kind"] == "monthly_budget":
                    require(
                        entry["authority_revision"] == s["revision"]
                        and s["paused"]
                        and not s.get("usage_unresolved", False)
                        and self.policy_current(s)
                        and not any(v["outcome"] == "unknown" for v in s["intents"].values()),
                        "monthly_budget_requires_current_paused_policy",
                    )
                    try:
                        config = validate_configuration(entry["configuration"])
                        at = config["configured_at"]
                        require(at >= s.get("budget_last_at", 0), "monthly_budget_clock_rollback")
                        carry = s["usage"]["microusd"] if not s.get("monthly_budget") else 0
                        require(entry["carry_microusd"] == carry, "monthly_budget_carry_mismatch")
                        if not s.get("monthly_budget"):
                            s["budget_months"] = {period(at): microbrl(carry)}
                        s.update(monthly_budget=config, budget_last_at=at)
                    except (MonthlyBudgetError, KeyError, TypeError):
                        raise AuthorityClosed("monthly_budget_invalid_configuration") from None
                if entry["kind"] == "persistent_policy":
                    require(
                        entry["authority_revision"] == s["revision"]
                        and s["paused"]
                        and not s.get("usage_unresolved", False),
                        "persistent_policy_revision_conflict",
                    )
                    policy, usage = entry["policy"], entry["usage"]
                    try:
                        validate_persistent_policy(policy, scope=s["scope"], **usage)
                        validate_persistent_caps(policy["caps"], intents=len(s["intents"]), **usage)
                    except (WahaSafetyError, TypeError):
                        raise AuthorityClosed("invalid_persistent_policy_caps") from None
                    require(
                        policy["operation_mode"] == s.get("operation_mode")
                        and policy["audience"] == s.get("audience")
                        and not any(v["outcome"] == "unknown" for v in s["intents"].values()),
                        "persistent_policy_scope_or_unknown_conflict",
                    )
                    old_usage = s.get("usage", {"calls": 0, "tokens": 0, "microusd": 0})
                    require(
                        all(
                            type(usage.get(k)) is int and usage[k] >= old_usage[k]
                            for k in old_usage
                        )
                        and (not s.get("persistent_policy") or usage == old_usage),
                        "persistent_policy_usage_mismatch",
                    )
                    s.update(
                        persistent_policy=deepcopy(policy),
                        policy_revoked=False,
                        usage=dict(usage),
                        usage_unresolved=False,
                        deadline=None,
                        paused=True,
                        enabled=False,
                        killed=True,
                        grant=None,
                    )
                if entry["kind"] == "reserve":
                    usage = s.setdefault("usage", {"calls": 0, "tokens": 0, "microusd": 0})
                    if s.get("persistent_policy"):
                        caps = s["persistent_policy"]["caps"]
                        require(
                            self.policy_current(s)
                            and s["enabled"]
                            and not s["paused"]
                            and not s["killed"]
                            and not s.get("usage_unresolved", False)
                            and usage["calls"] + 1 <= caps["calls"]
                            and usage["tokens"] + entry["tokens"] <= caps["tokens"]
                            and usage["microusd"] + entry["microusd"] <= caps["microusd"],
                            "cumulative_budget_exhausted",
                        )
                    if s.get("monthly_budget"):
                        try:
                            at = entry["budget_at"]
                            month = period(at)
                            total = s["budget_months"].get(month, 0) + microbrl(entry["microusd"])
                            require(
                                at >= s["budget_last_at"]
                                and at < s["monthly_budget"]["valid_until"]
                                and entry["budget_period"] == month
                                and entry["budget_profile"] == PROFILE
                                and entry["microbrl"] == microbrl(entry["microusd"])
                                and total <= LIMIT_MICROBRL,
                                "monthly_budget_exhausted_or_unverified",
                            )
                            s["budget_months"][month] = total
                            s["budget_last_at"] = at
                        except (MonthlyBudgetError, KeyError, TypeError):
                            raise AuthorityClosed("monthly_budget_invalid_reservation") from None
                    usage["calls"] += 1
                    usage["tokens"] += entry["tokens"]
                    usage["microusd"] += entry["microusd"]
                    s["usage_unresolved"] = True
                if entry["kind"] == "settle":
                    s["usage_unresolved"] = not entry["known"]
                if entry["kind"] in ("pause", "boot"):
                    s.update(paused=True, enabled=False, grant=None)
                if entry["kind"] == "emergency":
                    s.update(paused=True, enabled=False, killed=True, grant=None, deadline=0)
                    if s.get("persistent_policy") is not None:
                        s["policy_revoked"] = True
                if entry["kind"] == "revoke":
                    p = entry["participant_hash"]
                    if p not in s["revoked"]:
                        s["revoked"].append(p)
                    s.update(paused=True, enabled=False, grant=None)
                return
            identity = args["intent"]
            intent = s["intents"].get(identity)
            if action in ("register", "consume"):
                grant = s["grant"]
                require(
                    s["enabled"]
                    and not s["paused"]
                    and not s["killed"]
                    and self.authorization_current(s)
                    and self.within_policy_budget(s)
                    and s["head"] == args["head"]
                    and grant
                    and grant["intent"] == identity
                    and grant["participant"] == args["participant"]
                    and grant.get("policy_id") == (s.get("persistent_policy") or {}).get("id")
                    and len(s["intents"]) <= self.intent_cap(s)
                    and self.permits_participant(s, args["participant"])
                    and grant["expires_at"] > time() * 1000,
                    "private_test_permission_expired",
                )
            if action == "register":
                require(len(s["intents"]) < self.intent_cap(s) or intent, "private_test_cap")
                require(
                    not intent
                    or (
                        intent["outcome"] == "registered"
                        and intent["key"] == args["key"]
                        and intent["digest"] == args["digest"]
                        and intent["participant"] == args["participant"]
                    ),
                    "private_test_conflict",
                )
                require(
                    not any(
                        k != identity and v["key"] == args["key"] for k, v in s["intents"].items()
                    ),
                    "private_test_key_collision",
                )
                s["intents"][identity] = intent or dict(
                    key=args["key"],
                    digest=args["digest"],
                    participant=args["participant"],
                    outcome="registered",
                    token=None,
                    acceptance=None,
                )
            elif action == "consume":
                require(
                    intent
                    and intent["outcome"] == "registered"
                    and (intent["key"], intent["digest"]) == (args["key"], args["digest"]),
                    "private_test_already_consumed",
                )
                intent.update(
                    outcome="unknown",
                    token=args["token"],
                    boot=self.boot_id,
                    epoch=self.epoch,
                    expires_at=s["grant"]["expires_at"],
                    consumed_at=int(time() * 1000),
                    policy_id=(s.get("persistent_policy") or {}).get("id"),
                )
                s["grant"] = None
            elif action == "check_submission":
                require(
                    s["enabled"]
                    and not s["paused"]
                    and not s["killed"]
                    and self.authorization_current(s)
                    and self.within_policy_budget(s)
                    and len(s["intents"]) <= self.intent_cap(s)
                    and intent
                    and intent["outcome"] == "unknown"
                    and intent["boot"] == self.boot_id
                    and intent["epoch"] == self.epoch
                    and intent.get("policy_id") == (s.get("persistent_policy") or {}).get("id")
                    and intent["expires_at"] > time() * 1000
                    and s["head"] == args["head"]
                    and (intent["token"], intent["digest"], intent["participant"])
                    == (args["token"], args["digest"], args["participant"])
                    and intent["participant"] not in s["revoked"],
                    "private_test_submission_denied",
                )
                self.submission_valid_until = (
                    monotonic() + (intent["expires_at"] / 1000 - time()) - 0.05
                )
            elif action == "outcome":
                require(
                    intent
                    and intent["outcome"] == "unknown"
                    and intent["boot"] == self.boot_id
                    and intent["epoch"] == self.epoch
                    and (intent["token"], intent["digest"]) == (args["token"], args["digest"])
                    and args["outcome"] == "accepted"
                    and len(args["acceptance"]) == 64,
                    "private_test_outcome_denied",
                )
                require(
                    not any(
                        k != identity and v["acceptance"] == args["acceptance"]
                        for k, v in s["intents"].items()
                    ),
                    "private_test_receipt_collision",
                )
                intent.update(
                    outcome="accepted",
                    acceptance=args["acceptance"],
                    accepted_at=int(time() * 1000),
                )
            else:
                raise AuthorityClosed("private_test_action_denied")

        return self._change(mutate)


class PrivateTestStore(CloudflareWahaStore):
    def generation_channel_is_available(self, **kwargs):
        state = self.authority.current()
        with self._connect(kwargs.get("lock_timeout")) as c:
            row = c.execute(
                "SELECT v.customer_address FROM conversations v JOIN messages m "
                "ON m.conversation_id=v.id WHERE m.id=?",
                (kwargs["inbound_message_id"],),
            ).fetchone()
        return bool(
            row
            and self.authority.active(state)
            and self.authority.permits_participant(state, self.participant_identity(row[0]))
            and super().generation_channel_is_available(**kwargs)
        )

    def claim_next_delivery(self, **kwargs):
        if kwargs.get("provider") != "waha":
            return None
        with self.journal.lock:
            try:
                state = self.authority.current()
                if self.journal.paused or not self.authority.active(state):
                    return None
                with self._connect() as c:
                    rows = c.execute(
                        "SELECT i.provider_message_id,d.provider_channel_id,d.recipient_address "
                        "FROM outbound_deliveries d JOIN messages o ON o.id=d.outbound_message_id "
                        "JOIN messages i ON i.id=o.in_reply_to_message_id "
                        "WHERE d.provider='waha' AND d.state='pending' ORDER BY d.id"
                    ).fetchall()
                row = next(
                    (
                        r
                        for r in rows
                        if self.authority.permits_participant(
                            state, self.participant_identity(r[2])
                        )
                    ),
                    None,
                )
                if row is None:
                    return None
                self.authority.permit(
                    self.logical_identity(row[0], row[1]),
                    self.participant_identity(row[2]),
                    self.journal.head,
                )
                return super().claim_next_delivery(**kwargs)
            except AuthorityClosed:
                return None

    def egress_status(self):
        state = self.authority.current()
        policy = state.get("persistent_policy")
        monthly = self.journal.monthly_budget_status()
        enabled = (
            not self.journal.paused and not self.journal.unresolved and self.authority.active(state)
        )
        return dict(
            egress=enabled,
            egress_blockers=[] if enabled else ["private_test_paused_or_exhausted"],
            authority_epoch=state["epoch"],
            mode="local_persistent_supervised_waha"
            if policy
            else "temporary_supervised_waha"
            if state.get("operation_mode") == "supervised"
            else "temporary_private_test",
            operation_mode=state.get("operation_mode", "private"),
            commercial_supervised_authorized=bool(
                (state.get("risk_authorization") or {}).get("commercial_supervised_authorized")
            ),
            audience=state.get("audience", "allowlist"),
            saas_egress_blockers=["AUD-01", "AR-02"],
            test_expires_at=state["deadline"],
            test_intents=len(state["intents"]),
            test_limit=self.authority.intent_cap(state),
            control_revision=self.journal.control_revision,
            authority_revision=state["revision"],
            persistent_policy=None
            if policy is None
            else {
                "id": policy["id"],
                "scope": policy["scope"],
                "caps": policy["caps"],
                "approved_at": policy["approved_at"],
                "revoked": state.get("policy_revoked", False),
            },
            monthly_ai_budget=monthly,
            operation_limits={
                "calls": self.journal.call_cap,
                "tokens": self.journal.token_cap,
                "microusd": self.journal.cost_cap,
                "intents": self.authority.intent_cap(state),
            },
            joint_rollback_protected=False,
            generation_available=enabled
            and (monthly is None or monthly["available"])
            and self.journal.calls < self.journal.call_cap
            and self.journal.reserved_tokens < self.journal.token_cap
            and self.journal.reserved_microusd < self.journal.cost_cap,
        )


def create_waha_private_test_app(settings=None, *, cfg_path=None):
    settings = settings or WahaSettings(_env_file=".env.b1")
    cfg_path = Path(cfg_path or "/authority/runtime.json")
    require(
        cfg_path.is_file() and not cfg_path.stat().st_mode & 0o077,
        "private_test_configuration_required",
    )
    cfg = json.loads(cfg_path.read_text())
    authority = LocalTestAuthority(
        cfg_path.parent / "ledger.jsonl", key=settings.waha_journal_key, scope=cfg["scope"]
    )
    require(
        authority.read().get("audience", "allowlist") == settings.waha_audience,
        "authority_audience_mismatch",
    )
    require(
        authority.read().get("operation_mode", "private") == settings.waha_operation_mode,
        "authority_operation_mode_mismatch",
    )
    if settings.waha_operation_mode == "supervised":
        require(
            settings.waha_audience == "all_direct" and settings.waha_joint_rollback_accepted,
            "commercial_risk_authorization_required",
        )
    parts = {}

    def pipeline(s):
        def journal(*args, **kwargs):
            return AnchoredWahaJournal(*args, authority=authority, **kwargs)

        store_type = PrivateTestStore
        if s.salon_knowledge_versions_path is not None:
            from rj_studio_ai.operational_intelligence import FragmentBatchingMixin

            class OperationalPrivateStore(FragmentBatchingMixin, PrivateTestStore):
                pass

            store_type = OperationalPrivateStore
        return build_waha_pipeline(s, journal_factory=journal, store_factory=store_type)

    def outbound(adapter, journal, store, api):
        parts.update(adapter=adapter, journal=journal, store=store, api=api)
        return OutboundDeliveryExecutor(
            store=store,
            sender=AuthorizedWahaSender(store, api, adapter),
            request_timeout_seconds=5,
            poll_interval_seconds=1,
            concurrency=1,
            provider="waha",
            maximum_attempts=1,
        )

    app = create_waha_app(settings, pipeline_builder=pipeline, outbound_factory=outbound)

    @app.exception_handler(AuthorityClosed)
    async def authority_closed(request, error):
        import re

        code = str(error)
        if not re.fullmatch(r"[a-z0-9_]{1,100}", code):
            code = "authority_unavailable"
        return JSONResponse({"detail": code}, status_code=409)

    @app.post("/ops/waha/emergency")
    def emergency(request: Request):
        if not hmac.compare_digest(
            request.headers.get("authorization", ""), "Bearer " + settings.waha_operator_token
        ):
            raise HTTPException(403, "operator_authentication")
        with parts["journal"].lock:
            # One externally anchored mutation revokes policy and pauses both roots.
            parts["journal"].change("emergency")
        return {"paused": True, "killed": True, "in_flight_possible": True}

    @app.post("/ops/waha/persistent-policy")
    async def authorize_persistent_policy(request: Request):
        if not hmac.compare_digest(
            request.headers.get("authorization", ""), "Bearer " + settings.waha_operator_token
        ):
            raise HTTPException(403, "operator_authentication")
        data = await request.json()
        journal = parts["journal"]
        if (
            settings.salon_knowledge_versions_path is None
            or settings.waha_operation_mode != "supervised"
            or settings.waha_audience != "all_direct"
            or not settings.waha_joint_rollback_accepted
            or data.get("confirmed_scope") != journal.scope
            or data.get("acknowledge_joint_rollback") is not True
            or data.get("persistent_operation_authorized") is not True
        ):
            raise HTTPException(409, "explicit_persistent_scope_authorization_required")
        with journal.lock:
            journal.refresh()
            state = authority.current()
            require(
                type(data.get("control_revision")) is int
                and data["control_revision"] == journal.control_revision
                and type(data.get("authority_revision")) is int
                and data["authority_revision"] == state["revision"],
                "persistent_policy_revision_conflict",
            )
            require(
                journal.paused and state["paused"], "pause_before_authorizing_persistent_policy"
            )
            require(not journal.unresolved, "unresolved_model_call_requires_review")
            require(
                not any(v["outcome"] == "unknown" for v in state["intents"].values()),
                "unknown_delivery_requires_reconciliation",
            )
            info = parts["api"].session_info()
            require(
                info.get("status") == "WORKING"
                and parts["adapter"].identity_aliases.get((info.get("me") or {}).get("id"))
                == parts["adapter"].secondary,
                "private_test_secondary_unverified",
            )
            usage = {
                "calls": journal.calls,
                "tokens": journal.reserved_tokens,
                "microusd": journal.reserved_microusd,
            }
            try:
                caps = validate_persistent_caps(
                    data.get("caps"), intents=len(state["intents"]), **usage
                )
            except WahaSafetyError:
                raise HTTPException(409, "invalid_persistent_policy_caps") from None
            policy = {
                "version": 1,
                "id": uuid4().hex,
                "scope": journal.scope,
                "account_hash": hashlib.sha256(parts["adapter"].secondary.encode()).hexdigest(),
                "operation_mode": settings.waha_operation_mode,
                "audience": settings.waha_audience,
                "caps": caps,
                "joint_rollback_accepted": True,
                "persistent_operation_authorized": True,
                "approved_at": int(time() * 1000),
            }
            # Keep the original scope/hash and all reservations. This explicit,
            # versioned authorization changes caps through one anchored advance.
            journal.append(
                {
                    "kind": "persistent_policy",
                    "policy": policy,
                    "usage": usage,
                    "control_revision": journal.control_revision,
                    "authority_revision": state["revision"],
                }
            )
            journal._state()
        return {
            "authorized": True,
            "active": False,
            "policy_id": policy["id"],
            "caps": caps,
            "no_hourly_expiry": True,
            "joint_rollback_protected": False,
        }

    @app.post("/ops/waha/monthly-budget")
    async def authorize_monthly_budget(request: Request):
        if not hmac.compare_digest(
            request.headers.get("authorization", ""), "Bearer " + settings.waha_operator_token
        ):
            raise HTTPException(403, "operator_authentication")
        data = await request.json()
        journal = parts["journal"]
        with journal.lock:
            journal.refresh()
            state = authority.current()
            require(
                data.get("confirmed_scope") == journal.scope
                and data.get("monthly_limit_brl") == 50
                and type(data.get("monthly_limit_brl")) is int
                and type(data.get("authority_revision")) is int
                and data["authority_revision"] == state["revision"]
                and state["paused"]
                and not state.get("usage_unresolved", False)
                and authority.policy_current(state)
                and not any(v["outcome"] == "unknown" for v in state["intents"].values()),
                "monthly_budget_requires_current_paused_policy",
            )
            try:
                status = journal.configure_monthly_budget(
                    control_revision=data.get("control_revision"),
                    authority_revision=state["revision"],
                )
            except (WahaSafetyError, MonthlyBudgetError) as error:
                raise HTTPException(409, str(error)) from None
        return {"configured": True, "active": False, "monthly_ai_budget": status}

    @app.post("/ops/waha/private-test/window")
    async def authorize_window(request: Request):
        if not hmac.compare_digest(
            request.headers.get("authorization", ""), "Bearer " + settings.waha_operator_token
        ):
            raise HTTPException(403, "operator_authentication")
        data = await request.json()
        minutes = data.get("minutes")
        if (
            settings.salon_knowledge_versions_path is None
            or (
                settings.waha_audience != "allowlist"
                and not (
                    settings.waha_operation_mode == "supervised"
                    and settings.waha_joint_rollback_accepted
                    and data.get("commercial_supervised_authorized") is True
                )
            )
            or data.get("acknowledge_joint_rollback") is not True
            or type(minutes) is not int
            or not 1 <= minutes <= 60
        ):
            raise HTTPException(409, "explicit_bounded_private_authorization_required")
        with parts["journal"].lock:
            require(parts["journal"].paused, "pause_before_authorizing_window")
            require(not parts["journal"].unresolved, "unresolved_model_call_requires_review")
            require(
                parts["journal"].calls < 20
                and parts["journal"].reserved_tokens < 500_000
                and parts["journal"].reserved_microusd < 1_000_000,
                "cumulative_budget_exhausted",
            )

            def mutate(s):
                require(
                    s.get("persistent_policy") is None,
                    "persistent_policy_requires_explicit_reauthorization",
                )
                require(
                    s["boot"] == authority.boot_id and s["epoch"] == authority.epoch,
                    "private_test_boot_superseded",
                )
                if settings.waha_operation_mode == "supervised":
                    require(
                        (s.get("risk_authorization") or {}).get("commercial_supervised_authorized")
                        is True,
                        "commercial_risk_authorization_required",
                    )
                require(
                    not any(i["outcome"] == "unknown" for i in s["intents"].values()),
                    "unknown_delivery_requires_reconciliation",
                )
                s.update(
                    deadline=int(time() * 1000) + minutes * 60_000,
                    enabled=False,
                    paused=True,
                    killed=True,
                    grant=None,
                )

            state = authority._change(mutate)
        return {
            "authorized_until": state["deadline"],
            "max_replies": 20,
            "calls_preserved": parts["journal"].calls,
            "commercial_authorized": settings.waha_operation_mode == "supervised",
        }

    @app.post("/ops/waha/activate")
    @app.post("/ops/waha/private-test/start")
    def activate(request: Request):
        if not hmac.compare_digest(
            request.headers.get("authorization", ""), "Bearer " + settings.waha_operator_token
        ):
            raise HTTPException(403, "operator_authentication")
        with parts["journal"].lock:
            require(
                not parts["journal"].paused
                and (parts["adapter"].all_direct or len(parts["adapter"].participants) == 1),
                "private_test_resume_required",
            )
            info = parts["api"].session_info()
            require(
                info.get("status") == "WORKING"
                and parts["adapter"].identity_aliases.get((info.get("me") or {}).get("id"))
                == parts["adapter"].secondary,
                "private_test_secondary_unverified",
            )
            authority.activate()
        parts["store"].egress_status()
        return {
            "active": True,
            "scope": "local_persistent_supervised_waha"
            if authority.current().get("persistent_policy")
            else "temporary_supervised_waha"
            if settings.waha_operation_mode == "supervised"
            else "temporary_private_test",
            "audience": settings.waha_audience,
            "max_replies": authority.intent_cap(authority.current()),
            "joint_rollback_protected": False,
            "saas_gates_closed": False,
        }

    return app
