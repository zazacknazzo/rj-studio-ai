import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from rj_studio_ai.livia_local.companies import ORIGIN, create_companies
from rj_studio_ai.livia_local.company_store import CONTACTS, configuration


def headers(app, account):
    return {"Authorization": "Bearer " + app.state.accounts.tickets[account], "Origin": ORIGIN}


def test_membership_and_expiry(tmp_path):
    app = create_companies(tmp_path / "private")
    with TestClient(app, base_url=ORIGIN) as client:
        assert client.get("/api/state").status_code == 401
        for key in "ABC":
            for role in ("reader", "operator"):
                auth = headers(app, f"{key}-{role}")
                data = client.get("/api/state", headers=auth).json()
                assert data["company"] == "Empresa " + key
                assert data["writable"] == (role == "operator")
                assert client.get("/api/state?tenant=B", headers=auth).status_code == 401
                assert (
                    client.get(
                        "/api/state", headers={**auth, "X-Channel": "simulation-B"}
                    ).status_code
                    == 401
                )
        accounts = app.state.accounts
        auth = headers(app, "A-operator")
        member = accounts.members.pop("A-operator")
        assert client.get("/api/state", headers=auth).status_code == 401
        accounts.members["A-operator"] = replace(member, channel="simulation-B")
        assert client.get("/api/state", headers=auth).status_code == 401
        accounts.members["A-operator"] = member
        accounts.expires = 0
        assert client.get("/api/state", headers=auth).status_code == 401


def api(client, key, path="state", body=None, status=200, role="operator"):
    r = client.request(
        "GET" if body is None else "POST",
        "/api/" + path,
        headers=headers(client.app, f"{key}-{role}"),
        json=body,
    )
    assert r.status_code == status, r.text
    if status == 200:
        return r.json()


def incoming(client, key, marker, operation=None, **fields):
    return dict(
        action="customer",
        text=marker,
        operation=operation or uuid4().hex,
        admission=api(client, key)["admission"],
        **fields,
    )


def wait_for(client, key, size, index=0):
    end = time.monotonic() + 9
    while time.monotonic() < end:
        chat = api(client, key)["chats"][index]
        if len(chat["messages"]) >= size:
            return chat
        time.sleep(0.08)
    raise AssertionError(chat)


def switch(client, key, paused):
    return api(
        client, key, "automation", dict(paused=paused, admission=api(client, key)["admission"])
    )


def test_shared_phone_repeated_operation_and_private_destinations(tmp_path):
    app = create_companies(tmp_path / "demo")
    with TestClient(app, base_url=ORIGIN) as client:
        op = uuid4().hex
        cmds = {k: incoming(client, k, f"marca-{k} Qual o horário?", op) for k in "ABC"}
        api(client, "B", "action", cmds["A"], 409)
        api(client, "A", "action", dict(cmds["A"], tenant="B"), 422)
        api(client, "A", "action", cmds["A"], 403, "reader")
        with ThreadPoolExecutor(3) as pool:
            list(pool.map(lambda k: api(client, k, "action", cmds[k]), "ABC"))
        chats = {k: wait_for(client, k, 2) for k in "ABC"}
        for k, chat in chats.items():
            api(client, k, "action", cmds[k], 409)
            other = "A" if k != "A" else "B"
            foreign = chats[other]
            api(client, k, "action", incoming(client, k, "intruso", id=foreign["id"]), 409)
            api(
                client,
                k,
                "action",
                dict(
                    action="take", operation=uuid4().hex, id=foreign["id"], review=foreign["review"]
                ),
                409,
            )
            assert chat["messages"][0]["text"] == cmds[k]["text"]
            assert chat["messages"][1]["text"].endswith("17h." if k == "B" else "18h.")
            store = app.state.stores[k]
            assert store.customer(chat["id"]) == CONTACTS[0]
            with store._connect() as db:
                row = db.execute(
                    "SELECT provider_channel_id,provider_message_id FROM outbound_deliveries"
                ).fetchone()
                assert row[0] == f"simulation-{k}" and row[1].startswith(f"capture-simulation-{k}-")
            api(client, k, "action", incoming(client, k, "Obrigado", id=chat["id"]))
        for k in "ABC":
            wait_for(client, k, 4)
            request = app.state.pumps[k].model.last_request
            for other in "ABC":
                assert (f"marca-{other}" in str(request["input"])) == (k == other)
            assert ("direto" in request["instructions"]) == (k == "A")
            api(client, k, "summary", status=403, role="reader")
        assert api(client, "A", "summary") == dict(received=2, captured=2)
        for k in "BC":
            api(client, k, "summary", status=403)
        api(client, "A", "action", incoming(client, "A", "Segundo contato"))
        second = wait_for(client, "A", 2, 1)
        assert second["id"] != chats["A"]["id"]
        assert "marca-A" not in str(app.state.pumps["A"].model.last_request["input"])


