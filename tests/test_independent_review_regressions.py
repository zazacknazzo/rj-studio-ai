import sqlite3
from datetime import UTC, datetime, timedelta
from time import monotonic, sleep

import pytest
from fastapi.testclient import TestClient
from test_ycloud_batching import outbound_message
from test_ycloud_live import (
    OPERATOR,
    Generator,
    Witness,
    composition,
    event,
    owned_delivery,
    post,
    process_ready,
)

from rj_studio_ai.appointment_intake import plan_appointment_intake
from rj_studio_ai.delivery import OutboundDeliveryRunner
from rj_studio_ai.evaluation.suite import fixture_decision
from rj_studio_ai.persistence import DeliveryState
from rj_studio_ai.ycloud_live import create_ycloud_app

AUTH = {"Authorization": "Bearer " + OPERATOR}


def test_real_lifespan_trace_failure_is_visible_and_blocks_authority(tmp_path):
    settings, app, _, api = composition(tmp_path)

    def fail_trace(*args, **kwargs):
        raise sqlite3.OperationalError("synthetic intelligence database lock")

    app.state.processing.runner.responder._on_finalized = fail_trace
    with TestClient(app) as client:
        assert client.post("/ops/activate", headers=AUTH).status_code == 200
        assert post(client, event(identity="trace-failure")).status_code == 204
        deadline = monotonic() + 10
        while not app.state.processing._failed.is_set() and monotonic() < deadline:
            sleep(0.02)
        assert app.state.processing._failed.is_set()
        before = len(api.sent)
        assert post(client, event(identity="later")).status_code == 204
        ready = client.get("/ready", headers=AUTH).json()
        assert ready["operational_state"] == "operational_failure"
        assert ready["operational_failure"] and ready["executor_failure"]
        assert ready["executors"] == {"started": True, "processing": False, "outbound": True}
        assert not ready["runtime_ready"] and not ready["egress"]
        assert client.post("/ops/activate", headers=AUTH).status_code == 409
        assert (
            OutboundDeliveryRunner(
                app.state.store, app.state.sender, 1, provider="ycloud"
            ).run_once()
            is None
        )
        assert len(api.sent) == before <= 1
        with app.state.store._connect() as db:
            assert (
                db.execute(
                    "SELECT state FROM message_processing p JOIN messages m "
                    "ON m.id=p.inbound_message_id WHERE m.provider_message_id=?",
                    ("wamid.trace-failure",),
                ).fetchone()[0]
                == "completed"
            )
            assert (
                db.execute(
                    "SELECT state FROM message_processing p JOIN messages m "
                    "ON m.id=p.inbound_message_id WHERE m.provider_message_id=?",
                    ("wamid.later",),
                ).fetchone()[0]
                == "retryable"
            )
    # Recovery is a reviewed restart, never an automatic replay of completed work.
    reopened = create_ycloud_app(settings, witness=Witness(), generator=Generator(), api=api)
    with TestClient(reopened) as client:
        ready = client.get("/ready", headers=AUTH).json()
        assert ready["paused"] and not ready["egress"]
        assert ready["runtime_ready"] and not ready["executor_failure"]
        with reopened.state.store._connect() as db:
            assert (
                db.execute(
                    "SELECT state FROM message_processing p JOIN messages m "
                    "ON m.id=p.inbound_message_id WHERE m.provider_message_id=?",
                    ("wamid.trace-failure",),
                ).fetchone()[0]
                == "completed"
            )
            assert db.execute("SELECT count(*) FROM outbound_deliveries").fetchone()[0] == 1
        assert len(api.sent) == before


def test_outbound_worker_loss_blocks_processing_and_reactivation(tmp_path):
    _, app, _, api = composition(tmp_path)
    with TestClient(app) as client:
        client.post("/ops/activate", headers=AUTH).raise_for_status()
        app.state.outbound.stop()
        ready = client.get("/ready", headers=AUTH).json()
        assert ready["executor_failure"] and not ready["egress"]
        assert ready["executors"] == {"started": True, "processing": True, "outbound": False}
        assert client.post("/ops/activate", headers=AUTH).status_code == 409
        post(client, event(identity="after-outbound-loss"))
        assert app.state.processing.run_once() is None
        assert not api.sent


