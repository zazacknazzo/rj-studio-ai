import hashlib
import json
from threading import Event

import pytest
from fastapi.testclient import TestClient
from test_waha_b1 import CHAT, FixtureGenerator, settings

from rj_studio_ai.console_runtime import private_write
from rj_studio_ai.waha_live import build_waha_pipeline
from rj_studio_ai.waha_private_test import LocalTestAuthority, create_waha_private_test_app


@pytest.fixture
def supervised(tmp_path, monkeypatch):
    cfg = settings(tmp_path).model_copy(
        update={
            "waha_audience": "all_direct",
            "waha_operation_mode": "supervised",
            "waha_joint_rollback_accepted": True,
            "waha_public_account_authorized": True,
            "salon_knowledge_versions_path": tmp_path / "knowledge-versions.db",
        }
    )
    released = Event()
    released.set()
    generator = FixtureGenerator(Event(), released)
    monkeypatch.setattr("rj_studio_ai.waha_live.generator_from_settings", lambda _: generator)
    adapter, journal, *_ = build_waha_pipeline(cfg)
    path = tmp_path / "authority/runtime.json"
    LocalTestAuthority.prepare(
        path.parent / "ledger.jsonl",
        key=cfg.waha_journal_key,
        scope=journal.scope,
        head=journal.head,
        sequence=len(journal.entries),
        participant=hashlib.sha256(CHAT.encode()).hexdigest(),
        deadline=0,
        audience="all_direct",
        operation_mode="supervised",
        risk_authorization={
            "joint_rollback_accepted": True,
            "commercial_supervised_authorized": True,
            "source": "explicit-synthetic-approval",
        },
    )
    private_write(path, json.dumps({"scope": journal.scope}))
    journal.close()

    class FakeAPI:
        def __init__(self, **kwargs):
            pass

        def session_info(self):
            return {"status": "WORKING", "me": {"id": adapter.secondary}}

        def identities_for(self, number):
            return {number[1:] + "@c.us"}

        def request(self, *args, **kwargs):
            raise AssertionError("No submission in lifecycle tests")

    monkeypatch.setattr("rj_studio_ai.waha_live.WahaAPI", FakeAPI)
    return cfg, path, generator


def test_supervised_window_requires_explicit_scoped_exception_and_identity(supervised):
    cfg, path, generator = supervised
    headers = {"Authorization": "Bearer " + cfg.waha_operator_token}
    with TestClient(create_waha_private_test_app(cfg, cfg_path=path)) as client:
        denied = client.post(
            "/ops/waha/private-test/window",
            headers=headers,
            json={"minutes": 60, "acknowledge_joint_rollback": True},
        )
        assert denied.status_code == 409
        authorized = client.post(
            "/ops/waha/private-test/window",
            headers=headers,
            json={
                "minutes": 60,
                "acknowledge_joint_rollback": True,
                "commercial_supervised_authorized": True,
            },
        )
        assert authorized.status_code == 200 and authorized.json()["commercial_authorized"]
        assert client.post("/ops/resume", headers=headers).status_code == 200
        active = client.post("/ops/waha/activate", headers=headers)
        assert active.status_code == 200 and active.json()["scope"] == "temporary_supervised_waha"
        ready = client.get("/ready", headers=headers).json()
        assert ready["egress"] and ready["commercial_supervised_authorized"]
        assert ready["joint_rollback_protected"] is False
        assert client.post("/ops/waha/emergency", headers=headers).json()["killed"]
        # Emergency revokes the deadline; an old resume can no longer activate.
        assert client.post("/ops/resume", headers=headers).status_code == 200
        assert client.post("/ops/waha/activate", headers=headers).status_code == 409


def test_supervised_restart_is_paused_and_does_not_renew_window(supervised):
    cfg, path, _ = supervised
    headers = {"Authorization": "Bearer " + cfg.waha_operator_token}
    with TestClient(create_waha_private_test_app(cfg, cfg_path=path)) as client:
        deadline = client.post(
            "/ops/waha/private-test/window",
            headers=headers,
            json={
                "minutes": 60,
                "acknowledge_joint_rollback": True,
                "commercial_supervised_authorized": True,
            },
        ).json()["authorized_until"]
    with TestClient(create_waha_private_test_app(cfg, cfg_path=path)) as client:
        ready = client.get("/ready", headers=headers).json()
        assert ready["paused"] and not ready["egress"]
        assert ready["test_expires_at"] == deadline