def test_config_change_reversal_pause_quota_and_restart(tmp_path):
    root = tmp_path / "demo"
    settings = configuration()
    settings["A"].update(limit=1, tone="acolhedor")
    settings["B"]["closing"] = 18
    with TestClient(create_companies(root, settings), base_url=ORIGIN) as client:
        initial = {k: api(client, k)["reviews"] for k in "ABC"}
        switch(client, "A", True)
        for k in "ABC":
            api(client, k, "action", incoming(client, k, "teste-" + k))
        for k in "BC":
            wait_for(client, k, 2)
        assert len(api(client, "A")["chats"][0]["messages"]) == 1
    settings["A"]["tone"] = "direto"
    settings["B"]["closing"] = 17
    with TestClient(create_companies(root, settings), base_url=ORIGIN) as client:
        for k in "ABC":
            after = api(client, k)["reviews"]
            assert (initial[k]["personalidade"] != after["personalidade"]) == (k == "A")
            assert (initial[k]["conhecimento"] != after["conhecimento"]) == (k == "B")
        assert api(client, "A")["paused"]
        switch(client, "A", False)
        chat = api(client, "A")["chats"][0]
        api(client, "A", "action", incoming(client, "A", "Qual horário?", id=chat["id"]))
        wait_for(client, "A", 3)
        assert not api(client, "A")["ready"]
        for k in "ABC":
            api(client, k, "action", incoming(client, k, "novo"))
        for k in "BC":
            wait_for(client, k, 2, 1)
        assert len(api(client, "A")["chats"][1]["messages"]) == 1
    settings["A"].update(tone="acolhedor", summary=False)
    with TestClient(create_companies(root, settings), base_url=ORIGIN) as client:
        restored = api(client, "A")
        assert not restored["ready"] and len(restored["chats"]) == 2
        assert restored["reviews"]["personalidade"] == initial["A"]["personalidade"]
        api(client, "A", "summary", status=403)


def test_queued_restart_replay_stale_restore_and_missing_witness(tmp_path):
    import shutil

    root = tmp_path / "demo"
    with TestClient(create_companies(root), base_url=ORIGIN) as client:
        first = incoming(client, "A", "fila")
        api(client, "A", "action", first)
        old = headers(client.app, "A-operator")
    database = root / "A/synthetic.sqlite"
    backup = tmp_path / "snapshot"
    shutil.copyfile(database, backup)
    with TestClient(create_companies(root), base_url=ORIGIN) as client:
        assert client.get("/api/state", headers=old).status_code == 401
        wait_for(client, "A", 2)
        api(client, "A", "action", first, 409)
        assert api(client, "A", "summary") == {"received": 1, "captured": 1}
        switch(client, "A", True)
    shutil.copyfile(backup, database)
    (root / "B").joinpath("synthetic.sqlite").stat()
    with TestClient(create_companies(root), base_url=ORIGIN) as client:
        assert "A" not in client.app.state.pumps
        api(client, "A", status=503)
        api(client, "A", "action", first, 503)
        for k in "BC":
            api(client, k, "action", incoming(client, k, "continua"))
        for k in "BC":
            wait_for(client, k, 2)
    (root / "witness-B").unlink()
    with TestClient(create_companies(root), base_url=ORIGIN) as client:
        api(client, "B", status=503)
        assert api(client, "C")["ready"]


