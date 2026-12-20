import sqlite3
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Event
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from test_ycloud_live import (
    CUSTOMER,
    OPERATOR,
    SENDER,
    WABA,
    composition,
    event,
    post,
    process_ready,
)

from rj_studio_ai.generation import GeneratedReply
from rj_studio_ai.operational_status import ObservedGenerator
from rj_studio_ai.ycloud_console import ProviderConsoleRuntime

AUTH = {"Authorization": "Bearer " + OPERATOR}


def close(app):
    app.state.journal.close()
    app.state.lease.close()


def test_ready_distinguishes_healthy_generation_from_manual_pause_and_unknown_usage(tmp_path):
    _, app, original, _ = composition(tmp_path)
    client = TestClient(app)
    journal = app.state.journal
    started, finish = Event(), Event()

    def generate(message, **kwargs):
        journal.reserve(input_tokens=1, output_tokens=1)
        started.set()
        assert finish.wait(10)
        journal.settle(known=True)
        return GeneratedReply.from_reply_text("Resposta sintética.")

    original.generate = generate
    try:
        initial = client.get("/ready", headers=AUTH).json()
        assert initial["paused"] and initial["operational_state"] == "manual_pause"
        assert initial["connection_diagnostics"]["business_number_validated"] is None
        assert client.post("/ops/activate", headers=AUTH).status_code == 200
        assert post(client, event()).status_code == 204
        with ThreadPoolExecutor(max_workers=1) as pool:
            running = pool.submit(process_ready, app)
            assert started.wait(10)
            try:
                ready = client.get("/ready", headers=AUTH).json()
                assert ready["generation_in_progress"] and ready["unresolved_model_call"]
                assert not ready["paused"] and not ready["manual_paused"]
                assert ready["operational_state"] == "generating"
                assert not ready["operational_failure"]
                assert ready["connection_diagnostics"]["openai_available"] is None
            finally:
                finish.set()
            running.result(10)
        journal.reserve(input_tokens=1, output_tokens=1)
        unknown = client.get("/ready", headers=AUTH).json()
        assert unknown["operational_state"] == "operational_failure"
        assert unknown["unresolved_model_call"] and not unknown["paused"]
        assert client.post("/ops/pause", headers=AUTH).json()["paused"]
    finally:
        finish.set()
        close(app)


def test_account_probe_is_independent_of_backend_and_failure_is_sanitized(tmp_path):
    _, app, _, api = composition(tmp_path)
    client = TestClient(app)
    try:
        assert client.post("/ops/activate", headers=AUTH).status_code == 200
        good = client.get("/ready", headers=AUTH).json()
        assert good["connection_diagnostics"]["business_number_validated"] is True
        api.client = httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(401)))
        probe = client.post("/ops/test", headers=AUTH)
        assert probe.status_code == 503
        ready = client.get("/ready", headers=AUTH).json()
        assert ready["connection_diagnostics"]["backend_available"]
        assert ready["connection_diagnostics"]["business_number_validated"] is None
        assert ready["operational_state"] == "connection_lost"
        assert ready["connection_diagnostics"]["webhook_public_available"] is None
        assert ready["connection_diagnostics"]["cloudflare_available"] is None
    finally:
        close(app)


def test_human_text_survives_pause_resume_and_stale_customer_input_stays_suppressed(tmp_path):
    _, app, generator, api = composition(tmp_path)
    client = TestClient(app)
    try:
        assert client.post("/ops/activate", headers=AUTH).status_code == 200
        human = event(
            "whatsapp.smb.message.echoes",
            identity="human",
            text={"body": "A equipe confirmou avaliação na quarta."},
        )
        assert post(client, human).status_code == 204
        assert post(client, human).status_code == 204
        assert post(client, event(identity="during-human")).status_code == 204
        store = app.state.store
        inbound = store.get_generation(provider="ycloud", provider_message_id="wamid.during-human")
        opaque = store.automation_identifier(inbound.inbound_message_id)
        paused = store.get_automation_state(opaque)
        assert paused["paused"]
        assert not generator.contexts and not api.sent
        resumed = client.post(
            f"/ops/conversations/{opaque}/resume",
            headers=AUTH,
            json={"operation_id": uuid4().hex, "revision": paused["revision"]},
        )
        assert resumed.status_code == 200
        old = event(identity="delayed-old", sendTime=human["createTime"])
        assert post(client, old).status_code == 204
        assert process_ready(app) is None
        assert post(client, event(identity="fresh-after-human")).status_code == 204
        process_ready(app)
        assert len(generator.contexts) == 1
        assert any("A equipe confirmou" in turn.body for turn in generator.contexts[0].history)
        with store._connect() as c:
            assert c.execute("SELECT COUNT(*) FROM human_message_context").fetchone()[0] == 1
            assert c.execute("SELECT COUNT(*) FROM outbound_deliveries").fetchone()[0] == 1
        # Read-only context for an earlier inbound cannot see team text from its future.
        earlier = store.load_recent_context_history(
            inbound_message_id=inbound.inbound_message_id,
            maximum_age=timedelta(days=1),
            maximum_messages=20,
        )
        assert any("A equipe confirmou" in r.body for r in earlier.records)
    finally:
        close(app)


