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


def test_conflicting_alias_and_old_stop_override_human_review(line):
    tenant, user = line.setup()
    line.emit(tenant, identity="left", wamid="aa")
    line.emit(tenant, identity="right", wamid="bb", peer="+15550003333")
    line.emit(tenant, "PARE", identity="right", wamid="aa")
    line.emit(
        tenant,
        "PARE",
        peer="+15550003333",
        when=(datetime.now(UTC) - timedelta(days=2)).isoformat(),
    )
    call = line.web.request
    rows = call("inbox", user)
    assert len(rows) == 2 and {x["mode"] for x in rows} == {"stopped"}
    for row in rows:
        call(
            "inbox/control",
            user,
            dict(
                thread=row["id"],
                revision=row["revision"],
                operation=uuid4().hex,
                resume=True,
                reviewed=True,
            ),
            409,
        )
    with line.store.company(tenant) as db:
        assert db.execute("SELECT count(*) FROM whatsapp_stops").fetchone() == (2,)


@pytest.mark.parametrize("order", [["failed", "read"], ["read", "failed"]])
def test_receipt_before_mapping_conflict_and_wrong_echo(line, order):
    from rj_studio_ai.tribel import inbox

    tenant, user = line.setup()
    line.emit(tenant)
    call = line.web.request
    tid = call("inbox", user)[0]["id"]
    line.emit(tenant, identity="out", kind="message.updated", changes={"status": order[0]})
    with line.store.company(tenant, write=True) as db:
        t = inbox.thread(db, tid)
        db.execute(
            """INSERT INTO whatsapp_entries(thread,channel,actor,identity,
                  happened_at,body,state,external_id)
                  VALUES(%s,%s,'assistant','test',now(),'Exemplo','sent','out')""",
            (tid, t["channel"]),
        )
        inbox.reconcile_receipts(db, t["channel"], t["peer"], "out")
    assert call("inbox/" + tid, user)["messages"][-1]["state"] == order[0]
    line.emit(tenant, identity="out", kind="message.updated", changes={"status": order[1]})
    data = call("inbox/" + tid, user)
    assert data["mode"] == "human" and data["messages"][-1]["state"] == "read"
    assert len(data["conflicts"]) == 1
    form = dict(
        thread=tid, revision=data["revision"], operation=uuid4().hex, resume=True, reviewed=True
    )
    call("inbox/control", user, form, 409)
    call(
        "inbox/reconcile",
        user,
        dict(
            id=data["conflicts"][0]["id"],
            thread=tid,
            revision=form["revision"],
            operation=uuid4().hex,
            resolution="Provedor conferido sem outro envio.",
        ),
    )
    call("inbox/control", user, form | dict(revision=form["revision"] + 1))
    line.emit(tenant, identity="out", kind="smb.message.echoes", peer="+15550003333")
    assert call("inbox/" + tid, user)["conflicts"][0]["evidence"] == "echo.peer"
    assert not line.sent


def test_opt_out_stops_promised_return_and_preserves_history(line):
    from tribel_lab import profile

    tenant, user = line.setup()
    call = line.web.request
    profile(line.web, user)
    line.emit(tenant)
    contact = call("crm", user)["customers"][0]
    call(
        "crm",
        user,
        dict(
            op="lead",
            key=uuid4().hex,
            customer=contact["id"],
            service="ret",
            stage="requested",
            action="Retornar pelo WhatsApp",
        ),
    )
    assert any(
        t["source"].startswith("lead:") and t["status"] == "open"
        for t in call("tasks", user)["items"]
    )
    line.emit(tenant, "PARE")
    data = call("crm", user)["customers"][0]
    assert data["contactStopped"] and not data["leads"][0]["action"]
    assert all(t["status"] != "open" for t in call("tasks", user)["items"])
    with line.store.company(tenant) as db:
        assert db.execute("SELECT body->>'status' FROM care_tasks").fetchone() == ("cancelled",)