def test_lost_confirmation_does_not_retry_unknown(tmp_path, monkeypatch):
    from rj_studio_ai.providers.base import OutboundOutcomeUnknown

    root = tmp_path / "demo"
    app = create_companies(root)
    calls = []
    sender = app.state.pumps["A"].delivery.sender
    send = sender.send

    def lost(message, **kw):
        calls.append(send(message, **kw))
        with pytest.raises(OutboundOutcomeUnknown):
            send(message, **kw)
        raise OutboundOutcomeUnknown()

    monkeypatch.setattr(sender, "send", lost)
    with TestClient(app, base_url=ORIGIN) as client:
        event = incoming(client, "A", "teste")
        api(client, "A", "action", event)
        for _ in range(100):
            if api(client, "A")["chats"][0]["control"] == "blocked":
                break
            time.sleep(0.07)
        assert len(calls) == 1
    with TestClient(create_companies(root), base_url=ORIGIN) as client:
        api(client, "A", "action", event, 409)
        chat = api(client, "A")["chats"][0]
        api(client, "A", "action", incoming(client, "A", "nova", id=chat["id"]))
        api(client, "B", "action", incoming(client, "B", "normal"))
        wait_for(client, "B", 2)
        store = client.app.state.stores["A"]
        with store._connect() as db:
            assert db.execute("SELECT state,attempt_count FROM outbound_deliveries").fetchall() == [
                ("unknown", 1)
            ]
        assert api(client, "A", "summary") == dict(received=2, captured=0)


def test_pause_in_flight_concurrent_replay_and_late_admission(tmp_path, monkeypatch):
    from threading import Event

    app = create_companies(tmp_path / "demo")
    model = app.state.pumps["A"].model
    started, finish = Event(), Event()
    exchange = model.exchange

    def slow(request):
        response = exchange(request)
        started.set()
        assert finish.wait(9)
        return response

    monkeypatch.setattr(model, "exchange", slow)
    with TestClient(app, base_url=ORIGIN) as client:
        event = incoming(client, "A", "teste")

        def send(_):
            return client.post(
                "/api/action", json=event, headers=headers(app, "A-operator")
            ).status_code

        with ThreadPoolExecutor(5) as pool:
            assert sorted(pool.map(send, range(5))) == [200, 409, 409, 409, 409]
        assert started.wait(7)
        late = incoming(client, "A", "antes")
        try:
            switch(client, "A", True)
            for k in "BC":
                api(client, k, "action", incoming(client, k, "normal"))
            for k in "BC":
                wait_for(client, k, 2)
        finally:
            finish.set()
        switch(client, "A", False)
        api(client, "A", "action", late, 409)
        api(client, "A", "action", incoming(client, "A", "novo"))
        wait_for(client, "A", 2, 1)
        assert len(api(client, "A")["chats"][0]["messages"]) == 1


def test_failed_write_and_model_timeout_do_not_block_peers(tmp_path, monkeypatch):
    import httpx

    from rj_studio_ai.livia_local.pipeline import ResponsesDouble

    app = create_companies(tmp_path / "demo")
    store = app.state.stores["A"]

    def fail(*args):
        raise OSError("synthetic")

    def timeout(self, request):
        if self.store is store:
            raise httpx.ReadTimeout("local")
        return original(self, request)

    original = ResponsesDouble.exchange
    monkeypatch.setattr(ResponsesDouble, "exchange", timeout)
    with TestClient(app, base_url=ORIGIN) as client:
        event = incoming(client, "A", "teste")
        with monkeypatch.context() as patch:
            patch.setattr(store, "advance", fail)
            api(client, "A", "action", event, 503)
        assert api(client, "A")["chats"] == []
        api(client, "A", "action", event)
        for k in "BC":
            api(client, k, "action", incoming(client, k, "teste"))
        for k in "BC":
            wait_for(client, k, 2)
        assert wait_for(client, "A", 2)["pending"]
        assert 1 <= store.used <= 2
        assert api(client, "A", "summary") == dict(received=1, captured=1)


