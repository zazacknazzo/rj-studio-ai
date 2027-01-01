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


@pytest.mark.parametrize("refusal", ["PARE", "PARE\nObrigada."])
def test_suspension_receives_stops_and_receipts_without_intake(line, refusal):
    from tribel_lab import subscribe

    tenant, user = line.setup()
    line.emit(tenant)
    admin = line.web.admin()
    subscribe(line.web, admin, tenant, action="suspend")
    line.emit(tenant, text="Pedido comum")
    line.emit(tenant, text=refusal)
    line.emit(tenant, text=refusal, peer="+15550003333")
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


@pytest.mark.parametrize(
    "refusal",
    [
        "PARE",
        "Não quero mais receber mensagens.\nObrigada.",
        "Não quero mais\nreceber mensagens.\nObrigada.",
        "Já respondi que não\nSTOP\nObrigada",
        "Não\nPor favor, não quero mais receber mensagens.",
        "Já falei que não\nPare de me enviar mensagens!",
    ],
)
def test_conflicting_alias_and_old_stop_override_human_review(line, refusal):
    tenant, user = line.setup()
    line.emit(tenant, identity="left", wamid="aa")
    line.emit(tenant, identity="right", wamid="bb", peer="+15550003333")
    line.emit(tenant, refusal, identity="right", wamid="aa")
    line.emit(
        tenant,
        refusal,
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


@pytest.mark.parametrize("refusal", ["PARE", "Boa noite.\nPARE\nObrigada!"])
def test_opt_out_stops_promised_return_and_preserves_history(line, refusal):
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
            customerVersion=contact["version"],
            service="ret",
            stage="requested",
            action="Retornar pelo WhatsApp",
        ),
    )
    assert any(
        t["source"].startswith("lead:") and t["status"] == "open"
        for t in call("tasks", user)["items"]
    )
    line.emit(tenant, refusal)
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
    line.emit(tenant, "Mudança de nome")
    admin = line.web.admin()
    call("tribel/plan", admin, offer(modules=["agenda", "crm"]))
    subscribe(line.web, admin, tenant)
    call("inbox", user, status=403)
    assert not call("channel", user)["url"]
    link = before["conversation"]
    call(
        "crm",
        user,
        dict(
            op="profile",
            key=uuid4().hex,
            id=before["id"],
            version=before["version"],
            verified=True,
            threadRevision=before["threadRevision"],
            name="Sol Silva",
        ),
        409,
    )
    (fresh,) = call("crm", user)["customers"]
    assert fresh["provisional"] and "threadRevision" not in fresh
    row = call(
        "crm",
        user,
        dict(
            op="profile",
            id=before["id"],
            key=uuid4().hex,
            version=fresh["version"],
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
        verified=True,
        threadRevision=source["threadRevision"],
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
    body = dict(
        name="Ana Exemplo",
        phone="11000000001",
        key=uuid4().hex,
        verified=True,
        threadRevision=contact["threadRevision"],
    )
    if route == "crm":
        body.update(op="profile", id=contact["id"], version=contact["version"])
    else:
        body.update(
            op="customer",
            conversation=contact["conversation"],
            sourceId=contact["id"],
            sourceVersion=contact["version"],
        )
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


def candidates(line, user):
    call = line.web.request
    cards = call("crm", user)["customers"]
    (target,) = [p for p in cards if not p["provisional"]]
    (source,) = [p for p in cards if p["provisional"]]
    thread = source["conversation"]
    return dict(
        op="link",
        key=uuid4().hex,
        id=target["id"],
        version=target["version"],
        sourceId=source["id"],
        sourceVersion=source["version"],
        conversation=thread,
        threadRevision=source["threadRevision"],
        verified=True,
    )


def pair(line, offers=False):
    from tribel_lab import profile

    key, user = line.setup()
    if offers:
        profile(line.web, user)
    line.web.request(
        "contacts",
        user,
        dict(op="customer", key=uuid4().hex, name="Ana Exemplo", phone="11000000000"),
    )
    line.emit(key, "Tenho uma reserva", peer="+5511000000000")
    return key, user, candidates(line, user)


@pytest.mark.parametrize("route", ["crm", "agenda"])
def test_no_review_is_not_evidence_even_when_the_source_is_new(line, route):
    key, user, body = pair(line)
    call = line.web.request
    before = call("crm", user)["customers"]
    for missing in ["verified", "sourceId", "sourceVersion", "threadRevision"]:
        call(route, user, {k: v for k, v in body.items() if k != missing}, 409)
    call(route, user, body | dict(verified=False), 409)
    line.emit(key, "Sou outra pessoa", peer="+5511000000000")
    call(route, user, body, 409)
    current = candidates(line, user)
    assert current["threadRevision"] > body["threadRevision"]
    line.emit(key, "PARE", peer="+5511000000000")
    assert not before[-1]["contactStopped"]
    call(route, user, body, 409)
    call(route, user, current, 409)
    fresh = candidates(line, user)
    call(route, user, fresh, 409)
    assert len(call("crm", user)["customers"]) == 2
    with line.store.company(key) as db:
        for table in ("agenda_receipts", "crm_receipts"):
            assert not db.execute(
                "SELECT 1 FROM " + table + " WHERE operation=ANY(%s)",
                ([body["key"], current["key"], fresh["key"]],),
            ).fetchone()
    assert not line.sent


@pytest.mark.parametrize("route", ["crm", "agenda"])
def test_duplicate_funnel_activity_keeps_both_contacts_and_promised_follow_up(line, route):
    _, user, body = pair(line, True)
    call = line.web.request
    for who in ("sourceId", "id"):
        call(
            "crm",
            user,
            dict(
                op="lead",
                key=uuid4().hex,
                customer=body[who],
                customerVersion=body["sourceVersion" if who == "sourceId" else "version"],
                service="ret",
                stage="requested",
                action="Avisar sobre o retorno",
            ),
        )
    before = call("crm", user)["customers"]
    promises = call("tasks", user)["items"]
    body = candidates(line, user)
    assert sum(p["status"] == "open" and p["source"].startswith("lead:") for p in promises) == 2
    assert "oportunidades" in str(call(route, user, body, 409))
    assert call("crm", user)["customers"] == before
    assert call("tasks", user)["items"] == promises
    # Only a deliberate resolution by the manager can close an opportunity.
    # The target keeps the open one and the history of the previous contact.
    (source,) = [p for p in before if p["provisional"]]
    (closed,) = source["leads"]
    call(
        "crm",
        user,
        dict(
            op="lead",
            key=uuid4().hex,
            customer=body["sourceId"],
            id=closed["id"],
            version=closed["version"],
            service="ret",
            stage="lost",
        ),
    )
    body = candidates(line, user)
    call(route, user, body)
    call(route, user, body)
    (combined,) = call("crm", user)["customers"]
    assert combined["id"] == body["id"]
    assert sorted(lead["stage"] for lead in combined["leads"]) == ["lost", "requested"]
    assert next(lead["id"] for lead in combined["leads"] if lead["stage"] == "lost") == closed["id"]
    after = call("tasks", user)["items"]
    assert len([p for p in after if p["status"] == "open" and p["source"].startswith("lead:")]) == 1
    assert all(p["customer"] == body["id"] for p in after)
    assert not line.sent


@pytest.mark.parametrize("route", ["crm", "agenda", "contacts"])
def test_phone_change_cannot_reassign_existing_thread(line, route):
    _, user, body = pair(line)
    call = line.web.request
    call("crm", user, body)
    (saved,) = call("crm", user)["customers"]
    data = dict(
        op="profile" if route == "crm" else "customer",
        key=uuid4().hex,
        id=saved["id"],
        version=saved["version"],
        name=saved["name"],
        phone="11000000001",
    )
    call(route, user, data, 409)
    assert call("crm", user)["customers"] == [saved]
    data.update(phone="+55 (11) 00000-0000", preferences="Somente no sábado")
    call(route, user, data)
    (reformatted,) = call("crm", user)["customers"]
    assert reformatted["preferences"] == "Somente no sábado"
    assert reformatted["conversation"] == body["conversation"]
    assert not line.sent


@pytest.mark.parametrize("route", ["crm", "agenda"])
def test_promotion_needs_current_contact_and_cannot_override_a_stop(line, route):
    key, user = line.setup()
    call = line.web.request
    line.emit(key)

    def promotion():
        (row,) = call("crm", user)["customers"]
        data = dict(
            key=uuid4().hex,
            name="Ana Exemplo",
            phone=row["phone"],
            verified=True,
            threadRevision=row["threadRevision"],
        )
        if route == "agenda":
            return data | dict(
                op="customer",
                conversation=row["conversation"],
                sourceId=row["id"],
                sourceVersion=row["version"],
            )
        return data | dict(op="profile", id=row["id"], version=row["version"])

    original = promotion()
    call(route, user, original | dict(verified=False), 409)
    line.emit(key, "Falta uma coisa")
    call(route, user, original, 409)
    pending = promotion()
    line.emit(key, "PARE")
    call(route, user, pending, 409)
    call(route, user, promotion(), 409)
    (row,) = call("crm", user)["customers"]
    assert row["provisional"] and row["contactStopped"] and not call("agenda", user)["customers"]
    assert not line.sent


def second_line(line):
    from tribel_lab import switch

    tenant, user = line.setup()
    call = line.web.request
    line.emit(tenant, "Mensagem na primeira linha")
    (item,) = call("inbox", user)
    call(
        "inbox/control",
        user,
        dict(operation=uuid4().hex, thread=item["id"], revision=item["revision"], resume=False),
    )
    switch(line, user, "disconnect")
    data = line.keys[tenant]
    data.update(number="+15550001999", waba="800001")
    new = line.lines[tenant] = call("channel/register", user, data)
    line.emit(tenant, peer=data["verifier"], text=new["challenge"])
    assert call("channel", user)["state"] == "verified"
    return tenant, user, item["id"]


def test_stop_follows_participant_across_verified_numbers_in_one_company(line):
    tenant, user, first = second_line(line)
    other, another = line.setup(2)
    call = line.web.request
    line.emit(other)
    line.emit(tenant, "PARE", identity="stop-now", event="event-stop-now")
    rows = call("inbox", user)
    assert len(rows) == 2
    previous = call("inbox/" + first, user)
    call(
        "inbox/control",
        user,
        dict(
            operation=uuid4().hex,
            thread=first,
            revision=previous["revision"],
            resume=True,
            reviewed=True,
        ),
        409,
    )
    assert all(row["mode"] == "stopped" for row in rows)
    assert call("reports", user)["service"]["reviews"] == 0
    assert all(c["contactStopped"] for c in call("crm", user)["customers"])
    assert call("inbox", another)[0]["mode"] == "auto"
    assert not line.sent
    # Replayed webhooks must also repair a pre-fix human thread.
    with line.store.company(tenant, write=True) as db:
        db.execute("UPDATE whatsapp_threads SET mode='human' WHERE id=%s", (first,))
    call(
        "inbox/control",
        user,
        dict(
            operation=uuid4().hex,
            thread=first,
            revision=previous["revision"],
            resume=True,
            reviewed=True,
        ),
        409,
    )
    line.emit(tenant, "PARE", identity="stop-now", event="event-stop-now")
    with line.store.company(tenant) as db:
        assert db.execute(
            "SELECT count(*) FROM whatsapp_threads WHERE mode='stopped'"
        ).fetchone() == (2,)
        assert db.execute("SELECT count(*) FROM whatsapp_stops").fetchone() == (1,)
        assert db.execute("SELECT count(*) FROM whatsapp_entries").fetchone() == (2,)


def test_upgrade_stops_unaligned_threads_without_reopening_or_replay(line):
    tenant, user, first = second_line(line)
    line.emit(tenant, "PARE")
    from rj_studio_ai.livia_pg import cluster
    from rj_studio_ai.tribel.storage import revisions

    name, _ = cluster.credentials(*line.store.location(tenant))
    with cluster.owner(name) as db:
        db.execute("UPDATE whatsapp_threads SET mode='human' WHERE id=%s", (first,))
        db.execute(
            "INSERT INTO whatsapp_reviews(id,thread,reason) VALUES(%s,%s,'operator') "
            "ON CONFLICT DO NOTHING",
            (uuid4().hex, first),
        )
        for _ in range(2):
            db.execute(revisions("company")[15][2])
        assert db.execute(
            "SELECT count(*) FROM whatsapp_reviews WHERE closed_at IS NULL"
        ).fetchone() == (0,)
    assert [t["mode"] for t in line.web.request("inbox", user)] == ["stopped", "stopped"]
    assert not line.sent


@pytest.mark.parametrize("promoted", [True, False])
def test_clearing_an_identity_alert_also_requires_the_current_thread(line, promoted):
    key, user, body = pair(line)
    call = line.web.request
    if promoted:
        call("crm", user, body)
    person = body["id"] if promoted else body["sourceId"]
    with line.store.company(key, write=True) as db:
        db.execute(
            """INSERT INTO crm_profiles(id,body) VALUES(%s,'{"identityReview":true}')""", (person,)
        )

    def get():
        return next(p for p in call("crm", user)["customers"] if p["id"] == person)

    first = get()
    assert first["identityReview"]
    old = call("inbox/" + body["conversation"], user)
    data = dict(
        op="profile",
        key=uuid4().hex,
        id=person,
        version=first["version"],
        note="Conferência manual",
        verified=True,
        threadRevision=old["revision"],
    )
    line.emit(key, "Nova mensagem de outra pessoa", peer="+5511000000000")
    call("crm", user, data, 409)
    current = get()
    assert current["identityReview"] and not current["note"]
    assert current["threadRevision"] > data["threadRevision"]
    call("crm", user, data | dict(threadRevision=current["threadRevision"]))
    after = get()
    assert after["note"] == "Conferência manual" and not after["identityReview"]
    assert after["provisional"] is not promoted and not line.sent


def test_same_destination_stops_returns_without_assigning_any_identity(line):
    from tribel_lab import profile

    key, user, body = pair(line, True)
    call = line.web.request
    other, second = line.setup(2)
    profile(line.web, second)
    call(
        "contacts",
        second,
        dict(op="customer", key=uuid4().hex, name="Bia Exemplo", phone="(11) 00000-0000"),
    )
    (another,) = call("crm", second)["customers"]
    for token, who in [(user, body["id"]), (second, another["id"])]:
        call(
            "crm",
            token,
            dict(
                op="lead",
                key=uuid4().hex,
                customer=who,
                customerVersion=body["version"] if token == user else another["version"],
                service="ret",
                stage="requested",
                action="Retornar pelo WhatsApp",
            ),
        )
        assert any(
            t["status"] == "open" and t["kind"] == "return" for t in call("tasks", token)["items"]
        )
    line.emit(key, "PARE", peer="+5511000000000")
    cards = call("crm", user)["customers"]
    assert len(cards) == 2
    (record,) = [p for p in cards if p["id"] == body["id"]]
    assert not record["conversation"] and record["contactStopped"] and record["destinationStopped"]
    assert record["name"] == "Ana Exemplo" and not record["leads"][0]["action"]
    (lead,) = record["leads"]
    assert lead["returnBlocked"] and not lead["due"]
    call(
        "crm",
        user,
        dict(
            op="lead",
            key=uuid4().hex,
            customer=body["id"],
            id=lead["id"],
            version=lead["version"],
            service=lead["service"],
            stage="quoted",
        ),
        409,
    )
    call(
        "crm",
        user,
        dict(
            op="lead",
            customer=body["id"],
            key=uuid4().hex,
            service="av1",
            stage="requested",
            action="Retornar",
        ),
        409,
    )
    (saved,) = [t for t in call("tasks", user)["items"] if t["kind"] == "return"]
    assert saved["status"] == "cancelled" and saved["customer"] == body["id"]
    assert len(saved["history"]) >= 2
    with line.store.company(key) as db:
        assert db.execute("SELECT body->>'action' FROM crm_leads").fetchone() == (
            "Retornar pelo WhatsApp",
        )
    (unchanged,) = call("crm", second)["customers"]
    assert not unchanged["contactStopped"] and unchanged["leads"][0]["action"]
    assert any(t["status"] == "open" for t in call("tasks", second)["items"])
    assert key != other and not line.sent


@pytest.mark.parametrize("reason", ["suspended", "legacy"])
def test_contact_restriction_without_visible_conversation_preserves_internal_tasks(line, reason):
    import hashlib

    from tribel_lab import profile, subscribe

    from rj_studio_ai.tribel import heritage

    key, user = line.setup()
    call = line.web.request
    profile(line.web, user)
    peer = "+5511000000000"
    call(
        "contacts",
        user,
        dict(op="customer", key=uuid4().hex, name="Outra Pessoa", phone="(11) 00000-0000"),
    )
    (p,) = call("crm", user)["customers"]
    call(
        "crm",
        user,
        dict(
            op="lead",
            key=uuid4().hex,
            customer=p["id"],
            customerVersion=p["version"],
            service="ret",
            stage="requested",
            action="Retornar pelo WhatsApp",
        ),
    )
    call(
        "tasks",
        user,
        dict(
            op="create",
            key=uuid4().hex,
            customer=p["id"],
            reason="Conferir material",
            due=call("crm", user)["today"],
        ),
    )
    assert len([i for i in call("tasks", user)["items"] if i["status"] == "open"]) == 2
    if reason == "suspended":
        admin = line.web.admin()
        call("team", user, dict(email="plantao@exemplo.test", role="manager"))
        subscribe(line.web, admin, key, action="suspend")
        line.emit(key, "PARE", peer=peer)
        subscribe(line.web, admin, key, revision=3, action="resume")
        call("crm", user, status=401)
        user = line.web.enter(line.web.login("plantao@exemplo.test"), key)
    else:
        from rj_studio_ai.livia_pg import cluster

        token = heritage.deny_token(line.store, key, hashlib.sha256(peer.encode()).hexdigest())
        name, _ = cluster.credentials(*line.store.location(key))
        with cluster.owner(name) as db:
            db.execute("INSERT INTO inherited_revocations VALUES(%s)", (token,))
    assert not call("inbox", user)
    (contact,) = call("crm", user)["customers"]
    assert contact["destinationStopped"] and not contact["conversation"]
    assert {i["kind"]: i["status"] for i in call("tasks", user)["items"]} == {
        "manual": "open",
        "return": "cancelled",
    }
    assert not line.sent


@pytest.mark.parametrize("route", ["crm", "contacts", "agenda"])
@pytest.mark.parametrize("when", ["before", "after", "never"])
def test_old_callback_cannot_follow_a_phone_correction(line, route, when):
    key, user, body = pair(line, True)
    call = line.web.request

    def saved():
        return next(p for p in call("crm", user)["customers"] if p["id"] == body["id"])

    target = saved()
    payload = dict(
        op="lead",
        key=uuid4().hex,
        customer=body["id"],
        service="ret",
        stage="requested",
        action="Confirmar interesse",
        customerVersion=target["version"],
    )
    call("crm", user, payload)
    call(
        "tasks",
        user,
        dict(
            op="create",
            key=uuid4().hex,
            customer=target["id"],
            reason="Separar material",
            due=call("crm", user)["today"],
        ),
    )
    target = saved()
    lead = target["leads"][0]

    def edit(p, phone):
        return call(
            route,
            user,
            dict(
                op="profile" if route == "crm" else "customer",
                key=uuid4().hex,
                id=p["id"],
                name=p["name"],
                phone=phone,
                version=p["version"] if route == "crm" else p["agendaVersion"],
            ),
        )

    edit(target, "+55 (11) 00000-0000")
    assert saved()["leads"][0]["action"] == payload["action"]
    if when != "never":
        line.emit(key, "PARE", peer="+5511000000000")
    if when == "before":
        assert any(t["status"] == "cancelled" for t in call("tasks", user)["items"])
    before = saved()
    edit(before, "11000000001")
    changed = saved()
    assert not changed["contactStopped"] and not changed["conversation"]
    (old,) = changed["leads"]
    assert old["version"] > lead["version"] and not old["action"] and not old["due"]
    assert old["stage"] == "interest"
    call(
        "crm",
        user,
        dict(payload, key=uuid4().hex, service="av1", customerVersion=before["version"]),
        409,
    )
    call(
        "crm",
        user,
        dict(
            payload,
            key=uuid4().hex,
            id=old["id"],
            version=lead["version"],
            customerVersion=changed["version"],
        ),
        409,
    )
    items = call("tasks", user)["items"]
    assert {i["kind"]: i["status"] for i in items if i["customer"] == target["id"]} == {
        "manual": "open",
        "return": "cancelled",
    }
    call(
        "crm",
        user,
        dict(
            payload,
            key=uuid4().hex,
            id=old["id"],
            version=old["version"],
            customerVersion=changed["version"],
        ),
    )
    assert sorted(i["status"] for i in call("tasks", user)["items"] if i["kind"] == "return") == [
        "cancelled",
        "open",
    ]
    assert not line.sent


def test_destination_switch_preserves_the_unread_action_as_cancelled_history(line):
    key, user, body = pair(line, True)
    call = line.web.request
    target = next(c for c in call("crm", user)["customers"] if c["id"] == body["id"])
    data = dict(
        op="lead",
        customer=target["id"],
        service="ret",
        stage="quoted",
        cents=12345,
        action="Perguntar se recebeu o orçamento",
    )
    call("crm", user, dict(data, key=uuid4().hex), 409)
    call("crm", user, dict(data, key=uuid4().hex, customerVersion=target["version"]))
    line.emit(key, "PARE", peer="+5511000000000")
    with line.store.company(key) as db:
        assert db.execute("SELECT count(*) FROM care_tasks").fetchone() == (0,)
    command = dict(
        op="profile",
        key=uuid4().hex,
        id=target["id"],
        version=target["version"],
        phone="11000000009",
    )
    for _ in range(2):
        call("crm", user, command)
    changed = next(c for c in call("crm", user)["customers"] if c["id"] == body["id"])
    (estimate,) = changed["leads"]
    assert estimate["stage"] == "quoted" and not estimate["action"] and estimate["cents"] == 12345
    (task,) = [t for t in call("tasks", user)["items"] if t["customer"] == target["id"]]
    assert task["status"] == "cancelled" and task["action"] == data["action"]
    assert len(task["history"]) == 1 and "troca de telefone" in task["history"][0]["event"]
    assert not line.sent


@pytest.mark.parametrize(
    "body",
    [
        "Não quero mais\nreceber mensagens.\nObrigada.",
        "Já respondi que não\nSTOP\nObrigada",
        "Não\nPor favor, não quero mais receber mensagens.",
    ],
)
def test_offline_upgrade_recovers_a_missed_stop_once_without_interpreting_the_team(line, body):
    from rj_studio_ai.tribel.provision import reconcile_refusals

    tenant, user, first = second_line(line)
    line.emit(tenant, "Outra mensagem na linha nova")
    peer = "+15550003333"
    line.emit(tenant, "Bom dia", peer=peer)
    line.emit(tenant, "PARE\nObrigada", kind="smb.message.created", peer=peer)
    with line.store.company(tenant, write=True) as db:
        # Reproduce an earlier version that stored the peer's full text
        # but failed to register the directive on its own line.
        assert db.execute(
            """UPDATE whatsapp_entries SET body=%s WHERE thread=%s
            AND actor='peer'""",
            (body, first),
        ).rowcount
        assert db.execute("SELECT count(*) FROM whatsapp_stops").fetchone() == (0,)
        assert reconcile_refusals(db) == 1
        revisions = db.execute(
            "SELECT id,mode,revision FROM whatsapp_threads ORDER BY id"
        ).fetchall()
        assert sorted(r[1] for r in revisions) == ["human", "stopped", "stopped"]
        assert db.execute(
            "SELECT mode FROM whatsapp_threads WHERE peer=%s", (peer,)
        ).fetchone() == ("human",)
        assert reconcile_refusals(db) == 0
        assert (
            db.execute("SELECT id,mode,revision FROM whatsapp_threads ORDER BY id").fetchall()
            == revisions
        )
    assert not line.sent
    assert len(line.web.request("inbox", user)) == 3


def test_partial_refusal_between_peer_messages_respects_turn_boundaries(line):
    from rj_studio_ai.tribel.provision import reconcile_refusals

    tenant, owner = line.setup()
    another, manager = line.setup(2)
    peer = "+15550003333"
    line.emit(tenant, "Não quero mais")
    line.emit(another, "receber mensagens.")
    line.emit(tenant, "receber mensagens.", peer=peer)
    assert {t["mode"] for t in line.web.request("inbox", owner)} == {"auto"}
    line.emit(tenant, "receber mensagens.", identity="last", event="packet", wamid="wa")
    line.emit(tenant, "receber mensagens.", identity="last", event="packet", wamid="wa")
    assert sorted(t["mode"] for t in line.web.request("inbox", owner)) == ["auto", "stopped"]
    assert [t["mode"] for t in line.web.request("inbox", manager)] == ["auto"]
    line.emit(tenant, "Não quero mais", peer=peer)
    line.emit(tenant, "Aguarde", kind="smb.message.created", peer=peer)
    line.emit(tenant, "receber mensagens", peer=peer)
    for i, fragments in enumerate(
        [
            ["Quero cancelar", "minha visita amanhã"],
            ["Peço que não", "pare de enviar", "mensagens"],
            ["Não quero mais", "receber mensagens por e-mail"],
        ]
    ):
        test = "+1555000334" + str(i)
        for text in fragments:
            line.emit(tenant, text, peer=test)
    assert len(line.web.request("inbox", owner)) == 5
    with line.store.company(tenant, write=True) as db:
        assert db.execute("SELECT count(*) FROM whatsapp_stops").fetchone() == (1,)
        assert reconcile_refusals(db) == 0
        assert db.execute(
            "SELECT mode FROM whatsapp_threads WHERE peer=%s", (peer,)
        ).fetchone() == ("human",)
    assert not line.sent


def test_offline_split_interruption_uses_channel_epoch_history_and_both_clocks(line):
    from rj_studio_ai.tribel.provision import reconcile_refusals

    key, _ = line.setup()
    for i in range(5):
        peer = "+1555000400" + str(i)
        line.emit(key, "Não quero mais", peer=peer, wamid="first" + str(i))
        line.emit(key, "algo diferente", peer=peer, wamid="last" + str(i))
    with line.store.company(key, write=True) as db:
        assert (
            db.execute("""UPDATE whatsapp_entries SET body='receber mensagens!'
                      WHERE identity LIKE 'last%'""").rowcount
            == 5
        )
        db.execute("""UPDATE whatsapp_entries SET seen_at=seen_at-interval '5 seconds'
                      WHERE identity='first1'""")
        db.execute("""UPDATE whatsapp_entries SET epoch='old'
                      WHERE identity='first2'""")
        # Simulate the older V7 schema, which only retained the latest handback.
        assert db.execute("UPDATE whatsapp_entries SET context_after=NULL").rowcount == 10
        db.execute("""UPDATE whatsapp_threads t SET history_after=e.id
                      FROM whatsapp_entries e WHERE e.identity='first3' AND e.thread=t.id""")
        db.execute("""UPDATE whatsapp_entries SET channel='other'
                      WHERE identity='first4'""")
        assert reconcile_refusals(db) == 1
        assert db.execute("SELECT peer FROM whatsapp_threads WHERE mode='stopped'").fetchall() == [
            ("+15550004000",)
        ]
        assert reconcile_refusals(db) == 0
    assert not line.sent


def test_two_handbacks_cannot_merge_previously_separated_requests(line):
    from rj_studio_ai.tribel.provision import reconcile_refusals

    key, user = line.setup()
    call = line.web.request
    for text in ("Não quero mais", "receber mensagens."):
        line.emit(key, text)
        for resume in (False, True):
            (row,) = call("inbox", user)
            assert row["mode"] == ("human" if resume else "auto")
            call(
                "inbox/control",
                user,
                dict(
                    thread=row["id"],
                    revision=row["revision"],
                    operation=uuid4().hex,
                    resume=resume,
                    reviewed=True,
                ),
            )
    with line.store.company(key, write=True) as db:
        assert (
            db.execute("""UPDATE whatsapp_entries SET happened_at=now(),seen_at=now()
                        WHERE actor='peer'""").rowcount
            == 2
        )
        assert db.execute("SELECT context_after FROM whatsapp_entries ORDER BY id").fetchall() == [
            (0,),
            (db.execute("SELECT min(id) FROM whatsapp_entries").fetchone()[0],),
        ]
        assert reconcile_refusals(db) == 0
        assert db.execute("SELECT count(*) FROM whatsapp_stops").fetchone() == (0,)
        # Pre-020: do not guess whether the two entries preceding the last
        # handback were contiguous. A complete order on either one still holds.
        with db.transaction(force_rollback=True):
            assert db.execute("UPDATE whatsapp_entries SET context_after=NULL").rowcount == 2
            assert reconcile_refusals(db) == 0
            sql = "UPDATE whatsapp_entries SET body='PARE' WHERE body='Não quero mais'"
            assert db.execute(sql).rowcount == 1
            assert reconcile_refusals(db) == 1
            assert db.execute("SELECT count(*) FROM whatsapp_stops").fetchone() == (1,)
    assert call("inbox", user)[0]["mode"] == "auto"
    assert not line.sent


def test_partial_refusal_limits_are_inclusive_monotonic_and_use_both_clocks(line):
    from rj_studio_ai.tribel import inbox, refusals
    from rj_studio_ai.tribel.provision import reconcile_refusals

    key, user = line.setup()
    line.emit(key, "Não quero mais")
    line.emit(key, "Outro texto")
    (row,) = line.web.request("inbox", user)
    with line.store.company(key, write=True) as db:
        thread = inbox.thread(db, row["id"])
        for happened, seen, accepted in (
            (2000001, 0, False),
            (0, 2000001, False),
            (-1, 0, False),
            (0, -1, False),
            (0, 0, True),
            (2000000, 2000000, True),
        ):
            with db.transaction(force_rollback=True):
                assert (
                    db.execute(
                        """UPDATE whatsapp_entries SET
                    happened_at=now()+
                    CASE WHEN body='Outro texto' THEN %s ELSE 0 END * interval '1 microsecond',
                    seen_at=now()+
                    CASE WHEN body='Outro texto' THEN %s ELSE 0 END * interval '1 microsecond',
                    body=CASE WHEN body='Outro texto' THEN 'receber mensagens.' ELSE body END
                    WHERE thread=%s AND actor='peer'""",
                        (happened, seen, row["id"]),
                    ).rowcount
                    == 2
                )
                assert refusals.completed(db, thread) is accepted
                assert reconcile_refusals(db) == int(accepted)
                assert db.execute("SELECT count(*) FROM whatsapp_stops").fetchone() == (
                    int(accepted),
                )