def test_downgrade_preserves_identity_and_right_to_disconnect(line):
    from tribel_lab import offer, subscribe

    tenant, user = line.setup()
    call = line.web.request
    line.emit(tenant)
    before = call("crm", user)["customers"][0]
    admin = line.web.admin()
    call("tribel/plan", admin, offer(modules=["agenda", "crm"]))
    subscribe(line.web, admin, tenant)
    call("inbox", user, status=403)
    assert not call("channel", user)["url"]
    link = before["conversation"]
    row = call(
        "crm",
        user,
        dict(
            op="profile",
            id=before["id"],
            key=uuid4().hex,
            version=before["version"],
            name="Sol Silva",
        ),
    )["customers"]
    assert len(row) == 1 and row[0]["id"] == before["id"] and not row[0]["conversation"]
    assert link not in str(call("agenda", user))
    with line.store.company(tenant) as db:
        assert db.execute("SELECT count(*) FROM crm_contacts").fetchone() == (0,)
        assert db.execute(
            "SELECT id,body->>'conversation' FROM agenda_records WHERE kind='customers'"
        ).fetchone() == (before["id"], link)
    call("agenda", user, dict(op="link", conversation=link), 403)
    call("crm", user, dict(op="link", conversation=link), 403)
    call(
        "channel/control",
        user,
        dict(revision=call("channel", user)["revision"], action="disconnect"),
    )
    assert call("channel", user)["state"] == "empty"


def test_paged_inbox_cursor_and_audited_history_are_tenant_bound(line):
    a, owner = line.setup()
    b, other = line.setup(2)
    call = line.web.request
    for index in range(4):
        line.emit(a, text="Entrada " + str(index), peer=f"+1555000300{index}")
    tid = call("inbox", owner)[0]["id"]
    line.emit(a, text="Resposta", peer="+15550003003", kind="smb.message.created")
    with line.store.company(a, write=True) as db:
        db.execute("UPDATE whatsapp_threads SET updated_at=now()")
        db.execute(
            """INSERT INTO whatsapp_entries(thread,channel,actor,identity,happened_at,body,state)
            SELECT t.id,t.channel,'peer','n'||n,now(),'Histórico '||n,'held'
            FROM whatsapp_threads t CROSS JOIN generate_series(1,110) n WHERE t.id=%s""",
            (tid,),
        )
    first = call("inbox/search", owner, {"limit": 2})
    assert first["more"] and len(first["items"]) == 2
    more = call("inbox/search", owner, {"limit": 2, "before": first["more"]})
    assert not more["more"] and len(more["items"]) == 2
    assert len({x["id"] for x in first["items"] + more["items"]}) == 4
    assert not call("inbox/search", other, {"before": first["more"]})["items"]
    assert not call("inbox/search", owner, {"term": "%"})["items"]
    assert not call("inbox/search", owner, {"term": "3003", "mode": "auto"})["items"]
    [item] = call("inbox/search", owner, {"term": "3003", "mode": "human"})["items"]
    assert item["id"] == tid and item["preview"] == "Histórico 110"
    page = call("inbox/" + tid, owner)
    assert len(page["messages"]) == 100 and page["earlier"]
    assert page["customer"] == item["customer"]
    history = "inbox/" + tid + "/earlier/" + str(page["earlier"])
    older = call(history, owner)
    assert len(older["messages"]) == 12 and not older["earlier"]
    assert older["messages"][-1]["id"] < page["messages"][0]["id"]
    pulse = "inbox/" + tid + "/pulse"
    assert call(pulse, owner) == {"stamp": page["stamp"]}
    call(pulse, other, status=404)
    call(history, other, status=404)
    call("inbox/" + tid + "/earlier/0", owner, status=422)
    line.emit(a, text="Mais uma", peer="+15550003003")
    assert call(pulse, owner)["stamp"] != page["stamp"]
    with line.store.company(a) as db:
        assert db.execute(
            "SELECT count(*) FROM company_events WHERE event='inbox.read' AND object_id=%s", (tid,)
        ).fetchone() == (2,)
    assert not line.sent


@pytest.mark.parametrize("first", [True, False])
def test_stop_closes_pending_human_action_even_after_late_event(line, first):
    key, user = line.setup()
    call = line.web.request
    if first:
        line.emit(key, kind="smb.message.created", text="Oi")
        assert call("reports", user)["service"]["reviews"] == 1
    line.emit(key, "PARE")
    line.emit(key, kind="smb.message.created", text="Já registrada")
    m = call("reports", user)["service"]
    assert m["reviews"] == m["human"] == 0
    assert call("inbox", user)[0]["mode"] == "stopped"
    assert not line.sent