def test_exhaustion_suppresses_waiting_turns_across_quota_increase(tmp_path):
    root = tmp_path / "demo"
    config = configuration()
    config["A"]["limit"] = 1
    with TestClient(create_companies(root, config), base_url=ORIGIN) as client:
        for marker in ["primeira", "segunda"]:
            api(client, "A", "action", incoming(client, "A", marker))
        wait_for(client, "A", 2)
        with client.app.state.stores["A"]._connect() as db:
            assert db.execute(
                "SELECT state FROM message_processing ORDER BY inbound_message_id DESC LIMIT 1"
            ).fetchone() == ("suppressed",)
    config["A"]["limit"] = 2
    with TestClient(create_companies(root, config), base_url=ORIGIN) as client:
        second = api(client, "A")["chats"][1]
        api(client, "A", "action", incoming(client, "A", "atual", id=second["id"]))
        chat = wait_for(client, "A", 3, 1)
        assert [m["author"] for m in chat["messages"]] == ["Cliente", "Cliente", "Lívia"]


def test_isolate_invalid_store_and_executor_write_failure(tmp_path, monkeypatch):
    root = tmp_path / "demo"
    root.mkdir(mode=0o700)
    (root / "A").symlink_to(tmp_path)
    app = create_companies(root)
    store = app.state.stores["B"]

    def fail(db):
        raise OSError("write failure")

    with TestClient(app, base_url=ORIGIN) as client:
        api(client, "A", status=503)
        api(client, "B", "action", incoming(client, "B", "fila"))
        monkeypatch.setattr(store, "advance", fail)
        api(client, "C", "action", incoming(client, "C", "ok"))
        wait_for(client, "C", 2)
        app.state.pumps["B"].thread.join(4)
        assert api(client, "B")["status"] == "Executor indisponível"
    with TestClient(create_companies(root), base_url=ORIGIN) as client:
        wait_for(client, "B", 2)


def test_capture_refuses_foreign_permit_and_lost_witness(tmp_path, monkeypatch):
    from rj_studio_ai.providers.base import OutboundOutcomeUnknown

    app = create_companies(tmp_path / "root")
    sender = app.state.pumps["A"].delivery.sender
    other = app.state.pumps["B"].delivery.sender
    original = sender.send
    rejected = []

    def remove_evidence(message, **kwargs):
        with pytest.raises(OutboundOutcomeUnknown):
            other.send(message, **kwargs)
        witness = sender.store.witness
        saved = witness.read_bytes()
        witness.unlink()
        try:
            with pytest.raises(OutboundOutcomeUnknown):
                original(message, **kwargs)
            rejected.append(True)
        finally:
            witness.write_bytes(saved)
        raise OutboundOutcomeUnknown()

    monkeypatch.setattr(sender, "send", remove_evidence)
    with TestClient(app, base_url=ORIGIN) as client:
        for key in "ABC":
            api(client, key, "action", incoming(client, key, "teste"))
        for key in "BC":
            wait_for(client, key, 2)
        for _ in range(80):
            if api(client, "A")["chats"][0]["control"] == "blocked":
                break
            time.sleep(0.05)
        assert rejected == [True]
        assert api(client, "A", "summary")["captured"] == 0


def test_revoked_membership_after_middleware_and_no_reader_mutation(tmp_path, monkeypatch):
    app = create_companies(tmp_path / "root")
    with TestClient(app, base_url=ORIGIN) as client:
        event = incoming(client, "B", "teste")
        body = dict(admission=event["admission"], paused=True)
        api(client, "B", "automation", body, 403, "reader")
        accounts = app.state.accounts
        original = accounts.authorize

        def revoke(request):
            allowed = original(request)
            accounts.members.pop("B-operator", None)
            return allowed

        monkeypatch.setattr(accounts, "authorize", revoke)
        api(client, "B", "action", event, 401)
        assert api(client, "B", role="reader")["chats"] == []
