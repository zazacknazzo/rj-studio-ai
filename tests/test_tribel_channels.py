"""Verified coexistence, signed routing and isolated private accounts, no real traffic."""

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

pytest.importorskip("psycopg")
from tribel_lab import isolated, line_fixture  # noqa: F401

pytestmark = isolated


def test_number_and_handshake_are_not_activation(line):
    a, owner = line.setup(confirm=False)
    call = line.web.request
    creds = line.keys[a]
    data = line.lines[a]
    assert data["state"] == "awaiting"
    assert all(value not in str(data) for value in creds.values())
    line.emit(a, text=data["challenge"])
    line.emit(a, text="outro código", peer=creds["verifier"])
    line.emit(a, text=data["challenge"], peer=creds["verifier"], secret="invalid", status=403)
    assert call("channel", owner)["state"] == "awaiting"
    assert not call("inbox", owner)
    line.emit(a, text=data["challenge"], peer=creds["verifier"])
    info = call("channel", owner)
    assert info["state"] == "verified" and "challenge" not in info
    call("channel/control", owner, dict(action="request", revision=info["revision"]), 409)
    line.emit(a)
    thread = call("inbox", owner)[0]["id"]
    assert call("inbox/" + thread, owner)["messages"][0]["state"] == "held"
    with line.store.control() as db:
        private = db.execute("SELECT credentials FROM channels WHERE tenant=%s", (a,)).fetchone()
        assert not any(v.encode() in private["credentials"] for v in creds.values())
    assert not line.sent
    email = "gerente@loja.test"
    call("team", owner, dict(email=email, role="manager"))
    manager = line.web.enter(line.web.login(email), a)
    call("channel", manager, status=403)


def test_signed_routes_drop_wrong_account_and_deduplicate(line):
    a, one = line.setup()
    b, two = line.setup(2)
    web = line.web
    line.emit(a, route=line.lines[b]["url"], status=403)
    line.emit(a, route=line.lines[b]["url"], secret=line.keys[b]["secret"])
    line.emit(a, changes={"groupId": "group"})
    line.emit(a, changes={"wabaId": "none"})
    line.emit(a, changes={"to": line.keys[b]["number"]})
    line.emit(a, when=(datetime.now(UTC) - timedelta(days=2)).isoformat())
    assert web.request("inbox", one) == web.request("inbox", two) == []
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda _: line.emit(a, wamid="shared", text="Empresa A"), range(4)))
    line.emit(b, wamid="shared", text="Empresa B")
    ta = web.request("inbox", one)[0]["id"]
    tb = web.request("inbox", two)[0]["id"]
    assert ta != tb
    web.request("inbox/" + tb, one, status=404)
    web.request("inbox/" + ta, two, status=404)
    assert len(web.request("inbox/" + ta, one)["messages"]) == 1
    assert "Empresa B" not in json.dumps(web.request("inbox/" + ta, one))
    assert "Empresa A" not in json.dumps(web.request("inbox/" + tb, two))
    web.request("channel/register", two, line.keys[a], 409)
    assert not line.sent


def test_echo_and_manual_takeover_then_stop(line):
    a, user = line.setup()
    call = line.web.request
    line.emit(a)
    for kind in ["smb.message.created", "smb.message.echoes"]:
        line.emit(a, kind=kind, text="Atendimento humano", wamid="same")
    tid = call("inbox", user)[0]["id"]
    thread = call("inbox/" + tid, user)
    assert len(thread["messages"]) == 2 and thread["mode"] == "human"
    resume = dict(thread=tid, revision=thread["revision"], operation=uuid4().hex, resume=True)
    call("inbox/control", user, resume, 409)
    call("inbox/control", user, resume | dict(reviewed=True))
    assert call("inbox/" + tid, user)["mode"] == "auto"
    line.emit(a, changes=dict(type="image", image={"link": "https://invalid.test/foo"}))
    thread = call("inbox/" + tid, user)
    assert thread["reason"] == "media" and "invalid.test" not in str(thread)
    line.emit(a, text="PARE")
    data = call("inbox/" + tid, user)
    assert data["mode"] == "stopped"
    call(
        "inbox/control",
        user,
        resume | dict(reviewed=True, revision=data["revision"], operation=uuid4().hex),
        409,
    )
    line.emit(a, text="Oi, de novo")
    assert call("inbox/" + tid, user)["mode"] == "stopped"


def test_disconnect_and_verified_number_ownership(line):
    a, owner = line.setup()
    web = line.web
    _, person = web.signup("new@loja.test", "Loja")
    web.request("channel/register", person, line.keys[a], 409)
    data = web.request("channel", owner)
    web.request("channel/control", owner, dict(action="disconnect", revision=data["revision"]))
    line.emit(a, status=403)
    assert web.request("channel", owner)["state"] == "empty"
    with line.store.control() as db:
        assert db.execute("SELECT credentials FROM channels").fetchone()["credentials"] == b""


def test_suspension_receives_stops_and_receipts_without_intake(line):
    from tribel_lab import subscribe

    tenant, user = line.setup()
    line.emit(tenant)
    admin = line.web.admin()
    subscribe(line.web, admin, tenant, action="suspend")
    line.emit(tenant, text="Pedido comum")
    line.emit(tenant, text="PARE")
    line.emit(tenant, text="PARE", peer="+15550003333")
    line.emit(tenant, kind="message.updated", changes={"status": "read"})
    with line.store.company(tenant) as db:
        for table, count in {
            "whatsapp_threads": 1,
            "whatsapp_stops": 2,
            "whatsapp_entries": 1,
            "whatsapp_receipts": 1,
        }.items():
            assert db.execute("SELECT count(*) FROM " + table).fetchone()[0] == count
        assert db.execute("SELECT mode FROM whatsapp_threads").fetchone()[0] == "stopped"
    line.web.request("inbox", user, status=403)


def test_conflicting_provider_aliases_hold_both_threads(line):
    a, user = line.setup()
    line.emit(a, identity="left", wamid="a")
    line.emit(a, identity="right", wamid="b", peer="+15550003333")
    line.emit(a, identity="right", wamid="a")
    rows = line.web.request("inbox", user)
    assert len(rows) == 2 and {r["reason"] for r in rows} == {"identity_conflict"}
    assert not line.sent