def test_verified_reconnection_keeps_the_conversation_and_its_history(line):
    from tribel_lab import switch

    tenant, user = line.setup()
    call = line.web.request
    line.emit(tenant, text="Contato inicial", identity="previous", wamid="wamid.first")
    (item,) = call("inbox", user)
    thread_id = item["id"]
    call(
        "inbox/control",
        user,
        dict(operation=uuid4().hex, thread=thread_id, revision=item["revision"], resume=False),
    )

    def reconnect():
        switch(line, user, "disconnect")
        data = line.keys[tenant]
        new = line.lines[tenant] = call("channel/register", user, data)
        line.emit(tenant, peer=data["verifier"], text=new["challenge"])
        assert call("channel", user)["state"] == "verified"

    before = call("inbox/" + thread_id, user)
    reconnect()
    line.emit(tenant, text="Contato inicial", identity="previous", wamid="wamid.first")
    assert len(call("inbox/" + thread_id, user)["messages"]) == 1
    line.emit(tenant, text="Aguardando")
    after = call("inbox/" + thread_id, user)
    assert before["customer"] == after["customer"] and not after["canReply"]
    assert len(after["messages"]) == 2 and after["mode"] == "human"
    assert len(call("inbox", user)) == 1

    # A different business account on the same phone never inherits a private transcript.
    line.keys[tenant]["waba"] = "800003"
    reconnect()
    line.emit(tenant, text="Outro contexto", identity="previous", wamid="wamid.first")
    both = call("inbox", user)
    assert len(both) == 2
    other = next(t["id"] for t in both if t["id"] != thread_id)
    card = call("inbox/" + other, user)
    assert card["customer"] != before["customer"] and len(card["messages"]) == 1
    assert not line.sent


def test_retired_line_reconciles_the_expiration_incident_on_the_next_reading(line):
    from tribel_lab import operating, switch

    from rj_studio_ai.tribel import observe

    with operating(line) as (key, owner, *_):

        def read():
            observe.monitor(line.store)
            with line.store.control() as db:
                return db.execute(
                    """SELECT level,resolved_at IS NULL AS opened FROM incidents
                    WHERE tenant=%s AND code='channel.expiry'""",
                    (key,),
                ).fetchall()

        assert read() == [dict(level="warning", opened=True)]
        switch(line, owner, "pause")
        switch(line, owner, "disconnect")
        assert read() == [dict(level="warning", opened=False)]


@pytest.mark.parametrize("route", ["crm", "agenda"])
def test_link_cannot_assign_an_existing_whatsapp_conversation_to_an_unrelated_phone(line, route):
    key, user = line.setup()
    call = line.web.request
    call(
        "contacts",
        user,
        dict(op="customer", key=uuid4().hex, name="Outra Pessoa", phone="11000000001"),
    )
    line.emit(key, "Bom dia", peer="+5511000000000")
    customers = call("crm", user)["customers"]
    (target,) = [p for p in customers if not p["provisional"]]
    (source,) = [p for p in customers if p["provisional"]]
    thread = source["conversation"]
    version = target["version"]
    if route == "agenda":
        version = next(
            p["version"] for p in call("agenda", user)["customers"] if p["id"] == target["id"]
        )
    data = dict(
        op="link",
        key=uuid4().hex,
        id=target["id"],
        version=version,
        conversation=thread,
        sourceId=source["id"],
        sourceVersion=source["version"],
    )
    call(route, user, data, 409)
    after = call("crm", user)["customers"]
    assert after == customers
    assert call("inbox/" + thread, user)["customer"] == source["id"]
    assert not line.sent


@pytest.mark.parametrize("route", ["crm", "agenda"])
def test_creating_a_card_from_a_thread_checks_the_real_sender_and_rolls_back_the_receipt(
    line, route
):
    key, user = line.setup()
    call = line.web.request
    line.emit(key, "Preciso de um horário", peer="+5511000000000")
    (contact,) = call("crm", user)["customers"]
    body = dict(name="Ana Exemplo", phone="11000000001", key=uuid4().hex)
    if route == "crm":
        body.update(op="profile", id=contact["id"], version=contact["version"])
    else:
        body.update(op="customer", conversation=contact["conversation"])
    call(route, user, body, 409)
    assert call("crm", user)["customers"] == [contact]
    assert not call("agenda", user)["customers"]
    body.update(phone="11000000000")
    for _ in range(2):
        call(route, user, body)
    (target,) = call("crm", user)["customers"]
    assert target["id"] == contact["id"] and target["conversation"] == contact["conversation"]
    assert not target["provisional"] and target["name"] == "Ana Exemplo"
    assert not line.sent
