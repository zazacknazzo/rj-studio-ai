"""Exercise the panel, PG, signed workerd grants and a deliberately slow Responses call."""

import os
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from time import monotonic

import pytest
from fastapi.testclient import TestClient

pytest.importorskip("psycopg")
from inbox_lab import login
from test_luna_assistance import API, control, enable, form
from test_luna_channel import adapter, approved, publish
from test_pg_pilot import A, B, drain, post, read
from test_pg_pilot import salon as salon_fixture

salon = salon_fixture
pytestmark = pytest.mark.skipif(
    os.getenv("LIVIA_WORKER_TEST") != "1" or os.getenv("LIVIA_PG_TEST") != "1",
    reason="disposable PG + local workerd only",
)


@pytest.mark.parametrize(
    "interrupt", ["other", "mobile", "revoke", "price", "take", "logout", "correction"]
)
def test_slow_draft_is_not_a_company_lock(salon, interrupt, tmp_path):
    lab = salon
    calls = adapter(lab, "ok")
    enable(lab)
    if interrupt in {"other", "revoke"}:
        origin = str(lab.panel.base_url).rstrip("/")
        peer = TestClient(lab.ui, base_url=origin, headers={"Origin": origin})
        login(peer, *(tmp_path / "accounts" / "admin.txt").read_text().splitlines())
        account = next(
            u for u in peer.get("/api/admin").json()["users"] if u["email"] == "ana@aurora.test"
        )
        if interrupt == "other":
            peer.post(
                "/api/admin/company", json=dict(name="Maré", limit=10, paused=False, summary=False)
            ).raise_for_status()
            key = next(
                row["key"]
                for row in peer.get("/api/admin").json()["companies"]
                if row["name"] == "Maré"
            )
            peer.post(
                "/api/admin/user",
                json=dict(
                    company=key,
                    email="lia@mare.test",
                    role="operator",
                    active=True,
                    password=lab.password,
                ),
            ).raise_for_status()
            login(peer, "lia@mare.test", lab.password)
    for who, uid in ((A, "a"), (B, "b")):
        assert post(lab, who, uid, "Quero falar com uma pessoa") == 204
        drain(lab, 1)
    assert post(lab, A, "more", "Queria combinar o período") == 204
    drain(lab, 1)
    a = read(lab, search="período")["items"][0]["id"]
    b = next(chat["id"] for chat in read(lab)["items"] if chat["id"] != a)
    waiting = Event()
    resume = Event()
    infer = lab.model.infer

    def slow(*args):
        waiting.set()
        assert resume.wait(15), "provider held a reception lock"
        return infer(*args)

    lab.model.infer = slow
    request = form(lab, a)
    with ThreadPoolExecutor(3) as pool:
        inflight = pool.submit(lab.panel.post, API + "suggest", json=request)
        try:
            assert waiting.wait(7)
            now = monotonic()
            if interrupt == "mobile":
                assert (
                    pool.submit(post, lab, A, "echo", "Recebi", "smb.message.echoes").result(4)
                    == 204
                )
            elif interrupt == "correction":
                assert (
                    pool.submit(post, lab, A, "later", "Na verdade queria outro dia").result(4)
                    == 204
                )
            elif interrupt == "revoke":
                result = pool.submit(
                    peer.post, "/api/admin/user", json=dict(account, active=False)
                ).result(4)
                assert result.status_code == 200
            elif interrupt == "logout":
                assert (
                    pool.submit(lab.panel.post, "/api/logout", json={}).result(4).status_code == 200
                )
            elif interrupt == "price":
                pool.submit(publish, lab).result(4)
            else:
                if interrupt == "other":
                    isolated = pool.submit(
                        peer.post, "/api/inbox", json=dict(conversation=a)
                    ).result(4)
                    assert isolated.json() == dict(company="Maré", connected=False, operator=True)
                    assert peer.post(API + "suggest", json=request).status_code == 403
                target = a if interrupt == "take" else b
                pool.submit(control, lab, target, "take").result(4)
                assert read(lab, conversation=target)["chat"]["paused"]
                assert not read(lab, conversation=b)["suggestion"]
                assert lab.panel.post(API + "suggest", json=request).status_code == 409
            print("During model inference", interrupt, round((monotonic() - now) * 1000), "ms")
            assert not inflight.done()
        finally:
            resume.set()
        response = inflight.result(10)
    assert response.json() == {"ready": interrupt == "other"}, response.text[:140]
    assert not lab.sent
    assert len(calls) == (2 if interrupt == "other" else 1)
    assert lab.state.journal.calls == len(calls)
    status = lab.state.store.witness.command("status")
    assert status["models"] == len(calls) and not status["submissions"]
    assert not lab.state.journal.unresolved
    if interrupt in {"revoke", "logout"}:
        assert lab.panel.post("/api/inbox", json={}).status_code == 401
        login(lab.panel, "bia@aurora.test", lab.password)
    after = read(lab, conversation=a)
    assert bool(after["suggestion"]) == (interrupt == "other")
    if after["suggestion"]:
        assert after["suggestion"]["text"] == approved
    assert not read(lab, conversation=b)["suggestion"]
    if interrupt == "correction":
        assert after["items"][0]["text"] == "Na verdade queria outro dia"
        assert lab.panel.post(API + "suggest", json=request).status_code == 409
    else:
        assert not after.get("suggestible")
        assert lab.panel.post(API + "suggest", json=form(lab, a)).status_code == 409
    assert lab.state.store.witness.command("status")["models"] == len(calls)