def test_observed_generator_clears_in_flight_when_model_fails():
    class Broken:
        def generate(self):
            raise ValueError("synthetic")

    observed = ObservedGenerator(Broken())
    with pytest.raises(ValueError, match="synthetic"):
        observed.generate()
    assert observed.in_flight == 0


def test_global_pause_and_restart_never_reactivate_unstarted_old_inbounds(tmp_path):
    from test_ycloud_live import API, Generator, Witness

    from rj_studio_ai.ycloud_live import create_ycloud_app

    settings, app, generator, _ = composition(tmp_path)
    client = TestClient(app)
    closed = False
    try:
        # An inbound received while boot-paused is retained as context only.
        post(client, event(identity="boot-paused"))
        assert client.post("/ops/activate", headers=AUTH).status_code == 200
        assert process_ready(app) is None
        post(client, event(identity="debouncing-before-pause"))
        assert client.post("/ops/pause", headers=AUTH).status_code == 200
        post(client, event(identity="received-during-pause"))
        stale = event(identity="late-after-resume")
        assert client.post("/ops/activate", headers=AUTH).status_code == 200
        post(client, stale)
        assert process_ready(app) is None
        assert not generator.contexts
        post(client, event(identity="queued-before-restart"))
        close(app)
        closed = True
        model = Generator()
        restarted = create_ycloud_app(settings, witness=Witness(), generator=model, api=API())
        try:
            reopened = TestClient(restarted)
            assert reopened.post("/ops/activate", headers=AUTH).status_code == 200
            assert process_ready(restarted) is None
            post(reopened, event(identity="new-after-restart"))
            process_ready(restarted)
            assert len(model.contexts) == 1
            with restarted.state.store._connect() as c:
                rows = c.execute(
                    "SELECT m.provider_message_id,p.state,p.attempt_count FROM messages m "
                    "JOIN message_processing p ON p.inbound_message_id=m.id "
                    "WHERE m.provider='ycloud' ORDER BY m.id"
                ).fetchall()
            assert all(state == "suppressed" and attempt == 0 for _, state, attempt in rows[:-1])
            assert rows[-1][1:] == ("completed", 1)
        finally:
            close(restarted)
    finally:
        if not closed:
            close(app)


def test_ycloud_unknown_is_visible_and_cannot_use_waha_reconciliation(tmp_path):
    _, app, _, api = composition(tmp_path)
    from rj_studio_ai.console_runtime import ConsoleOperationError
    from rj_studio_ai.delivery import OutboundDeliveryRunner

    client = TestClient(app)
    try:
        assert client.post("/ops/activate", headers=AUTH).status_code == 200
        post(client, event())
        process_ready(app)
        api.client = httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(500)))
        OutboundDeliveryRunner(app.state.store, app.state.sender, 1, provider="ycloud").run_once()

        class Runtime(ProviderConsoleRuntime):
            @property
            def selected_provider(self):
                return "ycloud"

            def database(self):
                c = sqlite3.connect(app.state.store._database_path)
                c.row_factory = sqlite3.Row
                return c

        runtime = object.__new__(Runtime)
        rows = runtime.pending_reconciliations()
        assert len(rows) == 1 and rows[0]["state"] == "unknown"
        assert not rows[0]["causal_receipt"] and rows[0]["diagnostic_only"]
        try:
            runtime.reconcile(rows[0]["id"])
        except ConsoleOperationError as error:
            assert str(error) == "ycloud_provider_evidence_required"
        else:
            raise AssertionError("Unknown result cannot be cleared without provider evidence")
        ready = client.get("/ready", headers=AUTH).json()
        assert ready["operational_state"] == "uncertain_delivery"
    finally:
        close(app)


