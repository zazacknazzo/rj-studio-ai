from pathlib import Path
from threading import RLock
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from rj_studio_ai.console import create_console_app
from rj_studio_ai.knowledge_versions import KnowledgeVersions

BASELINE = Path(__file__).parents[1] / "knowledge/rj_studio.yaml"
ORIGIN = {"Origin": "http://localhost", "Content-Type": "application/json"}


@pytest.fixture
def console(tmp_path):
    versions = KnowledgeVersions(tmp_path / "intelligence.db", BASELINE)
    calls = []
    runtime = SimpleNamespace(
        values={"WAHA_OPERATOR_TOKEN": "synthetic-operator-token-" + "x" * 32},
        versions=versions,
        scope="fixture-scope",
        lock=RLock(),
        operation_revision=0,
        close=lambda: None,
        qr=lambda: b"\x89PNG\r\n\x1a\nfixture-only",
        pause=lambda **kw: calls.append(("pause", kw)) or {"paused": True},
        connect=lambda **kw: calls.append(("connect", kw)) or {"status": "SCAN_QR_CODE"},
        activate=lambda **kw: calls.append(("activate", kw)) or {"active": True},
        verify=lambda: {"identity_verified": True},
        summary=lambda: {"provider": "WAHA", "paused": True, "source": "fixture-only"},
    )
    with TestClient(create_console_app(runtime), base_url="http://localhost") as client:
        yield client, runtime, calls


def sign_in(client, runtime):
    code = client.post(
        "/local/open", headers={"Authorization": "Bearer " + runtime.values["WAHA_OPERATOR_TOKEN"]}
    ).json()["code"]
    result = client.post("/admin/login", json={"code": code}, headers=ORIGIN)
    assert result.status_code == 200
    return {**ORIGIN, "X-Livia-CSRF": result.json()["csrf"]}, code


def test_qr_and_conversations_require_authentication(console):
    client, _, _ = console
    for path in (
        "/admin/qr",
        "/admin/summary",
        "/admin/conversations",
        "/admin/knowledge",
        "/admin/imports",
    ):
        assert client.get(path).status_code == 401
    assert client.get("/").status_code == 200
    assert client.get("/assets/console.js").status_code == 200
    assert "WAHA_OPERATOR_TOKEN" not in client.get("/assets/console.js").text


def test_one_time_login_and_strict_http_only_cookie(console):
    client, runtime, _ = console
    _, code = sign_in(client, runtime)
    cookie = client.cookies.get("livia_console")
    assert cookie
    assert client.post("/admin/login", json={"code": code}, headers=ORIGIN).status_code == 401
    assert client.get("/admin/session").status_code == 200
    client.cookies.clear()
    result = client.post(
        "/local/open", headers={"Authorization": "Bearer " + runtime.values["WAHA_OPERATOR_TOKEN"]}
    )
    result = client.post("/admin/login", json=result.json(), headers=ORIGIN)
    assert "HttpOnly" in result.headers["set-cookie"]
    assert "SameSite=strict" in result.headers["set-cookie"]


def test_csrf_cross_origin_and_host_rebinding_are_rejected(console):
    client, runtime, calls = console
    headers, _ = sign_in(client, runtime)
    assert client.post("/admin/action/connect", json={}, headers=ORIGIN).status_code == 403
    assert (
        client.post(
            "/admin/action/connect", json={}, headers={**headers, "Origin": "https://evil.example"}
        ).status_code
        == 403
    )
    assert client.get("/admin/qr", headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
    assert client.get("/", headers={"Host": "evil.example"}).status_code == 400
    assert not calls


def test_real_action_surface_has_no_arbitrary_send_and_qr_has_no_cache(console):
    client, runtime, calls = console
    headers, _ = sign_in(client, runtime)
    assert client.post("/admin/action/connect", json={}, headers=headers).status_code == 200
    assert calls == [("connect", {"reconnect": False})]
    assert (
        client.post("/admin/action/send", json={"text": "not allowed"}, headers=headers).status_code
        == 404
    )
    qr = client.get("/admin/qr")
    assert qr.status_code == 200 and qr.headers["content-type"] == "image/png"
    assert "no-store" in qr.headers["cache-control"]
    assert qr.headers["x-frame-options"] == "DENY"
    assert "frame-ancestors 'none'" in qr.headers["content-security-policy"]


def test_import_is_idempotent_and_does_not_publish(console):
    client, runtime, _ = console
    headers, _ = sign_in(client, runtime)
    export = {
        "questions": [{"id": "test", "label": "Progressiva"}],
        "submissions": [
            {"id": "synthetic", "responses": [{"questionId": "test", "answer": "confirmo"}]}
        ],
    }
    active = runtime.versions.get()
    for _ in range(2):
        result = client.post("/admin/imports/tally", json=export, headers=headers)
        assert result.status_code == 200 and result.json()["published"] is False
    assert len(client.get("/admin/imports").json()) == 1
    assert runtime.versions.get() == active


def test_publish_needs_confirmation_and_pauses_before_changing_pipeline(console):
    client, runtime, calls = console
    headers, _ = sign_in(client, runtime)
    active = runtime.versions.get()
    doc = active["document"]
    doc["personality"]["tone"] = "elegante"
    draft = client.post(
        "/admin/knowledge/save", json={"base": active["id"], "document": doc}, headers=headers
    ).json()
    request = {"version": draft["id"], "revision": active["revision"], "actor": "Responsável"}
    assert client.post("/admin/knowledge/publish", json=request, headers=headers).status_code == 409
    assert not calls
    result = client.post(
        "/admin/knowledge/publish", json={**request, "confirmed": True}, headers=headers
    )
    assert result.status_code == 200
    assert calls[0][0] == "pause"
    assert runtime.versions.get()["document"]["personality"]["tone"] == "elegante"


def test_oversized_write_does_not_execute(console):
    client, runtime, calls = console
    headers, _ = sign_in(client, runtime)
    result = client.post(
        "/admin/action/connect", content='{"x":"' + "a" * 600_001 + '"}', headers=headers
    )
    assert result.status_code == 413 and not calls


def test_handoff_release_requires_explicit_review_and_keeps_episode_binding(console):
    client, runtime, calls = console
    headers, _ = sign_in(client, runtime)
    runtime.backend = lambda path, **kw: calls.append((path, kw)) or {"handoff_active": False}
    opaque, episode = "a" * 32, "b" * 64
    path = f"/admin/conversations/{opaque}/release-handoff"
    payload = {"revision": 5, "episode": episode}
    assert client.post(path, json=payload, headers=headers).status_code == 409
    assert not calls
    result = client.post(path, json={**payload, "confirmed": True}, headers=headers)
    assert result.status_code == 200
    assert calls == [
        (f"ops/conversations/{opaque}/release-handoff", {"payload": {**payload, "confirmed": True}})
    ]
