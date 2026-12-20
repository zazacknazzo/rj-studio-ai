"""Strict YCloud contracts, real PostgreSQL, synthetic provider/witness/model/media only."""

import os

import pytest
import test_ycloud_audio as media
import test_ycloud_continuous as policy
import test_ycloud_live as live
from fastapi.testclient import TestClient
from test_ycloud_audio import audio as audio
from test_ycloud_commercial import commercial as commercial
from test_ycloud_continuous import continuous as continuous

from rj_studio_ai.livia_local.company_store import Settings, configuration
from rj_studio_ai.waha_safety import WahaSafetyError
from rj_studio_ai.ycloud_live import create_ycloud_app

psycopg = pytest.importorskip("psycopg")
pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="local PG only")


@pytest.fixture(autouse=True)
def channel(tmp_path, monkeypatch):
    from rj_studio_ai.livia_pg.cluster import credentials, owner, provision_db
    from rj_studio_ai.livia_pg.gateway import CompanyGate
    from rj_studio_ai.livia_pg.store import PgStore
    from rj_studio_ai.livia_pg.studio import (
        IntegrationSettings,
        Published,
        integrations,
        migrate_studio,
    )
    from rj_studio_ai.livia_pg.ycloud import migrate_channel

    folder = tmp_path / "database"
    dsn = provision_db(folder, "channel", migrate_channel)
    apps = []
    company = PgStore(
        provision_db(folder, "studio", migrate_studio),
        tmp_path / "A",
        "A",
        "simulation-A",
        Settings(**configuration()["A"]),
    )
    company.running = True
    profile = company.profile = Published(company, "Empresa A", True)
    integrations(company, IntegrationSettings(model=True, whatsapp=True, audio=True, revision=1))
    gate = CompanyGate(company, "A")

    def build(settings, **kwargs):
        # S3 tests drive executors manually without starting ASGI lifespans.
        for app in apps:
            if app.state.lease.closed:
                app.state.store.close()
        app = create_ycloud_app(settings, **kwargs, pg_dsn=dsn, profile=profile, gate=gate)
        apps.append(app)
        return app

    for module in (live, media, policy):
        monkeypatch.setattr(module, "create_ycloud_app", build)
    yield profile
    for app in apps:
        app.state.store.close()
        app.state.journal.close()
        app.state.lease.close()
    company.close()
    with owner() as db:
        for role in ("studio", "channel"):
            ident = psycopg.sql.Identifier(credentials(folder, role)[0])
            db.execute(psycopg.sql.SQL("DROP DATABASE {}").format(ident))
            db.execute(psycopg.sql.SQL("DROP ROLE {}").format(ident))


@pytest.mark.parametrize(
    "contract",
    [
        live.test_real_composition_dedup_memory_delivery_and_human_pause,
        live.test_opt_out_and_paused_restart_preserve_evidence,
        live.test_provider_lease_refuses_another_live_runtime,
        live.test_direct_sender_cannot_bypass_durable_authorization,
        live.test_legacy_and_alternate_compositions_are_closed,
        live.test_restart_discards_authorized_permit_and_preserves_attempt,
        live.test_unknown_delivery_is_not_recovered_or_retried,
        live.test_pause_can_commit_while_witness_is_answering,
        live.test_witness_ambiguity_never_reaches_http_or_recreates_permit,
    ],
    ids=lambda contract: contract.__name__,
)
def test_ycloud_store(tmp_path, contract):
    contract(tmp_path)


@pytest.mark.parametrize("outcome", ["timeout", "500", "malformed", "accepted"])
def test_submission(tmp_path, outcome):
    live.test_submission_is_never_repeated_after_any_external_attempt(tmp_path, outcome)


@pytest.mark.parametrize("phase", ["before_witness", "after_witness"])
@pytest.mark.parametrize(
    "change",
    [
        "global_pause",
        "opt_out",
        "authorization_expired",
        "handoff",
        "owner",
        "lease",
        "state",
        "revision",
        "conversation_pause",
        "status_conflict",
        "window",
        "provenance",
    ],
)
def test_permit(tmp_path, phase, change):
    live.test_transport_rechecks_policy_and_owner_before_http(tmp_path, phase, change)