def test_exact_ycloud_provider_evidence_reconciles_once_without_resend_or_counter_reset(tmp_path):
    from rj_studio_ai.delivery import OutboundDeliveryRunner

    _, app, _, api = composition(tmp_path)
    client = TestClient(app)
    try:
        assert client.post("/ops/activate", headers=AUTH).status_code == 200
        post(client, event())
        process_ready(app)
        api.client = httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(500)))
        result = OutboundDeliveryRunner(
            app.state.store, app.state.sender, 1, provider="ycloud"
        ).run_once()
        assert result.state.value == "unknown"
        store = app.state.store
        with store._connect() as c:
            delivery = c.execute(
                "SELECT d.id,d.submission_key,m.body FROM outbound_deliveries d "
                "JOIN messages m ON m.id=d.outbound_message_id"
            ).fetchone()
            with pytest.raises(sqlite3.IntegrityError):
                c.execute(
                    "UPDATE outbound_deliveries SET state='accepted',"
                    "provider_message_id='made-up',safe_error_code=NULL,"
                    "accepted_at=updated_at WHERE id=?",
                    (delivery[0],),
                )
        assert client.post("/ops/pause", headers=AUTH).status_code == 200
        store.witness.command = lambda *args, **kwargs: {"active": False}
        ready = client.get("/ready", headers=AUTH).json()
        evidence = {
            "id": "original-id",
            "externalId": delivery[1],
            "from": SENDER,
            "to": CUSTOMER,
            "wabaId": WABA,
            "type": "text",
            "text": {"body": delivery[2]},
            "status": "delivered",
        }
        requests = []
        response_body = dict(evidence)

        def get_message(request):
            requests.append(request)
            assert request.method == "GET"
            assert request.url.path == "/v2/whatsapp/messages/original-id"
            return httpx.Response(200, json=response_body)

        api.client = httpx.Client(transport=httpx.MockTransport(get_message))
        payload = {
            "confirmed": True,
            "provider_message_id": "original-id",
            "control_revision": ready["control_revision"],
        }
        for field, changed in (
            ("externalId", "other-intent"),
            ("from", CUSTOMER),
            ("to", SENDER),
            ("wabaId", "other-waba"),
            ("text", {"body": "different text"}),
            ("status", "failed"),
        ):
            response_body = {**evidence, field: changed}
            rejected = client.post(f"/ops/reconciliation/{delivery[0]}", headers=AUTH, json=payload)
            assert rejected.status_code == 409
            with store._connect() as c:
                assert c.execute("SELECT state FROM outbound_deliveries").fetchone()[0] == "unknown"
                assert (
                    c.execute("SELECT COUNT(*) FROM ycloud_reconciliation_evidence").fetchone()[0]
                    == 0
                )
        response_body = evidence
        settled = client.post(f"/ops/reconciliation/{delivery[0]}", headers=AUTH, json=payload)
        assert settled.status_code == 200, settled.text
        assert settled.json() == {
            "reconciled": True,
            "state": "delivered",
            "paused": True,
            "resubmitted": False,
        }
        with store._connect() as c:
            assert c.execute("SELECT state,attempt_count FROM outbound_deliveries").fetchone() == (
                "delivered",
                1,
            )
            assert c.execute("SELECT outcome FROM delivery_attempts").fetchone()[0] == "accepted"
            assert (
                c.execute("SELECT COUNT(*) FROM ycloud_reconciliation_evidence").fetchone()[0] == 1
            )
            with pytest.raises(sqlite3.IntegrityError):
                c.execute("DELETE FROM ycloud_reconciliation_evidence")
        assert (
            client.post(
                f"/ops/reconciliation/{delivery[0]}", headers=AUTH, json=payload
            ).status_code
            == 409
        )
        after = client.get("/ready", headers=AUTH).json()
        assert after["paused"] and after["calls_reserved"] == ready["calls_reserved"]
        assert len(requests) == 7
    finally:
        close(app)
