"""Provider selection within the existing private console, preserving its intelligence UI."""

import json
import os
import sqlite3
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from time import sleep

import httpx

from rj_studio_ai.console_runtime import ConsoleOperationError, ConsoleRuntime


class ProviderConsoleRuntime(ConsoleRuntime):
    def __init__(self, *args, ycloud_config=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.ycloud_path = Path(ycloud_config or os.environ["YCLOUD_RUNTIME_CONFIG"])
        self.ycloud = json.loads(self.ycloud_path.read_text())
        self.config = {
            **self.config,
            "parent_scopes": list(
                dict.fromkeys([*self.config.get("parent_scopes", []), super().scope])
            ),
        }

    @property
    def selected_provider(self):
        return self.versions.setting("selected_provider", "waha")

    @property
    def scope(self):
        if hasattr(self, "ycloud") and self.selected_provider == "ycloud":
            try:
                return self.backend("ready")["scope"]
            except ConsoleOperationError:
                return "ycloud-unavailable"
        return super().scope

    def backend(self, path, *, payload=None, timeout=8):
        if self.selected_provider != "ycloud":
            return super().backend(path, payload=payload, timeout=timeout)
        try:
            with httpx.Client(trust_env=False) as c:
                r = c.request(
                    "POST" if payload is not None else "GET",
                    "http://127.0.0.1:8002/" + path,
                    json=payload,
                    headers={"Authorization": "Bearer " + self.ycloud["waha_operator_token"]},
                    timeout=timeout,
                    follow_redirects=False,
                )
            if r.status_code != 200:
                raise ConsoleOperationError("ycloud_operation_denied")
            return r.json()
        except (httpx.HTTPError, ValueError):
            raise ConsoleOperationError("ycloud_backend_unavailable") from None

    def providers(self):
        return {
            "selected": self.selected_provider,
            "providers": [
                {
                    "id": "ycloud",
                    "name": "YCloud",
                    "role": "Oficial · principal",
                    "available": True,
                },
                {
                    "id": "telnyx",
                    "name": "Telnyx",
                    "role": "Oficial · alternativa futura",
                    "available": False,
                    "reason": "Provisionamento e gates Telnyx pendentes",
                },
                {
                    "id": "waha",
                    "name": "WAHA",
                    "role": "Alternativa temporária",
                    "available": not (self.root / ".local/b1/control/provider-retired").exists(),
                },
            ],
        }

    def select_provider(self, provider):
        with self.lock:
            if provider == self.selected_provider:
                return self.providers()
            if provider != "ycloud":
                raise ConsoleOperationError("provider_requires_verified_cutover")
            # An installed marker follows the stopped, durably paused WAHA source.
            if not (self.root / ".local/b1/control/provider-retired").exists():
                raise ConsoleOperationError("pause_and_retire_waha_before_ycloud")
            try:
                with httpx.Client(trust_env=False, timeout=1) as c:
                    c.get("http://127.0.0.1:8001/health")
            except httpx.ConnectError:
                pass
            except httpx.HTTPError:
                raise ConsoleOperationError("previous_provider_stop_unverified") from None
            else:
                raise ConsoleOperationError("previous_provider_still_running")
            self.versions.set_setting("selected_provider", "ycloud")
            self.operation_revision += 1
            return self.providers()

    def ensure_backend(self):
        if self.selected_provider != "ycloud":
            return super().ensure_backend()
        try:
            return self.backend("ready")
        except ConsoleOperationError:
            log = self.ycloud_path.parent / "backend.log"
            with log.open("ab") as output:
                os.chmod(log, 0o600)
                subprocess.Popen(
                    [
                        sys.executable,
                        "-m",
                        "uvicorn",
                        "rj_studio_ai.ycloud_live:create_ycloud_app",
                        "--factory",
                        "--host",
                        "127.0.0.1",
                        "--port",
                        "8002",
                        "--no-access-log",
                    ],
                    cwd=self.repo,
                    env={
                        **os.environ,
                        "YCLOUD_RUNTIME_CONFIG": str(self.ycloud_path),
                        "PYTHONPATH": str(self.repo / "src"),
                    },
                    stdout=output,
                    stderr=output,
                    stdin=subprocess.DEVNULL,
                    start_new_session=True,
                )
            for _ in range(40):
                try:
                    return self.backend("ready")
                except ConsoleOperationError:
                    sleep(0.25)
            raise ConsoleOperationError("ycloud_backend_start_failed") from None

    def connect(self, reconnect=False):
        if self.selected_provider != "ycloud":
            return super().connect(reconnect=reconnect)
        self.ensure_backend()
        return self.verify()

    def verify(self):
        if self.selected_provider != "ycloud":
            return super().verify()
        self.ensure_backend()
        return self.backend("ops/test", payload={})

    def pause(self, emergency=False):
        if self.selected_provider != "ycloud":
            return super().pause(emergency=emergency)
        self.operation_revision += 1
        return self.backend("ops/emergency" if emergency else "ops/pause", payload={})

    def activate(self, **kwargs):
        if self.selected_provider != "ycloud":
            return super().activate(**kwargs)
        if kwargs.get("expected_operation_revision") not in (None, self.operation_revision):
            raise ConsoleOperationError("activation_cancelled_by_operator")
        return self.backend("ops/activate", payload={})

    def configure_monthly_budget(self, *, confirmed_scope, operation_revision):
        if self.selected_provider != "ycloud":
            return super().configure_monthly_budget(
                confirmed_scope=confirmed_scope, operation_revision=operation_revision
            )
        with self.lock:
            if (
                confirmed_scope != self.scope
                or type(operation_revision) is not int
                or operation_revision != self.operation_revision
            ):
                raise ConsoleOperationError("activation_cancelled_by_operator")
            ready = self.backend("ready")
            return self.backend(
                "ops/monthly-budget",
                payload={
                    "confirmed_scope": confirmed_scope,
                    "control_revision": ready["control_revision"],
                },
            )

    def configure(self, phone, participant, mode, **kwargs):
        if self.selected_provider != "ycloud":
            return super().configure(phone, participant, mode, **kwargs)
        if (
            phone != self.ycloud["ycloud_phone"]
            or participant not in self.ycloud["ycloud_participants"]
            or mode != "private"
        ):
            raise ConsoleOperationError("ycloud_only_authorized_private_scope")
        return {"configured": True, "paused": self.backend("ready")["paused"]}

    def disconnect(self):
        if self.selected_provider != "ycloud":
            return super().disconnect()
        return self.pause()  # Never deregister or disconnect the Business App.

    def database(self):
        if self.selected_provider != "ycloud":
            return super().database()
        path = Path(self.ycloud["ycloud_state"]) / "conversations.db"
        c = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=3)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA query_only=ON")
        return c

    def conversations(self):
        if self.selected_provider != "ycloud":
            return super().conversations()
        with self.database() as c:
            return [
                dict(r)
                for r in c.execute(
                    "SELECT ids.opaque_id AS id,v.customer_address,v.provider,"
                    "MAX(m.created_at) AS last_at,"
                    "COUNT(m.id) AS messages,COALESCE(a.paused,0) AS paused,"
                    "COALESCE(h.active,0) AS handoff FROM conversations v "
                    "JOIN conversation_operation_ids ids ON ids.conversation_id=v.id "
                    "LEFT JOIN messages m ON m.conversation_id=v.id "
                    "LEFT JOIN conversation_automation_controls a ON a.conversation_id=v.id "
                    "LEFT JOIN conversation_handoffs h ON h.conversation_id=v.id "
                    "GROUP BY v.id ORDER BY last_at DESC LIMIT 100"
                )
            ]

    def pending_reconciliations(self):
        if self.selected_provider != "ycloud":
            return super().pending_reconciliations()
        return []  # Unknown YCloud outcomes require provider evidence, never a resend control.

    def summary(self):
        if self.selected_provider != "ycloud":
            return {**super().summary(), "provider_management": self.providers()}
        available = True
        try:
            ready = self.backend("ready")
        except ConsoleOperationError:
            available = False
            ready = {
                "paused": True,
                "egress": False,
                "calls_reserved": None,
                "token_reservation": None,
                "cost_reservation_microusd": None,
                "unresolved_model_call": None,
                "scope": "ycloud-unavailable",
                "test_expires_at": self.ycloud["ycloud_authorized_until"],
                "operation_mode": self.ycloud.get("ycloud_operation_mode", "private"),
                "knowledge_version": self.versions.get()["id"],
            }
        result = {
            **ready,
            "provider": "YCloud",
            "mode": "private",
            "backend": available,
            "backend_available": available,
            "active": ready["egress"],
            "operation_revision": self.operation_revision,
            "connection": {
                "status": "WORKING" if available else "UNAVAILABLE",
                "number": self.ycloud["ycloud_phone"],
                "expected_number": self.ycloud["ycloud_phone"],
                "identity_verified": available,
                "coexistence": True,
            },
            "participant": self.ycloud["ycloud_participants"][0],
            "conversation_records_available": True,
            "commercial_risk_exception": ready.get("operation_mode") == "continuous",
            "emergency_latched": (ready.get("persistent_policy") or {}).get("revoked", False),
            "persistent_policy": ready.get("persistent_policy"),
            "monthly_ai_budget": ready.get("monthly_ai_budget"),
            "errors": [] if available else ["ycloud_backend_unavailable"],
            "test_intents": None,
            "provider_management": self.providers(),
            "test_expires_at": None
            if ready.get("test_expires_at") is None
            else int(datetime.fromisoformat(ready["test_expires_at"]).timestamp() * 1000),
        }
        with self.database() as c:
            for name, condition in (
                ("last_inbound", "m.direction='inbound'"),
                ("last_reply", "m.direction='outbound'"),
                ("last_delivered", "d.state IN ('delivered','read')"),
            ):
                r = c.execute(
                    "SELECT m.body,m.created_at AS at,d.state AS delivery "
                    "FROM messages m LEFT JOIN outbound_deliveries d "
                    "ON d.outbound_message_id=m.id WHERE m.provider='ycloud' AND "
                    + condition
                    + " ORDER BY m.id DESC LIMIT 1"
                ).fetchone()
                result[name] = dict(r) if r else None
            result["unresolved_submissions"] = c.execute(
                "SELECT COUNT(*) FROM outbound_deliveries WHERE provider='ycloud' "
                "AND state IN ('sending','unknown')"
            ).fetchone()[0]
            result["test_intents"] = c.execute(
                "SELECT COUNT(*) FROM outbound_deliveries WHERE provider='ycloud'"
            ).fetchone()[0]
            usage = c.execute(
                "SELECT SUM(g.input_tokens),SUM(g.output_tokens) FROM generation_metrics g "
                "JOIN messages m ON m.id=g.inbound_message_id WHERE m.provider='ycloud'"
            ).fetchone()
            result["usage"] = {"input_tokens": usage[0], "output_tokens": usage[1]}
        result["operation_diagnostics"] = self.operation_diagnostics(result)
        if ready.get("operation_mode") == "continuous":
            # Legacy diagnostics describe lifetime test caps; these are monthly.
            monthly = result["monthly_ai_budget"] or {}
            blockers = [
                b
                for b in result["operation_diagnostics"]["blockers"]
                if b["code"]
                not in {
                    "calls_limit_reached",
                    "intents_limit_reached",
                    "tokens_limit_reached",
                    "cost_limit_reached",
                }
            ]
            if not monthly.get("available"):
                blockers.append(
                    {
                        "code": monthly.get("block_reason")
                        or "monthly_budget_configuration_required",
                        "message": "Novas chamadas de IA bloqueadas pelo controle mensal.",
                    }
                )
            used = monthly.get("models_reserved")
            result["operation_diagnostics"].update(
                authorization_mode="continuous_allowlist",
                maximum_window_minutes=None,
                limits={
                    "calls": {
                        "maximum": 1000,
                        "used": used,
                        "remaining": None if used is None else max(0, 1000 - used),
                    }
                },
                blockers=blockers,
            )
            result["continuous_operation"] = {
                "enabled": result["active"],
                "requirements": [
                    {"message": "Inicialização e recuperação no Acer ainda precisam de validação."}
                ],
            }
        return result