@pytest.mark.parametrize("unknown", [False, True])
def test_paused_correction_preserves_submitted_and_unknown_evidence(tmp_path, unknown):
    _, app, _, api = composition(tmp_path)
    try:
        claim, _ = owned_delivery(app)
        store = app.state.store
        assert store.authorize_delivery_submission(
            delivery_id=claim.delivery_id,
            owner_token=claim.owner_token,
            message=outbound_message(claim),
        )
        if unknown:
            assert store.finalize_delivery(
                delivery_id=claim.delivery_id,
                owner_token=claim.owner_token,
                outcome=DeliveryState.UNKNOWN,
                safe_error_code="synthetic_ambiguous",
            )
        client = TestClient(app)
        client.post("/ops/pause", headers=AUTH).raise_for_status()
        post(client, event(identity="suppressed-correction"))
        delivery = store.get_delivery(claim.delivery_id)
        assert delivery.state is (DeliveryState.UNKNOWN if unknown else DeliveryState.SENDING)
        assert delivery.first_submission_at is not None
        assert store.claim_next_delivery(provider="ycloud") is None
        assert not api.sent
    finally:
        app.state.journal.close()
        app.state.lease.close()


@pytest.mark.parametrize("restart", [False, True])
@pytest.mark.parametrize("intake", [False, True])
def test_paused_correction_never_releases_obsolete_unsubmitted_reply(tmp_path, restart, intake):
    settings, app, _, api = composition(tmp_path)
    client = TestClient(app)
    try:
        client.post("/ops/activate", headers=AUTH).raise_for_status()
        post(client, event(identity="prior", text={"body": "Quero progressiva"}))
        if intake:
            store = app.state.store
            candidate = store.list_pending_generations(
                now=datetime.now(UTC) + timedelta(seconds=3)
            )[0]
            message = store.load_recoverable_inbound_message(
                inbound_message_id=candidate.inbound_message_id
            )
            claim = store.claim_generation(message)
            assert claim.acquired
            update = plan_appointment_intake(
                fixture_decision(
                    intents=["appointment_interest"],
                    appointment_preferences=None,
                    reply_parts=[{"kind": "phrase", "phrase": "help"}],
                ),
                customer_message=message.body,
                prior=None,
            )
            assert store.complete_generation(
                inbound_message_id=claim.inbound_message_id,
                owner_token=claim.owner_token,
                reply_body="Qual serviço você gostaria de agendar?",
                appointment_intake=update,
                delivery_state=DeliveryState.PENDING,
            )
            prior_intake = store.get_appointment_intake(inbound_message_id=claim.inbound_message_id)
        else:
            assert process_ready(app) is not None
        client.post("/ops/pause", headers=AUTH).raise_for_status()
        post(client, event(identity="correction", text={"body": "Mudei de ideia, só corte"}))
        if restart:
            app.state.journal.close()
            app.state.lease.close()
            app = create_ycloud_app(settings, witness=Witness(), generator=Generator(), api=api)
            client = TestClient(app)
        client.post("/ops/activate", headers=AUTH).raise_for_status()
        assert (
            OutboundDeliveryRunner(
                app.state.store, app.state.sender, 1, provider="ycloud"
            ).run_once()
            is None
        )
        assert not api.sent
        if intake:
            assert (
                app.state.store.get_appointment_intake(inbound_message_id=claim.inbound_message_id)
                == prior_intake
            )
        with app.state.store._connect() as db:
            delivery = db.execute(
                "SELECT state,attempt_count,first_submission_at FROM outbound_deliveries"
            ).fetchone()
            assert delivery == ("cancelled", 0, None)
            assert (
                db.execute("SELECT count(*) FROM messages WHERE direction='inbound'").fetchone()[0]
                == 2
            )
            assert (
                db.execute(
                    "SELECT state FROM message_processing p JOIN messages m "
                    "ON m.id=p.inbound_message_id WHERE m.provider_message_id=?",
                    ("wamid.correction",),
                ).fetchone()[0]
                == "suppressed"
            )
        post(client, event(identity="fresh", text={"body": "Podemos continuar?"}))
        assert process_ready(app) is not None
        assert (
            OutboundDeliveryRunner(app.state.store, app.state.sender, 1, provider="ycloud")
            .run_once()
            .state.value
            == "accepted"
        )
        assert len(api.sent) == 1
    finally:
        app.state.journal.close()
        app.state.lease.close()
