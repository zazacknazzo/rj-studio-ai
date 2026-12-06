"""Private operational bridge to the existing WAHA/backend composition.

Only fixed provider/admin endpoints and fixed Compose commands are exposed.
No API for sending arbitrary text, arbitrary HTTP requests or shell commands.
"""

import fcntl
import hashlib
import hmac
import json
import os
import re
import sqlite3
import subprocess
from pathlib import Path
from threading import RLock
from time import monotonic, sleep, time
from urllib.parse import quote
from uuid import uuid4

import httpx
import yaml
from dotenv import dotenv_values

from rj_studio_ai.container_runtime import compose_command, docker_environment
from rj_studio_ai.knowledge_versions import KnowledgeVersions, canonical, utcnow
from rj_studio_ai.providers.waha import WahaAPI, phone_chat
from rj_studio_ai.waha_authority import encoded
from rj_studio_ai.waha_live import WahaSettings, build_waha_pipeline
from rj_studio_ai.waha_private_test import LocalTestAuthority
from rj_studio_ai.waha_safety import (
    WahaSafetyError,
    WahaSafetyJournal,
    _database_digest,
    validate_persistent_caps,
)


class ConsoleOperationError(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def private_write(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    pending = path.with_name(path.name + "." + uuid4().hex + ".pending")
    fd = os.open(pending, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(pending, path)


class ConsoleRuntime:
    def __init__(self, repo: Path, source: Path, directory: Path):
        self.repo, self.source, self.directory = map(
            lambda p: Path(p).resolve(), (repo, source, directory)
        )
        directory.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.lock = RLock()
        self.control_lock = RLock()
        self.values = dotenv_values(self.source / ".env.b1")
        if not self.values.get("WAHA_OPERATOR_TOKEN") or not self.values.get("WAHA_API_KEY"):
            raise ConsoleOperationError("private_configuration_missing")
        self.versions = KnowledgeVersions(
            directory / "intelligence.db", repo / "knowledge/rj_studio.yaml"
        )
        self.config = self.versions.setting(
            "runtime",
            {
                "root": str(self.source),
                "phone": self.values["WAHA_SECONDARY_PHONE"],
                "participant": json.loads(self.values["WAHA_AUTHORIZED_PHONES"])[0],
                "audience": self.values.get("WAHA_AUDIENCE", "allowlist"),
                "mode": "private",
            },
        )
        self.api = WahaAPI(base_url="http://127.0.0.1:3000", api_key=self.values["WAHA_API_KEY"])
        self.identity = None
        self.identity_checked = 0
        self.last_error = None
        self.operation_revision = 0
        # Lock is rooted beside the preserved live provider, shared across checkouts.
        self.provider_lock = (self.source / ".local/provider-operation.lock").open("a+")
        os.chmod(self.provider_lock.name, 0o600)
        try:
            fcntl.flock(self.provider_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ConsoleOperationError("another_console_owns_the_provider") from None

    @property
    def root(self):
        return Path(self.config["root"])

    @property
    def scope(self):
        try:
            return json.loads((self.root / ".local/livia-test/runtime.json").read_text())["scope"]
        except (OSError, ValueError, KeyError):
            return "unconfigured"

    def close(self):
        self.provider_lock.close()

    def backend(self, path, *, payload=None, timeout=8):
        try:
            with httpx.Client(trust_env=False, timeout=timeout) as c:
                r = c.request(
                    "POST" if payload is not None else "GET",
                    "http://127.0.0.1:8001/" + path,
                    headers={"Authorization": "Bearer " + self.values["WAHA_OPERATOR_TOKEN"]},
                    json=payload,
                    follow_redirects=False,
                )
            if r.status_code not in {200, 503}:
                detail = r.json().get("detail")
                safe = (
                    detail
                    if isinstance(detail, str) and re.fullmatch(r"[a-zA-Z0-9_:-]{1,100}", detail)
                    else "backend_operation_denied"
                )
                raise ConsoleOperationError(safe)
            return r.json()
        except (httpx.HTTPError, ValueError) as e:
            if isinstance(e, ConsoleOperationError):
                raise
            raise ConsoleOperationError("backend_unavailable") from None

    def pause(self, emergency=False):
        with self.control_lock:
            self.operation_revision += 1
            if emergency:
                self.versions.set_setting("emergency_latched", True)
        try:
            result = self.backend("ops/waha/emergency" if emergency else "ops/pause", payload={})
            if not result.get("paused"):
                raise ConsoleOperationError("pause_not_confirmed")
            return result
        except ConsoleOperationError:
            # A stopped backend has no worker. If alive but unresponsive, stopping
            # the container closes new processing; never claim to recall HTTP.
            self.compose("stop", "backend")
            return {"paused": True, "workers_stopped": True, "in_flight_possible": True}

    def _run(self, args, *, timeout=60):
        env = docker_environment()
        try:
            r = subprocess.run(
                args, cwd=self.repo, env=env, capture_output=True, timeout=timeout, check=False
            )
        except (OSError, subprocess.TimeoutExpired):
            raise ConsoleOperationError("local_service_operation_failed") from None
        if r.returncode:
            raise ConsoleOperationError("local_service_operation_failed")

    def compose(self, *args):
        override = self.directory / "compose.runtime.yaml"
        if not override.exists():
            self.write_composition()
        env_path = self.root / ".env.b1"
        self._run(
            [
                *compose_command(),
                "--env-file",
                str(env_path),
                "-f",
                str(self.repo / "compose.b1.yaml"),
                "-f",
                str(self.repo / "compose.private-test.yaml"),
                "-f",
                str(override),
                *args,
            ]
        )

    def write_composition(self):
        state = self.root / ".local"
        sessions = Path(self.config.get("sessions", self.source / ".local/b1/sessions")).resolve()
        override = {
            "services": {
                "waha": {
                    "environment": {"WAHA_DASHBOARD_ENABLED": "false"},
                    "volumes": [f"{sessions}:/app/.sessions"],
                },
                "backend": {
                    "image": "rj-livia-operations:20261202",
                    "environment": {
                        "SALON_KNOWLEDGE_VERSIONS_PATH": "/intelligence/intelligence.db",
                        "WAHA_PUBLIC_ACCOUNT_AUTHORIZED": "true",
                        "WAHA_OPERATIONAL_EVENTS": "true",
                        "WAHA_OPERATION_MODE": self.config["mode"],
                        "WAHA_JOINT_ROLLBACK_ACCEPTED": "true"
                        if self.config.get("risk_authorization")
                        else "false",
                    },
                    "volumes": [
                        f"{state / 'b1/backend'}:/state",
                        f"{state / 'b1/control'}:/control",
                        f"{state / 'b1/witness'}:/witness",
                        f"{state / 'livia-test'}:/authority",
                        f"{self.directory}:/intelligence",
                    ],
                },
            }
        }
        if self.config.get("platform") == "linux/amd64":
            override["services"]["waha"].update(
                platform="linux/amd64",
                image="rj-livia-waha-webjs:20261202-amd64",
                build={
                    "context": str(self.repo / "integrations/waha-webjs"),
                    "args": {
                        "WAHA_BASE": "devlikeapro/waha:latest-2026.11.1@sha256:"
                        "292034dc935fcc63882ebd960d328c35e8776a5610305979290e43c530591134"
                    },
                },
            )
            override["services"]["backend"]["environment"].update(
                WAHA_MONTHLY_BUDGET_REQUIRED="true",
            )
        private_write(self.directory / "compose.runtime.yaml", yaml.safe_dump(override))

    def ensure_backend(self):
        try:
            if self.backend("health").get("console_capable"):
                return self.backend("ready")
        except ConsoleOperationError:
            pass
        self.write_composition()
        self.compose("up", "-d", "--no-build", "backend")
        until = monotonic() + 25
        while monotonic() < until:
            try:
                if self.backend("health", timeout=2).get("console_capable"):
                    return self.backend("ready")
            except ConsoleOperationError:
                sleep(0.5)
        raise ConsoleOperationError("backend_start_failed")

    def session(self):
        try:
            info = self.api.session_info()
        except Exception:
            return {"status": "UNAVAILABLE", "number": None, "identity_verified": False}
        me = (info.get("me") or {}).get("id")
        if info.get("status") != "WORKING" or me != self.identity:
            self.identity = None
        return {
            "status": info.get("status", "UNKNOWN"),
            "number": "+" + me.split("@")[0]
            if isinstance(me, str) and me.endswith("@c.us")
            else None,
            "identity_verified": bool(self.identity and me == self.identity),
            "expected_number": self.config["phone"],
        }

    def verify(self):
        info = self.api.session_info()
        if info.get("status") != "WORKING":
            raise ConsoleOperationError("pair_whatsapp_first")
        before = (info.get("me") or {}).get("id")
        aliases = self.api.identities_for(self.config["phone"])
        after = self.api.session_info()
        if (
            before not in aliases
            or after.get("status") != "WORKING"
            or (after.get("me") or {}).get("id") != before
        ):
            self.identity = None
            raise ConsoleOperationError("connected_account_does_not_match")
        self.identity, self.identity_checked = before, time()
        ready = self.ensure_backend()
        return {
            "identity_verified": True,
            "backend": bool(ready.get("ingress")),
            "openai_configured": bool(ready.get("openai_configured")),
            "provider": "WAHA",
        }

    def connect(self, reconnect=False):
        if reconnect:
            self.pause()
        project = self.values.get("COMPOSE_PROJECT_NAME", "rj-livia-open")
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", project):
            raise ConsoleOperationError("invalid_compose_project")
        self.compose("up", "-d", "--no-build", "waha")
        until = monotonic() + 20
        while True:
            try:
                response = self.api.request("GET", "/api/sessions/default")
                if response.status_code == 404:
                    info = None
                elif response.status_code == 200 and isinstance(response.json(), dict):
                    info = response.json()
                else:
                    raise ConsoleOperationError("provider_session_unavailable")
                break
            except Exception:
                if monotonic() >= until:
                    raise ConsoleOperationError("provider_start_failed") from None
                sleep(0.5)
        if info is None:
            response = self.api.request(
                "POST",
                "/api/sessions",
                payload={
                    "name": "default",
                    "start": True,
                    "config": {
                        "ignore": {
                            "groups": True,
                            "channels": True,
                            "status": True,
                            "broadcast": True,
                        },
                        "webjs": {"tagsEventsOn": False},
                        "webhooks": [
                            {
                                "url": "http://backend:8000/webhooks/waha",
                                "events": [
                                    "message",
                                    "message.any",
                                    "message.ack",
                                    "session.status",
                                ],
                                "hmac": {"key": self.values["WAHA_WEBHOOK_SECRET"]},
                                "retries": {"delaySeconds": 2, "attempts": 3, "policy": "constant"},
                            }
                        ],
                    },
                },
                timeout=25,
            )
            if response.status_code not in {200, 201}:
                raise ConsoleOperationError("provider_session_creation_failed")
            return self.session()
        me = (info.get("me") or {}).get("id")
        if info.get("status") == "WORKING" and me:
            expected = phone_chat(self.config["phone"])
            valid = me == expected
            if not valid and me.endswith("@lid"):
                valid = me in self.api.identities_for(self.config["phone"])
            if not valid:
                if self.root == self.source or self.config.get("sessions"):
                    raise ConsoleOperationError("connected_account_does_not_match")
                # Account selection was explicitly confirmed. Keep the old profile
                # untouched and pair a separate profile; never logout/unlink it.
                self.pause()
                self.compose("stop", "waha")
                fresh = self.root / ".local/b1/sessions"
                fresh.mkdir(parents=True, exist_ok=True, mode=0o700)
                if any(fresh.iterdir()):
                    raise ConsoleOperationError("existing_account_session_requires_reconciliation")
                self.config["sessions"] = str(fresh)
                self.versions.set_setting("runtime", self.config)
                self.write_composition()
                return self.connect()
        status = info.get("status")
        if status in {"STARTING", "SCAN_QR_CODE", "WORKING"} and not reconnect:
            return self.session()
        endpoint = "restart" if reconnect or status == "FAILED" else "start"
        r = self.api.request("POST", f"/api/sessions/default/{endpoint}", timeout=25)
        if not r.is_success:
            raise ConsoleOperationError("provider_connection_failed")
        self.identity = None
        return self.session()

    def disconnect(self):
        result = self.pause()
        r = self.api.request("POST", "/api/sessions/default/stop", timeout=25)
        if not r.is_success:
            raise ConsoleOperationError("provider_disconnect_failed")
        self.identity = None
        return {**result, "connected": False, "pairing_preserved": True}

    def qr(self):
        if self.session()["status"] != "SCAN_QR_CODE":
            raise ConsoleOperationError("qr_not_available")
        r = self.api.request("GET", "/api/default/auth/qr?format=image", timeout=10)
        if (
            r.status_code != 200
            or not r.content.startswith(b"\x89PNG\r\n\x1a\n")
            or len(r.content) > 512_000
        ):
            raise ConsoleOperationError("qr_not_available")
        return r.content

    def configure(self, phone, participant, mode, *, acknowledge_joint_rollback=False):
        phone_chat(phone)
        phone_chat(participant)
        if phone == participant or mode not in {"private", "supervised"}:
            raise ConsoleOperationError("invalid_operational_scope")
        if mode == "supervised" and not acknowledge_joint_rollback:
            raise ConsoleOperationError("independent_witness_required_AUD-01_AR-02")
        audience = "all_direct" if mode == "supervised" else "allowlist"
        if all(
            self.config.get(k) == v
            for k, v in {
                "phone": phone,
                "participant": participant,
                "mode": mode,
                "audience": audience,
            }.items()
        ):
            return {"mode": mode, "configured": True, "previous_records_preserved": True}
        with self.lock:
            self.pause()
            self.compose("stop", "backend")
            entries, old_state = self.safety_snapshot(check_database=True)
            identifier = hashlib.sha256(
                (phone + "|" + participant + "|" + audience + "|" + mode).encode()
            ).hexdigest()[:16]
            target = self.directory / "scopes" / (identifier + "-" + uuid4().hex[:8])
            target.mkdir(parents=True, mode=0o700)
            same_account = self.config["phone"] == phone
            copied_database = target / ".local/b1/backend/conversations.db"
            if same_account:
                copied_database.parent.mkdir(parents=True, mode=0o700)
                with self.database() as origin, sqlite3.connect(copied_database) as destination:
                    origin.backup(destination)
                os.chmod(copied_database, 0o600)
            risk_authorization = (
                {
                    "joint_rollback_accepted": True,
                    "commercial_supervised_authorized": True,
                    "source": "explicit-owner-authorization-2026-12-02-ADR0024",
                    "recorded_at": utcnow(),
                    "individual_customer_initiated_only": True,
                    "account_hash": hashlib.sha256(phone_chat(phone).encode()).hexdigest(),
                }
                if mode == "supervised"
                else None
            )
            values = {
                **self.values,
                "WAHA_SECONDARY_PHONE": phone,
                "WAHA_AUTHORIZED_PHONES": json.dumps([participant]),
                "WAHA_AUDIENCE": audience,
                "WAHA_OPERATION_MODE": mode,
                "WAHA_JOINT_ROLLBACK_ACCEPTED": "true" if mode == "supervised" else "false",
                "COMPOSE_PROJECT_NAME": self.values.get("COMPOSE_PROJECT_NAME", "rj-livia-open"),
            }
            private_write(
                target / ".env.b1",
                "\n".join(k + "=" + json.dumps(v) for k, v in values.items() if v is not None)
                + "\n",
            )
            settings = WahaSettings(
                _env_file=target / ".env.b1",
                salon_knowledge_path=self.repo / "knowledge/rj_studio.yaml",
                waha_state_path=target / ".local/b1/backend/conversations.db",
                waha_control_path=target / ".local/b1/control",
                waha_witness_path=target / ".local/b1/witness/head.json",
                waha_public_account_authorized=True,
            )

            def seed_journal(*args, **kwargs):
                journal = WahaSafetyJournal(*args, **kwargs)
                if same_account:
                    with sqlite3.connect(copied_database) as c:
                        journal.append({"kind": "checkpoint", "digest": _database_digest(c)})
                    journal._state()
                return journal

            _, journal, _, _, _, _, _ = build_waha_pipeline(settings, journal_factory=seed_journal)
            try:
                for entry in entries:
                    if entry["kind"] in {"reserve", "settle", "revoke"}:
                        journal.append(entry)
                journal._state()
                authority = LocalTestAuthority.prepare(
                    target / ".local/livia-test/ledger.jsonl",
                    key=settings.waha_journal_key,
                    scope=journal.scope,
                    head=journal.head,
                    sequence=len(journal.entries),
                    participant=hashlib.sha256(phone_chat(participant).encode()).hexdigest(),
                    deadline=0,
                    audience=audience,
                    operation_mode=mode,
                    risk_authorization=risk_authorization,
                )
                authority._change(
                    lambda s: s.update(intents=old_state["intents"], revoked=old_state["revoked"])
                )
                private_write(
                    target / ".local/livia-test/runtime.json",
                    canonical({"scope": journal.scope, "deadline": 0, "operation_mode": mode}),
                )
            finally:
                journal.close()
            previous = self.config
            parent_scopes = (
                [*previous.get("parent_scopes", []), old_state["scope"]] if same_account else []
            )
            self.config = {
                "root": str(target),
                "phone": phone,
                "participant": participant,
                "mode": mode,
                "audience": audience,
                "risk_authorization": risk_authorization,
                "parent_scopes": parent_scopes,
            }
            if same_account and previous.get("sessions"):
                self.config["sessions"] = previous["sessions"]
            self.versions.set_setting("runtime", self.config)
            self.identity = None
            self.write_composition()
            return {"mode": mode, "configured": True, "previous_records_preserved": True}

    def activate(
        self,
        *,
        authorize_window=False,
        acknowledge_joint_rollback=False,
        expected_operation_revision=None,
    ):
        expected_operation_revision = (
            self.operation_revision
            if expected_operation_revision is None
            else expected_operation_revision
        )

        def current():
            if self.operation_revision != expected_operation_revision:
                raise ConsoleOperationError("activation_cancelled_by_operator")

        current()
        supervised = self.config["mode"] == "supervised" and self.config["audience"] == "all_direct"
        if supervised and not (self.config.get("risk_authorization") or {}).get(
            "commercial_supervised_authorized"
        ):
            raise ConsoleOperationError("commercial_risk_authorization_required")
        if not supervised and self.config["audience"] != "allowlist":
            raise ConsoleOperationError("configure_private_scope_or_independent_authority")
        if self.versions.setting("emergency_latched", False) and not authorize_window:
            raise ConsoleOperationError("emergency_requires_new_explicit_window")
        self.verify()
        current()
        if authorize_window:
            self.backend("ops/pause", payload={})
            self.backend(
                "ops/waha/private-test/window",
                payload={
                    "minutes": 60,
                    "acknowledge_joint_rollback": acknowledge_joint_rollback,
                    "commercial_supervised_authorized": supervised,
                },
            )
            current()
            with self.control_lock:
                current()
                self.versions.set_setting("emergency_latched", False)
        try:
            current()
            self.backend("ops/resume", payload={}, timeout=135)
            current()
            return self.backend("ops/waha/activate", payload={})
        except Exception:
            self.pause()
            raise

    def authorize_persistent(
        self,
        *,
        caps,
        confirmed_scope,
        acknowledge_joint_rollback,
        persistent_operation_authorized,
        expected_operation_revision,
    ):
        """Record explicit lifetime caps, initially paused. Never activate here."""
        if (
            confirmed_scope != self.scope
            or self.config["mode"] != "supervised"
            or self.config["audience"] != "all_direct"
            or acknowledge_joint_rollback is not True
            or persistent_operation_authorized is not True
        ):
            raise ConsoleOperationError("explicit_persistent_scope_authorization_required")
        try:
            caps = validate_persistent_caps(caps)
        except WahaSafetyError:
            raise ConsoleOperationError("invalid_persistent_policy_caps") from None

        def current():
            if (
                type(expected_operation_revision) is not int
                or self.operation_revision != expected_operation_revision
            ):
                raise ConsoleOperationError("activation_cancelled_by_operator")

        current()
        self.verify()
        current()
        self.backend("ops/pause", payload={})
        ready = self.backend("ready")
        current()
        result = self.backend(
            "ops/waha/persistent-policy",
            payload={
                "caps": caps,
                "confirmed_scope": confirmed_scope,
                "acknowledge_joint_rollback": True,
                "persistent_operation_authorized": True,
                "control_revision": ready.get("control_revision"),
                "authority_revision": ready.get("authority_revision"),
            },
        )
        with self.control_lock:
            current()
            self.versions.set_setting("emergency_latched", False)
            self.operation_revision += 1
        return result

    def database(self):
        path = self.root / ".local/b1/backend/conversations.db"
        if not path.exists():
            raise ConsoleOperationError("conversation_database_unavailable")
        c = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=3)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA query_only=ON")
        return c

    def configure_monthly_budget(self, *, confirmed_scope, operation_revision):
        with self.lock:
            if (
                confirmed_scope != self.scope
                or type(operation_revision) is not int
                or operation_revision != self.operation_revision
            ):
                raise ConsoleOperationError("activation_cancelled_by_operator")
            # This records the already-authorized R$50 ceiling; it never resumes.
            ready = self.backend("ready")
            if not ready.get("paused", True):
                raise ConsoleOperationError("monthly_budget_requires_current_paused_policy")
            return self.backend(
                "ops/waha/monthly-budget",
                payload={
                    "confirmed_scope": confirmed_scope,
                    "monthly_limit_brl": 50,
                    "control_revision": ready.get("control_revision"),
                    "authority_revision": ready.get("authority_revision"),
                },
            )

    def conversations(self):
        with self.database() as c:
            return [
                dict(r)
                for r in c.execute(
                    "SELECT ids.opaque_id AS id,v.customer_address,MAX(m.created_at) AS last_at,"
                    "COUNT(m.id) AS messages,COALESCE(a.paused,0) AS paused,"
                    "COALESCE(h.active,0) AS handoff FROM conversations v "
                    "JOIN conversation_operation_ids ids ON ids.conversation_id=v.id "
                    "LEFT JOIN messages m ON m.conversation_id=v.id "
                    "LEFT JOIN conversation_automation_controls a ON a.conversation_id=v.id "
                    "LEFT JOIN conversation_handoffs h ON h.conversation_id=v.id "
                    "WHERE v.provider='waha' GROUP BY v.id ORDER BY last_at DESC LIMIT 100"
                )
            ]

    @property
    def trace_scopes(self):
        return [*self.config.get("parent_scopes", []), self.scope]

    def messages(self, opaque_id):
        if not re.fullmatch(r"[a-f0-9]{32}", opaque_id):
            raise ConsoleOperationError("conversation_not_found")
        with self.database() as c:
            rows = [
                dict(r)
                for r in c.execute(
                    "SELECT m.id,m.direction,m.body,m.created_at,"
                    "m.in_reply_to_message_id AS reply_to,"
                    "d.state AS delivery,d.status_conflict,g.latency_ms,"
                    "g.input_tokens,g.output_tokens,g.provider AS model_provider,g.model,"
                    "g.estimated_cost_microusd,d.safe_error_code AS delivery_block_reason,"
                    "d.attempt_count AS delivery_attempts "
                    "FROM messages m JOIN conversation_operation_ids ids "
                    "ON ids.conversation_id=m.conversation_id "
                    "LEFT JOIN outbound_deliveries d ON d.outbound_message_id=m.id "
                    "LEFT JOIN generation_metrics g "
                    "ON g.inbound_message_id=m.in_reply_to_message_id "
                    "AND g.attempt_number=(SELECT MAX(g2.attempt_number) "
                    "FROM generation_metrics g2 "
                    "WHERE g2.inbound_message_id=g.inbound_message_id) "
                    "WHERE ids.opaque_id=? ORDER BY m.id DESC LIMIT 200",
                    (opaque_id,),
                )
            ]
        with self.versions.connect() as c:
            scopes = self.trace_scopes
            traces = {
                r[0]: json.loads(r[1])
                for r in c.execute(
                    "SELECT inbound_id,data FROM reply_traces WHERE scope IN ("
                    + ",".join("?" for _ in scopes)
                    + ") ORDER BY CASE WHEN scope=? THEN 1 ELSE 0 END,rowid",
                    [*scopes, self.scope],
                )
            }
        for row in rows:
            row["trace"] = traces.get(row["reply_to"])
        return list(reversed(rows))

    def _reconciliation_rows(self):
        with self.database() as c:
            rows = [
                dict(r)
                for r in c.execute(
                    "SELECT d.id,d.state,d.recipient_address,d.provider_channel_id,"
                    "d.safe_error_code,d.created_at,i.provider_message_id AS inbound_provider_id "
                    "FROM outbound_deliveries d JOIN messages o ON o.id=d.outbound_message_id "
                    "JOIN messages i ON i.id=o.in_reply_to_message_id "
                    "WHERE d.provider='waha' AND d.state IN ('unknown','sending') "
                    "AND d.first_submission_at IS NOT NULL ORDER BY d.id DESC LIMIT 100"
                )
            ]
        for row in rows:
            row["intent"] = hmac.new(
                self.values["WAHA_JOURNAL_KEY"].encode(),
                encoded(
                    [
                        "waha",
                        row["provider_channel_id"],
                        row["inbound_provider_id"],
                        "service_response",
                    ]
                ),
                hashlib.sha256,
            ).hexdigest()
        return rows

    def pending_reconciliations(self):
        rows = self._reconciliation_rows()
        if not rows:
            return []
        _, authority = self.safety_snapshot()
        return [
            {
                "id": row["id"],
                "state": row["state"],
                "at": row["created_at"],
                "causal_receipt": authority["intents"].get(row["intent"], {}).get("outcome")
                == "accepted",
            }
            for row in rows
        ]

    def reconcile(self, delivery_id):
        """Find the previously witnessed acceptance; never submit or infer one."""
        with self.lock:
            row = next((r for r in self._reconciliation_rows() if r["id"] == delivery_id), None)
            if row is None:
                raise ConsoleOperationError("reconciliation_not_pending")
            _, authority = self.safety_snapshot()
            intent = authority["intents"].get(row["intent"], {})
            if intent.get("outcome") != "accepted" or not intent.get("acceptance"):
                raise ConsoleOperationError("causal_acceptance_receipt_required")
            self.verify()
            response = self.api.request(
                "GET",
                "/api/default/chats/"
                + quote(row["recipient_address"], safe="")
                + "/messages?downloadMedia=false&limit=100",
            )
            if response.status_code != 200 or not isinstance(response.json(), list):
                raise ConsoleOperationError("reconciliation_evidence_unavailable")
            matches = [
                message["id"]
                for message in response.json()
                if isinstance(message, dict)
                and isinstance(message.get("id"), str)
                and message.get("fromMe") is True
                and hmac.compare_digest(
                    hashlib.sha256(message["id"].encode()).hexdigest(), intent["acceptance"]
                )
            ]
            if len(matches) != 1:
                raise ConsoleOperationError("causal_acceptance_message_not_found")
            return self.backend(
                "ops/waha/reconcile",
                payload={"intent": row["intent"], "provider_message_id": matches[0]},
                timeout=20,
            )

    def summary(self):
        result = {
            "provider": "WAHA",
            "mode": self.config["mode"],
            "scope": self.scope,
            "operation_revision": self.operation_revision,
            "connection": self.session(),
            "participant": self.config["participant"],
            "backend": False,
            "backend_available": False,
            "active": False,
            "paused": True,
            "calls_reserved": None,
            "token_reservation": None,
            "cost_reservation_microusd": None,
            "test_intents": None,
            "test_expires_at": None,
            "unresolved_model_call": None,
            "unresolved_submissions": None,
            "conversation_records_available": False,
            "persistent_policy": None,
            "monthly_ai_budget": None,
            "commercial_ready": False,
            "commercial_risk_exception": bool(
                (self.config.get("risk_authorization") or {}).get(
                    "commercial_supervised_authorized"
                )
            ),
            "commercial_blockers": ["AUD-01", "AR-02"],
            "errors": [],
            "knowledge_version": self.versions.get()["id"],
            "emergency_latched": self.versions.setting("emergency_latched", False),
        }
        try:
            ready = self.backend("ready", timeout=6)
            result.update(
                backend_available=True,
                backend=bool(ready.get("ingress")),
                paused=ready.get("paused", True),
                active=bool(ready.get("egress")),
                calls_reserved=ready.get("calls_reserved"),
                token_reservation=ready.get("token_reservation"),
                cost_reservation_microusd=ready.get("cost_reservation_microusd"),
                test_expires_at=ready.get("test_expires_at"),
                test_intents=ready.get("test_intents"),
                unresolved_model_call=ready.get("unresolved_model_call"),
                generation_available=ready.get("generation_available"),
                persistent_policy=ready.get("persistent_policy"),
                monthly_ai_budget=ready.get("monthly_ai_budget"),
                operation_limits=ready.get("operation_limits"),
                openai_configured=ready.get("openai_configured", False),
            )
            if ready.get("error"):
                result["errors"].append(ready["error"])
        except ConsoleOperationError as e:
            result["errors"].append(e.code)
        if any(
            result[k] is None
            for k in (
                "calls_reserved",
                "token_reservation",
                "cost_reservation_microusd",
                "test_intents",
            )
        ):
            try:
                entries, authority = self.safety_snapshot()
                reservations = [e for e in entries if e["kind"] == "reserve"]
                unresolved = False
                for entry in entries:
                    if entry["kind"] == "reserve":
                        unresolved = True
                    elif entry["kind"] == "settle":
                        unresolved = not entry["known"]
                result.update(
                    calls_reserved=len(reservations),
                    token_reservation=sum(e["tokens"] for e in reservations),
                    cost_reservation_microusd=sum(e["microusd"] for e in reservations),
                    test_expires_at=authority["deadline"],
                    test_intents=len(authority["intents"]),
                    unresolved_model_call=unresolved,
                    unresolved_submissions=sum(
                        v["outcome"] == "unknown" for v in authority["intents"].values()
                    ),
                    persistent_policy=None
                    if not authority.get("persistent_policy")
                    else {
                        **{
                            k: authority["persistent_policy"][k]
                            for k in ("id", "scope", "caps", "approved_at")
                        },
                        "revoked": authority.get("policy_revoked", False),
                    },
                    operation_limits=(authority.get("persistent_policy") or {}).get("caps"),
                    monthly_ai_budget=None
                    if not authority.get("monthly_budget")
                    else {
                        "currency": "BRL",
                        "period": "período não verificado",
                        "limit_microbrl": authority["monthly_budget"]["limit_microbrl"],
                        "reserved_microbrl": None,
                        "remaining_microbrl": None,
                        "billing_actual_microbrl": None,
                        "available": False,
                        "block_reason": "backend_unavailable",
                    },
                    usage_source="authenticated_local_records_backend_stopped"
                    if not result["backend_available"]
                    else "authenticated_local_records",
                )
            except Exception:
                result["errors"].append("local_usage_unverified")
        try:
            with self.database() as c:
                for direction, key, extra in (
                    ("inbound", "last_inbound", ""),
                    ("outbound", "last_reply", ""),
                    ("outbound", "last_delivered", " AND d.state IN ('delivered','read')"),
                ):
                    r = c.execute(
                        "SELECT m.body,m.created_at,d.state FROM messages m "
                        "LEFT JOIN outbound_deliveries d ON d.outbound_message_id=m.id "
                        "WHERE m.provider='waha' AND m.direction=?"
                        + extra
                        + " ORDER BY m.id DESC LIMIT 1",
                        (direction,),
                    ).fetchone()
                    result[key] = {"body": r[0], "at": r[1], "delivery": r[2]} if r else None
                result["conversation_records_available"] = True
                usage = c.execute(
                    "SELECT COUNT(*),COALESCE(SUM(input_tokens),0),COALESCE(SUM(output_tokens),0) "
                    "FROM generation_metrics WHERE provider='openai'"
                ).fetchone()
                result["usage"] = {
                    "attempts": usage[0],
                    "input_tokens": usage[1],
                    "output_tokens": usage[2],
                    "billed_cost": None,
                    "unavailable_reason": None,
                }
                unknown = c.execute(
                    "SELECT COUNT(*) FROM outbound_deliveries WHERE state='unknown'"
                ).fetchone()[0]
                result["unresolved_submissions"] = max(
                    unknown, result["unresolved_submissions"] or 0
                )
        except (sqlite3.Error, ConsoleOperationError):
            result["usage"] = {
                "attempts": None,
                "input_tokens": None,
                "output_tokens": None,
                "billed_cost": None,
                "unavailable_reason": "conversation_metrics_unavailable",
            }
            result["errors"].append("conversation_metrics_unavailable")
        result["operation_diagnostics"] = self.operation_diagnostics(result)
        result["continuous_operation"] = {
            "local_supported": True,
            "enabled": bool(result["persistent_policy"] and result["active"]),
            "authorized": bool(
                result["persistent_policy"] and not result["persistent_policy"]["revoked"]
            ),
            "independently_witnessed": False,
            "requirements": [
                {"code": code, "message": message, "validated": False}
                for code, message in (
                    ("AUD-01", "Comprovar proteção contra restauração conjunta das raízes."),
                    ("AR-02", "Validar a composição estrita no ambiente operacional."),
                    (
                        "independent_custody",
                        "Testemunha com administração e recuperação independentes; "
                        "custódia não validada.",
                    ),
                    (
                        "persistent_authority_policy",
                        "Implementar autorização persistente e revogável, "
                        "com limites configuráveis e histórico preservado.",
                    ),
                    (
                        "scalable_inventory",
                        "Adaptar o inventário externo para crescimento "
                        "sem perder deduplicação ou revogações.",
                    ),
                )
            ],
        }
        return result

    @staticmethod
    def operation_diagnostics(summary):
        """Explain observed gates without granting or changing any authority."""
        limits = {}
        blockers = []

        def blocked(code, message):
            blockers.append({"code": code, "message": message})

        # These describe checks in WahaSafetyJournal/LocalTestAuthority;
        # they are diagnostics, never an alternative configurable enforcement path.
        for name, field, maximum, code, label in (
            ("calls", "calls_reserved", 20, "calls_limit_reached", "chamadas"),
            ("intents", "test_intents", 20, "intents_limit_reached", "intenções"),
            ("tokens", "token_reservation", 500_000, "tokens_limit_reached", "tokens reservados"),
            (
                "reserved_microusd",
                "cost_reservation_microusd",
                1_000_000,
                "cost_limit_reached",
                "custo reservado",
            ),
        ):
            configured = (summary.get("operation_limits") or {}).get(
                "microusd" if name == "reserved_microusd" else name
            )
            if type(configured) is int and configured > 0:
                maximum = configured
            used = summary.get(field)
            used = used if type(used) is int and used >= 0 else None
            limits[name] = {
                "maximum": maximum,
                "used": used,
                "remaining": None if used is None else max(0, maximum - used),
            }
            if used is not None and used >= maximum:
                blocked(code, "Limite acumulado de " + label + " atingido.")
        deadline = summary.get("test_expires_at")
        policy = summary.get("persistent_policy")
        expired = (
            False
            if policy and not policy["revoked"]
            else (None if deadline is None else deadline <= time() * 1000)
        )
        if not summary["backend_available"]:
            blocked(
                "backend_unavailable",
                "Backend indisponível; respostas automáticas não estão liberadas.",
            )
        elif not summary["backend"]:
            blocked(
                "backend_not_ready",
                "Backend responde, mas não está pronto para processar mensagens.",
            )
        if summary["connection"].get("status") != "WORKING":
            blocked("whatsapp_disconnected", "WhatsApp desconectado ou com sessão interrompida.")
        elif not summary["connection"].get("identity_verified"):
            blocked(
                "identity_unverified", "A identidade da conta conectada ainda precisa ser validada."
            )
        if summary["emergency_latched"]:
            blocked(
                "emergency_latched",
                "Desligamento emergencial acionado; a autorização anterior não pode ser retomada.",
            )
        if policy and policy["revoked"]:
            blocked(
                "persistent_policy_revoked",
                "A autorização persistente foi revogada; "
                "exige novo aceite explícito de escopo e tetos.",
            )
        elif expired:
            blocked(
                "authorization_expired",
                "A janela autorizada terminou ou foi revogada; reconectar não renova o prazo.",
            )
        elif deadline is None and not policy:
            blocked(
                "authorization_unverified", "Não foi possível verificar o prazo de autorização."
            )
        if summary["paused"]:
            blocked(
                "automation_paused",
                "A automação está pausada; o pareamento pode permanecer conectado.",
            )
        if summary.get("executor_failure"):
            blocked(
                "executor_failure_requires_review_and_restart",
                "Um executor parou. Revise a falha e as entregas pendentes; "
                "reinicie o serviço pausado antes de retomar.",
            )
        if summary["unresolved_model_call"]:
            blocked(
                "unresolved_model_call",
                "Há chamada do modelo sem resultado conhecido; verificar antes de retomar.",
            )
        if summary["unresolved_submissions"]:
            blocked(
                "unknown_delivery_requires_reconciliation",
                "Há envio com resultado desconhecido; reconciliar sem reenviar.",
            )
        if any(limit["used"] is None for limit in limits.values()):
            blocked(
                "reservation_usage_unverified",
                "O consumo reservado não foi integralmente verificado.",
            )
        if not summary["active"] and not blockers:
            blocked("egress_not_enabled", "O backend ainda não confirmou autorização de saída.")
        return {
            "egress_enabled": summary["active"],
            "authorization_expired": expired,
            "maximum_window_minutes": None if policy else 60,
            "authorization_mode": "local_persistent" if policy else "temporary_window",
            "unresolved_model_call": summary["unresolved_model_call"],
            "unresolved_submissions": summary["unresolved_submissions"],
            "limits": limits,
            "blockers": blockers,
        }

    def safety_snapshot(self, *, check_database=False):
        import hmac

        from rj_studio_ai.waha_safety import _database_digest, _encoded

        entries, head = [], "0" * 64
        for i, line in enumerate(
            (self.root / ".local/b1/control/safety.jsonl").read_bytes().splitlines(), 1
        ):
            row = json.loads(line)
            unsigned = {k: row[k] for k in ("sequence", "prior", "entry")}
            mac = hmac.new(
                self.values["WAHA_JOURNAL_KEY"].encode(), _encoded(unsigned), hashlib.sha256
            ).hexdigest()
            if (
                row["sequence"] != i
                or row["prior"] != head
                or not hmac.compare_digest(mac, row["mac"])
            ):
                raise ConsoleOperationError("source_safety_integrity_failed")
            head = mac
            entries.append(row["entry"])
        witness = json.loads((self.root / ".local/b1/witness/head.json").read_text())
        if (
            witness != {"sequence": len(entries), "head": head}
            or not entries
            or entries[0] != {"kind": "scope", "digest": self.scope}
        ):
            raise ConsoleOperationError("source_authority_anchor_mismatch")
        authority = LocalTestAuthority(
            self.root / ".local/livia-test/ledger.jsonl",
            key=self.values["WAHA_JOURNAL_KEY"],
            scope=self.scope,
        ).read()
        if (head, len(entries)) != (authority["head"], authority["sequence"]):
            raise ConsoleOperationError("source_authority_anchor_mismatch")
        if check_database:
            if (self.root / ".local/b1/control/authority-faults.jsonl").exists():
                raise ConsoleOperationError("authority_fault_requires_reconciliation")
            with self.database() as c:
                if c.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                    raise ConsoleOperationError("source_database_integrity_failed")
                checkpoints = [e for e in entries if e["kind"] == "checkpoint"]
                if not checkpoints or _database_digest(c) != checkpoints[-1]["digest"]:
                    raise ConsoleOperationError("source_database_seal_mismatch")
        return entries, authority