def test_audio_channel(audio):
    media.test_audio_ack_is_unpaid_then_transcript_enters_model_history_and_delivers_once(audio)


@pytest.mark.parametrize("failure", ["download", "decode", "transcribe", "optout", "pause"])
def test_audio_failures(audio, failure):
    media.test_audio_failure_or_pause_never_repeats_paid_io_or_generates_placeholder(audio, failure)


def test_policy(continuous):
    policy.test_continuous_upgrade_after_expired_test_is_paused_and_budgeted(continuous)


def test_channel_uses_profile_and_checks_seal(tmp_path, channel):
    from rj_studio_ai.livia_pg.cluster import credentials, owner

    settings, app, generator, api = live.composition(tmp_path)
    client = TestClient(app)
    assert client.post("/ops/activate", headers=policy.AUTH).status_code == 200
    assert live.post(client, live.event()).status_code == 204
    live.process_ready(app)
    assert generator.contexts[0].knowledge_version == channel.snapshot()["id"]
    assert not settings.salon_knowledge_versions_path.exists()
    assert not (settings.ycloud_state / "conversations.db").exists()
    with owner(credentials(tmp_path / "database", "channel")[0]) as db:
        assert db.execute("SELECT count(*) FROM livia_channel_traces").fetchone() == (1,)
        db.execute("UPDATE messages SET body='alterado' WHERE direction='inbound'")
    with pytest.raises(WahaSafetyError, match="restore_or_tamper"):
        app.state.store.claim_next_delivery(provider="ycloud")
    assert not api.sent


def test_signature_channel_and_recovery_gates(tmp_path):
    _, app, generator, api = live.composition(tmp_path)
    client = TestClient(app)
    assert client.post("/ops/continuity", headers=policy.AUTH, json={}).status_code == 409
    signed = live.wire(live.event())
    response = client.post(
        "/webhooks/ycloud",
        content=signed.body + b" ",
        headers={**signed.headers, "content-type": "application/json"},
    )
    assert response.status_code == 403
    for altered in ({"wabaId": "other"}, {"to": "+15550007777"}, {"from": "+15550009999"}):
        assert live.post(client, live.event(**altered)).status_code == 204
    with app.state.store._connect() as db:
        assert db.execute("SELECT count(*) FROM inbound_event_receipts").fetchone() == (0,)
    assert not generator.contexts and not api.sent


def test_channel_cannot_double_as_simulator(tmp_path):
    from rj_studio_ai.livia_pg.cluster import dsn_for, provision_db
    from rj_studio_ai.livia_pg.driver import migrate, open_store_session
    from rj_studio_ai.persistence import PersistenceUnavailable

    folder = tmp_path / "database"
    with pytest.raises(PersistenceUnavailable):
        provision_db(folder, "channel", migrate)
    with pytest.raises(PersistenceUnavailable):
        open_store_session(dsn_for(folder, "channel"))


def test_restart_refuses_unreviewed_pending_delivery(tmp_path):
    settings, app, generator, api = live.composition(tmp_path)
    client = TestClient(app)
    assert client.post("/ops/activate", headers=policy.AUTH).status_code == 200
    assert live.post(client, live.event()).status_code == 204
    live.process_ready(app)
    with app.state.store._connect() as db:
        assert db.execute("SELECT state FROM outbound_deliveries").fetchall() == [("pending",)]
    app.state.journal.close()
    app.state.lease.close()
    restarted = live.create_ycloud_app(
        settings, witness=live.Witness(), generator=generator, api=api
    )
    result = TestClient(restarted).post("/ops/activate", headers=policy.AUTH)
    assert result.status_code == 409
    assert result.json()["detail"] == "pending_delivery_requires_review"
    assert not api.sent and not restarted.state.store.active()


def test_direct_pg_composition_requires_bound_gate(channel):
    from rj_studio_ai.livia_pg.gateway import CompanyGate

    for profile, gate in ((channel, None), (object(), CompanyGate(channel.store, "A"))):
        with pytest.raises(ValueError, match="pilot_company_gate_required"):
            create_ycloud_app(pg_dsn="invalid", profile=profile, gate=gate)
