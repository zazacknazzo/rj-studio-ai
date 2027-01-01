"""Cold migration of synthetic connected access, a published profile and two visits."""

import os
import secrets
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from nacl.exceptions import BadSignatureError
from nacl.signing import SigningKey
from test_agenda_online54 import HEADERS, ORIGIN, configuration, enrolled, start
from test_agenda_online54 import fresh as fresh
from test_agenda_online54 import mailbox as mailbox
from test_luna87_channel import (
    book,
)
from test_luna87_channel import (
    offer as offer,
)
from test_luna87_channel import (
    pytestmark as marks,
)
from test_luna87_channel import (
    salon as salon,
)
from test_luna87_channel import (
    sessions as sessions,
)
from test_luna_team54 import DESK, PRO
from tribel_lab import Line, platform

from rj_studio_ai.livia_pg import cluster, linked_online
from rj_studio_ai.tribel import costs, maintenance, migration, transition
from rj_studio_ai.tribel import legacy_source as legacy
from rj_studio_ai.tribel.archive_data import write

pytestmark = marks
STOP = "+15550009001"
UNASSIGNED = "+15550009002"


@pytest.fixture(autouse=True)
def use_numeric_business_account(monkeypatch):
    import test_ycloud_live

    monkeypatch.setattr(test_ycloud_live, "WABA", "9800123456")


@pytest.fixture
def source(salon, sessions, offer, fresh, mailbox, tmp_path, request):
    assert book(salon, offer)["completed"] == "book"
    company = salon.state.store.pg.desk.company
    key = salon.state.store.pg.desk.company_key
    settings = salon.state.store.settings
    cfg = linked_online.LinkedConfig(
        **dict(configuration().model_dump(), company=company.profile.name),
        company_key=key,
        installation_id=settings.installation_id,
        co_manager="outra@agenda.test",
    )
    root = fresh("access")
    app = linked_online.staff(root, cfg, company, initialize=True)
    with TestClient(app, base_url=ORIGIN, headers=HEADERS) as c:
        admin = start(c, mailbox)
        for email in (settings.v2_manager, cfg.co_manager, DESK, PRO, "semdireitos@agenda.test"):
            c.headers["Authorization"] = "Bearer " + admin
            data = dict(email=email, company=key, role="operator", active=True)
            assert c.post("/api/admin/user", json=data).json()["invited"]
            enrolled(c, email, mailbox[email][0])
    salon.state.journal.change("revoke", participant=STOP)
    if getattr(request, "param", None) in {"unassigned", "refused", "fragments"}:
        # A historical inbound after the original CRM bootstrap. No explicit
        # link and no provisional profile have ever existed for this peer.
        at = "2026-01-01T09:00:00+00:00"
        with salon.state.store.pg.desk._connect() as db:
            identity = db.execute(
                "INSERT INTO conversations(provider,customer_address,created_at,updated_at) "
                "VALUES('ycloud',?,?,?) RETURNING id",
                (UNASSIGNED, at, at),
            ).fetchone()[0]
            for body in {
                "refused": ["Não quero mais\nreceber mensagens.\nObrigada."],
                "unassigned": ["Conversa antiga sem nome"],
                "fragments": ["Não quero", "mais receber", "mensagens."],
            }[request.param]:
                db.execute(
                    "INSERT INTO messages(conversation_id,provider,direction,body,created_at,"
                    "recipient_address) VALUES(?,'ycloud','inbound',?,?,?)",
                    (identity, body, at, settings.ycloud_phone),
                )
    (root / "FREEZE").touch(mode=0o600)
    assert salon.ops.post("/ops/pause").status_code == 200
    salon.close()
    return legacy.Origin(root, tmp_path / "accounts", tmp_path / "channels", cfg)


def test_cold_source(source):
    with legacy.open_source(source) as snap:
        assert snap.key == source.config.company_key
        assert snap.counts["agenda_records"] >= 2
        assert snap.linked.execute(
            "SELECT count(*) FROM agenda_records WHERE kind='visits'"
        ).fetchone() == (2,)
        assert snap.members["semdireitos@agenda.test"]["enabled"] is False
        assert snap.members[DESK]["role"] == "agenda"
        assert snap.members[source.config.co_manager]["role"] == "manager"
        for conn in (snap.linked, snap.access, snap.profile):
            assert conn.execute("SHOW transaction_read_only").fetchone() == ("on",)


def test_freeze_and_authenticated_sources_are_mandatory(source):
    from dataclasses import replace

    from rj_studio_ai.waha_safety import WahaSafetyError

    freeze = source.access / "FREEZE"
    freeze.unlink()
    with pytest.raises(ValueError), legacy.open_source(source):
        pytest.fail("Missing freeze was ignored")
    freeze.touch(mode=0o600)
    other = source.config.model_copy(update={"co_manager": None})
    with (
        pytest.raises((ValueError, RuntimeError)),
        legacy.open_source(replace(source, config=other)),
    ):
        pytest.fail("Incorrect roster was accepted")
    channel = source.channels / source.config.company_key
    journal = channel / "state/control/safety.jsonl"
    initial = journal.read_bytes()
    name, _ = cluster.credentials(source.access, "control")
    with cluster.owner(name), pytest.raises(ValueError), legacy.open_source(source):
        pytest.fail("The source still had an administrative connection")
    with legacy.open_source(source) as snap:
        assert snap.month and snap.cap > 0 and snap.used >= snap.estimated
        with cluster.owner(name), pytest.raises(ValueError):
            snap.guard()
    assert journal.read_bytes() == initial
    with journal.open("ab") as out:
        out.write(b"{}\n")
    with pytest.raises(WahaSafetyError), legacy.open_source(source):
        pytest.fail("Journal mismatch was ignored")
    assert journal.read_bytes() == initial + b"{}\n"


def test_stage(source, tmp_path):
    with platform(tmp_path, samples=False) as store:
        with pytest.raises((ValueError, FileNotFoundError)):
            migration.stage(store, source)
        write(store.root / "FREEZE", b"maintenance\n")
        result = migration.stage(store, source)
        assert result["counts"]["visits"] == 2
        assert migration.stage(store, source) == result
        import psycopg

        assert result["counts"]["blocks"] == 1
        assert result["counts"]["messages"] == 4
        assert result["counts"]["revocations"] == 1
        assert result["counts"]["active"] == 4
        assert result["used"] >= result["estimated"] > 0
        tenant = result["tenant"]
        (store.root / "FREEZE").unlink()
        with store.control() as control:
            assert control.execute("SELECT state FROM tenants").fetchone()["state"] == "quarantine"
            for table in ("channels", "sessions", "challenges", "model_costs"):
                assert control.execute("SELECT count(*) FROM " + table).fetchone()["count"] == 0
            assert not control.execute(
                "SELECT 1 FROM principals WHERE verified_at IS NOT NULL"
            ).fetchall()
            stats = costs.stats(control, tenant)
            assert stats[0]["committed_microbrl"] == result["used"]
            assert stats[0]["settled_microbrl"] == result["estimated"]
            with pytest.raises(psycopg.errors.InsufficientPrivilege), control.transaction():
                control.execute("DELETE FROM origin_imports")
        with store.company(tenant, write=True) as db:
            assert db.execute(
                "SELECT mode,last_inbound,pending FROM whatsapp_threads"
            ).fetchall() == [("human", None, None)]
            assert db.execute("SELECT count(*) FROM whatsapp_entries").fetchone() == (4,)
            assert not db.execute("SELECT 1 FROM whatsapp_jobs").fetchone()
            with pytest.raises(psycopg.errors.InsufficientPrivilege), db.transaction():
                db.execute("DELETE FROM inherited_revocations")
            with pytest.raises(psycopg.errors.InsufficientPrivilege), db.transaction():
                db.execute("TRUNCATE inherited_calendar")
        assert (source.access / "FREEZE").exists()


def test_interrupted_between_databases_and_changed_target(source, tmp_path, monkeypatch):
    def outage(*_):
        raise ConnectionError()

    with platform(tmp_path, samples=False) as store:
        write(store.root / "FREEZE", b"maintenance\n")
        with monkeypatch.context() as m:
            m.setattr(migration, "register", outage)
            with pytest.raises(ConnectionError):
                migration.stage(store, source)
        key = source.config.company_key
        name, _ = cluster.credentials(*store.location(key))
        with cluster.owner(name) as db:
            previous = db.execute("SELECT source,channel FROM origin_proof").fetchone()
        result = migration.stage(store, source)
        assert result["origin"] == previous[0]
        with cluster.owner(name) as db:
            assert db.execute("SELECT source,channel FROM origin_proof").fetchone() == previous
            db.execute("UPDATE agenda_control SET revision=revision+1")
        with pytest.raises(ValueError):
            migration.stage(store, source)
        with cluster.owner(name) as db:
            assert db.execute("SELECT source,channel FROM origin_proof").fetchone() == previous


def test_no_overwrite_of_other_business(source, tmp_path):
    from tribel_lab import request_company

    with platform(tmp_path, samples=False) as store:
        unrelated, _ = request_company(store)
        write(store.root / "FREEZE", b"maintenance\n")
        with pytest.raises(ValueError):
            migration.stage(store, source)
        (store.root / "FREEZE").unlink()
        with store.control() as db:
            assert db.execute("SELECT id FROM tenants").fetchall() == [{"id": unrelated}]
        assert not store.location(source.config.company_key)[0].exists()


OWNER = "ana@aurora.test"


def decide(store, source, key, operation):
    packet = transition.request(store, source, operation)
    observation = None
    if operation in ("preview", "released"):
        observation = transition.Observation(
            command=packet.command,
            ticket=packet.ticket,
            files=packet.files,
            observed=packet.issued,
            revision="2" * 40,
            anchor="a" * 64,
        )
    return transition.sign(
        key.encode(),
        packet,
        source=observation,
        retired=operation == "released",
        instance=store.instance,
        tenant=source.config.company_key,
        operation=operation,
        evidence=packet.report,
    )


def begin(store, source):
    assert not maintenance.freeze(store)["companies"]
    key = SigningKey.generate()
    transition.pin(store, key.verify_key.encode().hex())
    migration.stage(store, source)
    return key


def preview(store, source):
    key = begin(store, source)
    approval = decide(store, source, key, "preview")
    assert not transition.apply(store, source, approval)["traffic"]
    assert maintenance.thaw(store)["companies"] == 1
    line = Line(store)
    who = source.config.company_key
    user = line.web.enter(line.web.login(OWNER), who)
    return line, who, user, key


def test_older_decision_can_only_be_queried_never_reapplied(source, tmp_path):
    import hashlib
    import json

    from rj_studio_ai.tribel import command
    from rj_studio_ai.tribel.storage import CONTROL

    with platform(tmp_path, samples=False) as store:
        key = begin(store, source)
        current = decide(store, source, key, "preview")
        old = current.model_dump()
        old["request"].pop("report")
        previous = [old["request"], old["evidence"], old["source"], False]
        value = json.dumps(previous, separators=(",", ":"), sort_keys=True).encode()
        sig = key.sign(b"Tribel V7 / witnessed transfer\n" + value).signature
        old["signature"] = sig.hex()
        path = tmp_path / "historical"
        command.export(path, old)
        args = command.parser().parse_args(
            ["--root", str(store.root), "cut-status", "--decision", str(path)]
        )
        assert command.execute(args) == dict(
            applied=False, latest=False, operation="preview", previous_format=True
        )
        historical = transition.status_file(path)
        with pytest.raises(ValueError):
            transition.Consent.model_validate(old)
        with pytest.raises(ValueError):
            transition.apply(store, source, historical)
        with pytest.raises(ValueError):
            transition.sign(
                key.encode(),
                historical.request,
                instance=store.instance,
                tenant=current.request.tenant,
                operation="preview",
                evidence=current.evidence,
            )
        with legacy.open_source(source) as snap, migration.target(store, CONTROL, snap) as db:
            assert not db.execute("SELECT 1 FROM transition_events").fetchone()
            db.execute(
                """INSERT INTO transition_events(tenant,operation,state,proof,origin_seal)
                VALUES (%s,%s,'preview',%s,%s)""",
                (
                    snap.key,
                    current.request.command,
                    hashlib.sha256(sig).hexdigest(),
                    current.source.seal(),
                ),
            )
        assert command.execute(args) == dict(
            applied=True, latest=True, operation="preview", previous_format=True
        )
        with pytest.raises(BadSignatureError):
            transition.receipt(store, historical.model_copy(update={"evidence": "a" * 64}))
        with pytest.raises(ValueError):
            transition.receipt(store, current)


def test_preview_restricted_by_role_and_safe_return(source, tmp_path):
    with platform(tmp_path, samples=False) as store:
        line, who, user, key = preview(store, source)
        web = line.web
        call = web.request
        info = call("context", user)
        assert info["preview"] and info["modules"] == ["agenda"]
        data = call("agenda", user)
        assert len(data["staff"]) == 2 and len(data["visits"]) == 2 and data["blocks"]
        assert not any(p["write"] or p["block"] for p in data["staff"])
        for path in ("crm", "business", "inbox", "team", "subscription", "channel", "reports"):
            call(path, user, status=403)
        call("agenda", user, {"op": "visit"}, 403)
        admin = web.admin()
        before = next(v for v in call("tribel", admin)["verticals"] if v["code"] == "beleza")
        call(
            "tribel/vertical",
            admin,
            dict(before, name="Outra instrução", operation=uuid4().hex),
            409,
        )
        call("team", user, dict(email="mais@agenda.test", role="manager"), 403)
        for email in (DESK, PRO):
            person = web.enter(web.login(email), who)
            page = call("agenda", person)
            assert len(page["staff"]) == 1 and page["scheduleOnly"]
            assert not page["staff"][0]["write"]
            call("inbox", person, status=403)
        denied = web.login("semdireitos@agenda.test")
        assert not call("account", denied)["companies"]
        call("account/enter", denied, dict(company=who), 403)
        call(
            "account/signup",
            denied,
            dict(name="Concorrente", vertical="beleza", operation=uuid4().hex),
            403,
        )
        assert not line.sent
        rehearsal_reports(store, signed=False)
        assert maintenance.freeze(store)["companies"] == 1
        with pytest.raises(ValueError):
            decide(store, source, key, "released")
        rollback = decide(store, source, key, "reverted")
        result = transition.apply(store, source, rollback)
        assert result["state"] == "quarantine" and not result["traffic"]
        with pytest.raises(ValueError):
            transition.apply(store, source, rollback)
        with pytest.raises(ValueError):
            decide(store, source, key, "preview")
        with pytest.raises(ValueError):
            maintenance.thaw(store)
        # Negative case with a missing local file. The DB must still deny access.
        (store.root / "FREEZE").unlink()
        call("context", user, status=401)
        with store.control() as db:
            assert db.execute("SELECT count(*) AS n FROM sessions").fetchone()["n"] == 0
            assert not db.execute("SELECT 1 FROM channels").fetchone()
        with legacy.open_source(source) as snap:
            assert snap.counts["messages"] == 4
            assert snap.linked.execute(
                "SELECT count(*) FROM agenda_records WHERE kind='visits'"
            ).fetchone() == (2,)


def test_transition_requires_exact_independent_fresh_decision(source, tmp_path):
    with platform(tmp_path, samples=False) as store:
        key = begin(store, source)
        with pytest.raises(FileExistsError):
            transition.pin(store, SigningKey.generate().verify_key.encode().hex())
        with pytest.raises(ValueError):
            decide(store, source, SigningKey.generate(), "preview")
        with pytest.raises(ValueError):
            decide(store, source, key, "released")
        decision = decide(store, source, key, "preview")
        with pytest.raises(BadSignatureError):
            transition.apply(store, source, decision.model_copy(update={"evidence": "9" * 64}))
        with pytest.raises(ValueError):
            transition.sign(
                key.encode(),
                decision.request,
                instance=store.instance,
                tenant=source.config.company_key,
                operation="reverted",
                evidence="e" * 64,
            )
        late = decision.request.model_copy(update={"issued": decision.request.issued - 601})
        stale = transition.sign(
            key.encode(),
            late,
            instance=store.instance,
            tenant=source.config.company_key,
            operation="preview",
            evidence=late.report,
        )
        with pytest.raises(ValueError):
            transition.apply(store, source, stale)
        # Privileged source mutation represents a different set of accounts.
        name, _ = cluster.credentials(source.access, "control")
        with cluster.owner(name) as db:
            db.execute("UPDATE accounts SET active=false WHERE email=%s", (DESK,))
        with pytest.raises(ValueError):
            transition.apply(store, source, decision)
        name, _ = cluster.credentials(*store.location("control"))
        with cluster.owner(name) as db:
            assert db.execute("SELECT state FROM tenants").fetchall() == [("quarantine",)]
            assert not db.execute("SELECT 1 FROM transition_events").fetchall()


def rehearsal_reports(store, *, signed=True):
    from tribel_lab import custody_reports

    with store.control() as db:
        custody_reports(store, db, signed=signed)


def released(store, source):
    line, tenant, owner, key = preview(store, source)
    line.web.request("agenda", owner)
    rehearsal_reports(store)
    assert maintenance.freeze(store)["companies"] == 1
    decision = decide(store, source, key, "released")
    assert transition.apply(store, source, decision) == dict(
        state="trial", operation="released", traffic=False
    )
    with pytest.raises(ValueError):
        decide(store, source, key, "reverted")
    assert maintenance.thaw(store)["companies"] == 1
    line.web.request("context", owner, status=401)
    with store.control() as db:
        # Advance the email cooldown of this disposable test only.
        db.execute("UPDATE rate_windows SET expires_at=now()-interval '1 minute'")
    return line, tenant, line.web.enter(line.web.login(OWNER), tenant)


def test_released_calendar_has_exact_grants_and_no_replay(source, tmp_path):
    with platform(tmp_path, samples=False) as store:
        line, tenant, owner = released(store, source)
        web = line.web
        call = web.request
        assert call("channel", owner)["state"] == "empty"
        assert not call("business", owner)["simulated"]
        full = call("agenda", owner)
        assert full["manager"] and len(full["staff"]) == 2 and len(full["visits"]) == 2
        for email, edit in ((DESK, True), (PRO, False)):
            user = web.enter(web.login(email), tenant)
            page = call("agenda", user)
            assert len(page["staff"]) == 1 and page["staff"][0]["write"] == edit
            assert not page["staff"][0]["fit"] and not page["staff"][0]["block"]
            assert page["scheduleOnly"] and not page["reception"]
            for other in ("inbox", "crm", "reports", "tasks", "business", "team", "channel"):
                call(other, user, status=403)
        other = web.enter(web.login(source.config.co_manager), tenant)
        assert call("agenda", other)["manager"]
        call("team", other, status=403)
        (thread,) = call("inbox", owner)
        info = call("inbox/" + thread["id"], owner)
        assert info["mode"] == "human" and not info["canReply"]
        assert len(info["messages"]) == 4
        with legacy.open_source(source) as snap:
            creds = dict(
                number=snap.phone,
                waba=snap.waba,
                api=secrets.token_hex(18),
                secret=secrets.token_hex(18),
                verifier="+15550009123",
            )
        line.keys[tenant] = creds
        call("channel/register", owner, dict(creds, waba="123450000"), 409)
        call("channel/register", owner, dict(creds, number="+15550009765"), 409)
        cfg = line.lines[tenant] = call("channel/register", owner, creds)
        line.emit(tenant, text=cfg["challenge"], peer=creds["verifier"])
        assert call("channel", owner)["state"] == "verified"
        line.emit(tenant, identity="book", wamid="wamid.book", peer=info["peer"])
        assert len(call("inbox/" + thread["id"], owner)["messages"]) == 4
        line.emit(tenant, text="Recomeçar", peer=info["peer"])
        assert len(call("inbox", owner)) == 1
        now = call("inbox/" + thread["id"], owner)
        assert len(now["messages"]) == 5 and now["messages"][-1]["state"] == "held"
        assert now["mode"] == "human" and not now["canReply"]
        # Replace the verified route twice. Keep the prior review and customer card.
        from tribel_lab import switch

        for n in range(2):
            switch(line, owner, "disconnect")
            if n == 0:
                # Recreate the older pre-014 layout on this synthetic DB only:
                # the imported thread already moved to a retired verified route.
                from rj_studio_ai.tribel.storage import revisions

                name, _ = cluster.credentials(*store.location(tenant))
                with cluster.owner(name) as db:
                    db.execute(
                        "DELETE FROM whatsapp_accounts WHERE channel NOT IN "
                        "(SELECT channel FROM origin_proof)"
                    )
                    assert db.execute("SELECT count(*) FROM whatsapp_accounts").fetchone() == (1,)
                    db.execute(revisions("company")[14][2])
                    assert db.execute("SELECT count(*) FROM whatsapp_accounts").fetchone() == (2,)
            cfg = line.lines[tenant] = call("channel/register", owner, creds)
            line.emit(tenant, text=cfg["challenge"], peer=creds["verifier"])
            line.emit(tenant, text="Mensagem seguinte", peer=info["peer"])
            assert len(call("inbox", owner)) == 1
            same = call("inbox/" + thread["id"], owner)
            assert (same["mode"], same["customer"]) == ("human", info["customer"])
            assert len(same["messages"]) == 6 + n
        with store.company(tenant) as db:
            old = (
                db.execute("SELECT happened_at FROM whatsapp_entries WHERE external_id='out-1'")
                .fetchone()[0]
                .isoformat()
            )
        line.emit(
            tenant,
            kind="message.updated",
            identity="out-1",
            when=old,
            peer="+15550005555",
            changes={"status": "failed"},
        )
        line.emit(
            tenant,
            kind="message.updated",
            identity="unknown-id",
            when=old,
            peer=info["peer"],
            changes={"status": "read"},
        )
        with store.company(tenant) as db:
            assert not db.execute(
                "SELECT 1 FROM whatsapp_receipts WHERE peer='+15550005555' OR delivery='unknown-id'"
            ).fetchall()
        line.emit(
            tenant,
            kind="message.updated",
            identity="out-1",
            when=old,
            peer=info["peer"],
            changes={"status": "read"},
        )
        line.emit(
            tenant,
            kind="message.updated",
            identity="out-1",
            when=old,
            peer=info["peer"],
            changes={"status": "failed"},
        )
        later = call("inbox/" + thread["id"], owner)
        assert later["messages"][1]["state"] == "read" and len(later["conflicts"]) == 1
        assert not later["canReply"]
        line.emit(tenant, peer=STOP, text="Olá")
        assert sorted(t["mode"] for t in call("inbox", owner)) == ["human", "stopped"]
        assert not line.sent
        with store.company(tenant) as db:
            assert db.execute("SELECT count(*) FROM whatsapp_jobs").fetchone() == (0,)
            assert db.execute("SELECT count(*) FROM whatsapp_stops").fetchone() == (1,)


def test_opening_balance_never_bypasses_business_or_platform_limit(source, tmp_path):
    from tribel_lab import offer as price_plan
    from tribel_lab import subscribe

    with platform(tmp_path, samples=False) as store:
        line, tenant, owner = released(store, source)
        web = line.web
        (base,) = web.request("subscription", owner)["usage"]
        assert base["committed_microbrl"] > 0
        admin = web.admin()
        web.request("tribel/plan", admin, price_plan(cap_microbrl=60000000))
        assert subscribe(web, admin, tenant, revision=3)["revision"] == 4
        data = web.request("subscription", owner)
        assert data["subscription"]["cap_microbrl"] == 30000000
        with store.control() as db:
            db.execute(
                """INSERT INTO channels(id,tenant,position,state,route,phone_key,suffix,
                   credentials,verified_at,epoch,worker,policy,config_revision,tenant_revision,
                   cap,activated_at,expires_at)
                   VALUES (%s,%s,1,'active',%s,%s,'0000','',now(),'epoch','worker','policy',
                   1,4,30000000,now(),now()+interval '1 hour')""",
                (tenant, tenant, tenant, tenant),
            )

        def reserve(company, system):
            with store.control() as db:
                return costs.reserve(
                    db,
                    tenant,
                    4,
                    tenant,
                    secrets.token_hex(32),
                    purpose="answer",
                    inputs=1000,
                    outputs=500,
                    ceiling=company,
                    global_limit=system,
                )

        total = base["committed_microbrl"] + 6000
        with pytest.raises(costs.Closed, match="budget"):
            reserve(total - 1, total)
        with pytest.raises(costs.Closed, match="budget"):
            reserve(total, total - 1)
        assert reserve(total, total).maximum == 6000
        usage = web.request("subscription", owner)["usage"]
        assert sum(r["committed_microbrl"] for r in usage) == total


@pytest.mark.skipif(os.getenv("LIVIA_BROWSER54") != "1", reason="loopback headless")
@pytest.mark.parametrize("engine,width", [("chromium", 1366), ("webkit", 390)])
def test_browser_preview_has_no_edit_or_admin_controls(source, tmp_path, engine, width):
    from tribel_browser import browser

    with platform(tmp_path, samples=False) as store:
        key = begin(store, source)
        transition.apply(store, source, decide(store, source, key, "preview"))
        (store.root / "FREEZE").unlink()
        with browser(store, engine, width) as b:
            p = b.page
            p.goto(b.origin)
            b.enter(OWNER)
            p.get_by_text("Agenda em consulta.", exact=False).first.wait_for()
            for path in ("equipe", "assistente", "conversas", "assinatura"):
                assert not p.locator(f'a[href="#{path}"]').count()
            assert not p.locator("#ag-team,#ag-block,#ag-new").count()
            p.locator("#ag-next").click()
            visits = p.locator(".ag-scroll [data-visit]")
            visits.first.wait_for()
            assert visits.count() >= 2
            assert not p.locator(".ag-scroll [data-visit][draggable=true]").count()
            b.capture("preview-schedule")


def test_withdrawal_of_freeze_prevents_final_commit(source, tmp_path, monkeypatch):
    with platform(tmp_path, samples=False) as store:
        line, tenant, user, key = preview(store, source)
        line.web.request("agenda", user)
        rehearsal_reports(store)
        write(store.root / "FREEZE", b"maintenance\n")
        approval = decide(store, source, key, "released")
        original = migration.operator_record

        def lose_marker(control, company, operation):
            original(control, company, operation)
            (source.access / "FREEZE").unlink()

        monkeypatch.setattr(migration, "operator_record", lose_marker)
        with pytest.raises(ValueError):
            transition.apply(store, source, approval)
        assert not store.available()
        name, _ = cluster.credentials(*store.location("control"))
        with cluster.owner(name) as db:
            assert db.execute("SELECT state FROM transition_events").fetchall() == [("preview",)]
            assert db.execute("SELECT state,revision FROM tenants").fetchall() == [("trial", 2)]
            assert db.execute(
                "SELECT count(*) FROM sessions WHERE tenant=%s", (tenant,)
            ).fetchone() == (1,)
            assert not db.execute(
                "SELECT 1 FROM admin_events WHERE event='migration.released'"
            ).fetchall()


@pytest.mark.parametrize("decision", ["reverted", "released"])
def test_captured_month_is_stable_and_clock_cannot_move_backwards(
    source, tmp_path, monkeypatch, decision
):
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo

    zone = ZoneInfo("America/Sao_Paulo")
    now = datetime.now(zone)
    next_month = (now.replace(day=26) + timedelta(days=7)).replace(
        day=1, hour=0, minute=0, second=0, microsecond=0
    )
    boundary = int(next_month.timestamp() * 1000)
    with platform(tmp_path, samples=False) as store:
        last = max(legacy.now_ms(), boundary - 60000)
        monkeypatch.setattr(legacy, "now_ms", lambda: last)
        line, tenant, owner, key = preview(store, source)
        line.web.request("agenda", owner)
        rehearsal_reports(store)
        with store.control() as db:
            prior = db.execute("SELECT period,used,estimated,proof FROM origin_imports").fetchone()
            assert prior["used"] > 0 and prior["period"].month == now.month
        write(store.root / "FREEZE", b"maintenance\n")
        monkeypatch.setattr(legacy, "now_ms", lambda: boundary - 62 * 86400 * 1000)
        with pytest.raises(ValueError):
            decide(store, source, key, decision)
        monkeypatch.setattr(legacy, "now_ms", lambda: boundary + 60000)
        with legacy.open_source(source) as snap:
            assert snap.used == snap.estimated == 0
        packet = decide(store, source, key, decision)
        assert packet.request.ticket == prior["proof"]
        assert not transition.apply(store, source, packet)["traffic"]
        name, _ = cluster.credentials(*store.location("control"))
        with cluster.owner(name) as db:
            assert db.execute(
                "SELECT period,used,estimated,proof FROM origin_imports"
            ).fetchone() == tuple(prior.values())


def test_reenabling_an_imported_person_never_grants_more_staff(source, tmp_path):
    name, _ = cluster.credentials(source.access, "control")
    with cluster.owner(name) as db:
        db.execute("UPDATE accounts SET active=false WHERE email=%s", (PRO,))
    with platform(tmp_path, samples=False) as store:
        line, tenant, owner = released(store, source)
        web = line.web
        for email in (PRO, "semdireitos@agenda.test"):
            person = web.login(email)
            assert not web.request("account", person)["companies"]
            entry = next(t for t in web.request("team", owner) if t["email"] == email)
            web.request("team", owner, dict(entry, enabled=True))
            user = web.enter(person, tenant)
            staff = web.request("agenda", user)["staff"]
            if email == PRO:
                assert len(staff) == 1 and staff[0]["name"] == "Sol Melo" and not staff[0]["write"]
            else:
                assert not staff
            web.request("business", user, status=403)


def test_workstation_can_approve_only_the_private_preview_requested(source, tmp_path, monkeypatch):
    import hashlib
    import json
    from contextlib import ExitStack

    from rj_studio_ai.tribel import command, station
    from rj_studio_ai.tribel.storage import private

    def remote(*argv):
        return command.execute(command.parser().parse_args(list(map(str, argv))))

    def local(*argv):
        with monkeypatch.context() as m:
            m.setattr(cluster, "ROOT", tmp_path / "no-access")
            return station.execute(station.options().parse_args(list(map(str, argv))))

    def read(path):
        return json.loads(private(path))

    with platform(tmp_path, samples=False) as store, ExitStack() as reset:
        root = tmp_path / "mounted"
        root.mkdir(mode=0o700)
        for kind in ("profile", "access", "channels"):
            old = getattr(source, kind)
            old.rename(root / kind)
            reset.callback((root / kind).rename, old)
        cfg = tmp_path / "linked.json"
        fields = source.config.model_dump()
        for secret in ("smtp_user", "smtp_password", "mfa_key"):
            fields[secret] = fields[secret].get_secret_value()
        command.export(cfg, fields)
        plan = tmp_path / "plan"
        command.export(
            plan,
            dict(
                installation=store.instance,
                endpoint="https://ledger.tribel.test/v7",
                global_microbrl=120000,
            ),
        )
        bundle = tmp_path / "bundle"
        local("generate", "--plan", plan, "--target", bundle)
        shared = ("--root", store.root)
        origin = ("--origin", root, "--config", cfg)
        planned = tmp_path / "actual.json"
        with pytest.raises(FileNotFoundError):
            remote(*shared, "import", *origin, "--out", planned)
        remote(*shared, "freeze")
        assert remote(*shared, "pin", "--public", bundle / "server" / "transition.pub") == dict(
            pinned=True
        )
        alias = tmp_path / "alias"
        alias.symlink_to(tmp_path, target_is_directory=True)
        occupied = private(plan)
        with monkeypatch.context() as p:

            def no_transfer(*args, **kwargs):
                pytest.fail("Um caminho de saída inválido iniciou uma transferência")

            p.setattr(migration, "stage", no_transfer)
            p.setattr(transition, "request", no_transfer)
            for task in ("import", "cut-request"):
                extra = ["--operation", "preview"] if task == "cut-request" else []
                for bad in (
                    root / "blocked",
                    root / "profile" / "blocked",
                    store.root / "blocked",
                    plan,
                    alias / "blocked",
                    tmp_path / "gone" / "blocked",
                ):
                    with pytest.raises((ValueError, FileExistsError, FileNotFoundError)):
                        remote(*shared, task, *origin, *extra, "--out", bad)
        assert private(plan) == occupied
        assert not any((store.root / "companies").iterdir())
        assert not any(f.name == "blocked" for f in root.rglob("*"))
        assert remote(*shared, "import", *origin, "--out", planned) == dict(saved=True)
        req = tmp_path / "request"
        remote(*shared, "cut-request", *origin, "--operation", "preview", "--out", req)
        request = read(req)
        assert request["ticket"] == read(planned)["proof"]
        decision = {
            name: request[name]
            for name in ("tenant", "installation", "command", "operation", "state", "ticket")
        }
        decision["evidence"] = hashlib.sha256(private(planned)).hexdigest()
        ok = tmp_path / "checked"
        command.export(ok, decision)
        changed = tmp_path / "changed"
        command.export(changed, decision | dict(operation="released"))
        signed = tmp_path / "consent"
        sign = (
            "sign-cut",
            "--station",
            bundle / "station",
            "--request",
            req,
            "--evidence",
            planned,
            "--out",
            signed,
        )
        with pytest.raises(ValueError):
            local(*sign, "--form", changed)
        substituted = tmp_path / "substituted"
        command.export(substituted, read(planned) | {"proof": "1" * 64})
        with pytest.raises(ValueError):
            local(*(substituted if f == planned else f for f in sign), "--form", ok)
        changed_total = tmp_path / "altered-report"
        command.export(changed_total, read(planned) | dict(used=0))
        rehashed = tmp_path / "altered-form"
        command.export(
            rehashed, decision | dict(evidence=hashlib.sha256(private(changed_total)).hexdigest())
        )
        with pytest.raises(ValueError):
            local(*(changed_total if f == planned else f for f in sign), "--form", rehashed)
        assert not signed.exists()
        assert local(*sign, "--form", ok) == dict(saved=True)
        assert read(signed)["evidence"] == decision["evidence"]
        receipt = (*shared, "cut-status", "--decision", signed)
        assert remote(*receipt) == dict(applied=False, operation="preview", latest=False)
        assert remote(*shared, "cut-apply", *origin, "--decision", signed) == dict(
            operation="preview", state="trial", traffic=False
        )
        assert remote(*receipt) == dict(applied=True, operation="preview", latest=True)
        with pytest.raises(ValueError):
            remote(*shared, "cut-apply", *origin, "--decision", signed)
        assert remote(*receipt) == dict(applied=True, operation="preview", latest=True)
        fake = tmp_path / "fake"
        command.export(fake, read(signed) | {"evidence": "1" * 64})
        with pytest.raises(BadSignatureError):
            remote(*shared, "cut-status", "--decision", fake)
        assert remote(*shared, "thaw")["companies"] == 1
        with store.control() as db:
            assert not db.execute("SELECT 1 FROM channels").fetchone()
            assert (
                db.execute("SELECT state FROM transition_events").fetchone()["state"] == "preview"
            )


def test_release_needs_new_original_measurement_even_if_the_mounted_copy_is_unchanged(
    source, tmp_path
):
    from rj_studio_ai.tribel import source_files

    with platform(tmp_path, samples=False) as store:
        line, tenant, owner, key = preview(store, source)
        line.web.request("agenda", owner)
        rehearsal_reports(store)
        maintenance.freeze(store)
        packet = transition.request(store, source, "released")
        original = transition.Observation(
            command=packet.command,
            observed=packet.issued,
            revision="2" * 40,
            anchor="a" * 64,
            files=packet.files,
            ticket=packet.ticket,
        )
        assert original.seal() == packet.baseline
        assert (
            source_files.package(source.access, source.profile, source.channels, store.instance)
            == packet.files
        )
        args = dict(
            instance=store.instance, tenant=tenant, operation="released", evidence=packet.report
        )
        with pytest.raises(ValueError):
            transition.sign(key.encode(), packet, **args, source=original)
        for change in (
            None,
            {"anchor": "b" * 64},
            {"revision": "b" * 40},
            {"files": "c" * 64},
            {"command": uuid4().hex},
            {"ticket": "d" * 64},
            {"observed": packet.issued - 1},
            {"observed": packet.issued + 601},
        ):
            altered = None if change is None else original.model_copy(update=change)
            with pytest.raises(ValueError):
                transition.sign(key.encode(), packet, **args, retired=True, source=altered)
        ready = transition.sign(key.encode(), packet, **args, source=original, retired=True)
        for change in ({"retired": False}, {"source": None}):
            with pytest.raises(ValueError):
                transition.apply(store, source, ready.model_copy(update=change))
        with pytest.raises(BadSignatureError):
            changed = original.model_copy(update={"observed": original.observed + 1})
            transition.apply(store, source, ready.model_copy(update={"source": changed}))
        assert transition.receipt(store, ready)["applied"] is False
        assert transition.apply(store, source, ready)["traffic"] is False
        assert transition.receipt(store, ready)["applied"] is True


def test_preview_without_witness_can_be_reverted_but_never_promoted(source, tmp_path):
    with platform(tmp_path, samples=False) as store:
        key = begin(store, source)
        req = transition.request(store, source, "preview")
        display = transition.sign(
            key.encode(),
            req,
            instance=store.instance,
            tenant=req.tenant,
            operation="preview",
            evidence=req.report,
        )
        assert not transition.apply(store, source, display)["traffic"]
        maintenance.thaw(store)
        line = Line(store)
        user = line.web.enter(line.web.login(OWNER), req.tenant)
        line.web.request("agenda", user)
        rehearsal_reports(store)
        maintenance.freeze(store)
        with pytest.raises(ValueError):
            transition.request(store, source, "released")
        cancel = decide(store, source, key, "reverted")
        assert transition.apply(store, source, cancel)["state"] == "quarantine"
        assert transition.receipt(store, display) == dict(
            applied=True, latest=False, operation="preview"
        )


@pytest.mark.parametrize("source", ["refused", "fragments"], indirect=True)
def test_legacy_multiline_refusal_not_in_journal_survives_cold_stage(source, tmp_path):
    import hashlib

    with platform(tmp_path, samples=False) as store:
        write(store.root / "FREEZE", b"maintenance\n")
        result = migration.stage(store, source)
        assert result["counts"]["revocations"] == 2
        assert migration.stage(store, source) == result
        with legacy.open_source(source) as snap:
            assert hashlib.sha256(UNASSIGNED.encode()).hexdigest() in snap.stops
        with maintenance.inspect(store, result["tenant"]) as db:
            assert db.execute(
                """SELECT mode, pending,last_inbound FROM whatsapp_threads
                WHERE peer=%s""",
                (UNASSIGNED,),
            ).fetchone() == ("stopped", None, None)
            assert db.execute("SELECT count(*) FROM inherited_revocations").fetchone() == (2,)


def previous_contact(source, store):
    line, tenant, owner = released(store, source)
    call = line.web.request
    (item,) = [t for t in call("inbox", owner) if t["preview"] == "Conversa antiga sem nome"]
    ref = item["id"]
    data = call("inbox/" + ref, owner)
    assert data["mode"] == "human" and not data["customer"] and data["identityReview"]
    with legacy.open_source(source) as snap:
        details = line.keys[tenant] = dict(
            number=snap.phone,
            waba=snap.waba,
            api=secrets.token_hex(18),
            secret=secrets.token_hex(18),
            verifier="+15550009123",
        )
    cfg = line.lines[tenant] = call("channel/register", owner, details)
    line.emit(tenant, text=cfg["challenge"], peer=details["verifier"])
    line.emit(tenant, text="Nova mensagem sem cadastro", peer=UNASSIGNED)
    thread = call("inbox/" + ref, owner)
    assert not thread["customer"] and thread["identityReview"]
    assert len(thread["messages"]) == 2 and thread["messages"][-1]["state"] == "held"
    return line, tenant, owner, thread


@pytest.mark.parametrize("source", ["unassigned"], indirect=True)
def test_recover_missing_legacy_card_only_after_review_without_replay(source, tmp_path):
    with platform(tmp_path, samples=False) as store:
        line, tenant, user, item = previous_contact(source, store)
        call = line.web.request
        ref = item["id"]
        assert item["canCreateContact"]
        cmd = dict(operation=uuid4().hex, thread=ref, revision=item["revision"], reviewed=True)
        call("inbox/contact", user, cmd | dict(reviewed=False), 409)
        other = line.web.enter(line.web.login(DESK), tenant)
        call("inbox/contact", other, cmd, 403)
        call("inbox/control", user, cmd | dict(resume=True), 409)
        line.emit(tenant, text="Oi, sou eu", peer=UNASSIGNED)
        call("inbox/contact", user, cmd, 409)
        ready = call("inbox/" + ref, user)
        cmd.update(revision=ready["revision"])
        result = call("inbox/contact", user, cmd)
        assert call("inbox/contact", user, cmd) == result
        current = call("inbox/" + ref, user)
        assert current["mode"] == "human" and not current["canCreateContact"]
        assert current["provisional"] and current["customer"] == result["customer"]
        assert current["revision"] > cmd["revision"] and current["messages"] == ready["messages"]
        call(
            "inbox/contact",
            user,
            cmd | dict(operation=uuid4().hex, revision=current["revision"]),
            409,
        )
        (card,) = [p for p in call("crm", user)["customers"] if p["conversation"] == ref]
        assert not card["name"] and card["phone"] == UNASSIGNED
        assert not card["preferences"] and not card["leads"]
        assert not any(r["id"] == card["id"] for r in call("agenda", user)["customers"])
        call(
            "inbox/control",
            user,
            cmd | dict(operation=uuid4().hex, revision=current["revision"], resume=True),
        )
        assert call("inbox/" + ref, user)["mode"] == "auto"
        with store.company(tenant) as db:
            assert db.execute(
                "SELECT count(*) FROM whatsapp_jobs WHERE thread=%s", (ref,)
            ).fetchone() == (0,)
        assert not line.sent


@pytest.mark.skipif(os.getenv("LIVIA_BROWSER54") != "1", reason="loopback headless")
@pytest.mark.parametrize("source", ["unassigned"], indirect=True)
def test_manual_creation_keeps_the_imported_thread_on_hold_and_obeys_block(source, tmp_path):
    from tribel_browser import browser

    with platform(tmp_path, samples=False) as store:
        line, tenant, user, item = previous_contact(source, store)
        call = line.web.request
        ref = item["id"]
        with browser(store, "webkit", 390, web=line.web) as b:
            p = b.page
            p.goto(b.origin)
            b.enter(source.config.co_manager)
            b.navigate("conversas")
            p.locator("#threads .thread-item").filter(has_text="Nova mensagem sem cadastro").click()
            b.expect(p.locator("[data-identity]")).to_contain_text("sem uma ficha")
            b.expect(p.locator('[data-command="resume"]')).to_have_count(0)
            p.locator('[data-command="contact"]').click()
            p.locator("#modal [type=submit]").click()
            assert p.locator("#modal").is_visible()
            p.locator("#modal [type=checkbox]").check()
            p.locator("#modal [type=submit]").click()
            p.get_by_role("link", name="Ver ficha").wait_for()
            b.expect(p.locator('[data-command="contact"]')).to_have_count(0)
            assert call("inbox/" + ref, user)["mode"] == "human"
            p.get_by_role("link", name="Ver ficha").click()
            b.expect(p.locator("main")).to_contain_text("Contato provisório")
            b.expect(p.locator("main")).not_to_contain_text("Conversa antiga sem nome")
            assert not line.sent


@pytest.mark.parametrize("source", ["unassigned"], indirect=True)
def test_no_card_after_an_imported_contact_refuses_messages(source, tmp_path):
    with platform(tmp_path, samples=False) as store:
        line, tenant, user, item = previous_contact(source, store)
        ref = item["id"]
        line.emit(tenant, text="PARE", peer=UNASSIGNED)
        current = line.web.request("inbox/" + ref, user)
        assert current["mode"] == "stopped" and not current["canCreateContact"]
        for point in (item, current):
            line.web.request(
                "inbox/contact",
                user,
                dict(operation=uuid4().hex, thread=ref, revision=point["revision"], reviewed=True),
                409,
            )
        assert not line.web.request("inbox/" + ref, user)["customer"]
        assert not line.sent


def test_specific_risk_acceptance_never_grants_traffic(source, tmp_path, monkeypatch):
    import hashlib
    import time

    from rj_studio_ai.tribel import activation, pilot_exception

    with platform(tmp_path, samples=False) as store:
        line, tenant, owner, key = preview(store, source)
        with store.control() as db:
            row = db.execute("""SELECT proof,line FROM origin_imports""").fetchone()
            seal = db.execute("SELECT origin_seal FROM transition_events").fetchone()["origin_seal"]
        now = int(time.time()) + 1
        a = pilot_exception.Acceptance(
            installation=store.instance,
            tenant=tenant,
            ticket=row["proof"],
            line=row["line"],
            baseline=seal,
            issued=now - 1,
            until=now + 3600,
            scope="free-pilot-and-first-line-without-recovery",
        )
        risk = store.root / "pilot-risk.json"

        def accept(req):
            risk.write_bytes(pilot_exception.issue(key.encode(), req).model_dump_json().encode())
            risk.chmod(0o600)

        accept(a)
        with store.control() as db, pytest.raises(ValueError):
            pilot_exception.verify(store, db, tenant, releasing=True)
        monkeypatch.setattr(
            pilot_exception, "PILOT", hashlib.sha256(key.verify_key.encode()).hexdigest()
        )
        accept(a)
        with store.control() as db, pytest.raises(ValueError):
            activation.covered(store, db, tenant)
        line.web.request("agenda", owner)
        maintenance.freeze(store)
        for field in ("installation", "baseline", "ticket", "line"):
            accept(a.model_copy(update={field: "f" * 64}))
            with pytest.raises(ValueError):
                decide(store, source, key, "released")
        accept(a)
        decision = decide(store, source, key, "released")
        risk.unlink()
        with pytest.raises(ValueError):
            transition.apply(store, source, decision)
        accept(a)
        assert not transition.apply(store, source, decision)["traffic"]
        maintenance.thaw(store)
        from rj_studio_ai.tribel import billing

        assert billing.roll(store) == 0
        with store.control() as db:
            assert db.execute("SELECT plan,state FROM tenants").fetchall() == [
                dict(plan="piloto-rj", state="active")
            ]
            assert not db.execute("SELECT 1 FROM invoices").fetchone()
            activation.covered(store, db, tenant)
            assert not pilot_exception.verify(store, db, uuid4().hex, releasing=False)
            assert not db.execute("SELECT 1 FROM channels").fetchone()


def test_retired_workspace_only_blocks_replays(source, tmp_path, monkeypatch):
    from types import SimpleNamespace

    from rj_studio_ai.tribel import heritage

    digest = heritage.logical_identity("old-id")
    original = legacy.archived_receipts

    def closed(j, linked):
        binding = linked.execute("SELECT binding FROM livia_channel").fetchone()[0]
        state = dict(
            owner_binding=binding,
            owner_persona=None,
            owner_seen={digest},
            owner_archive={"old": {"digest": "a" * 64}},
        )
        for change in (
            dict(owner_binding="foreign"),
            dict(owner_persona="old"),
            dict(owner_seen=set()),
            dict(owner_seen={"bad"}),
            dict(owner_archive={}),
        ):
            with pytest.raises(ValueError):
                original(SimpleNamespace(**(state | change)), linked)
        return original(SimpleNamespace(**state), linked)

    monkeypatch.setattr(legacy, "archived_receipts", closed)
    with platform(tmp_path, samples=False) as store:
        write(store.root / "FREEZE", b"maintenance\n")
        tenant = migration.stage(store, source)["tenant"]
        (store.root / "FREEZE").unlink()
        with store.company(tenant, write=True) as db:
            line = {"tenant": tenant}
            assert heritage.duplicate(store, db, line, "new-event", "old-id", [])
            assert not heritage.duplicate(store, db, line, "new-event", "new-id", [])
            assert not db.execute(
                "SELECT 1 FROM inherited_receipts WHERE digest=%s", (digest,)
            ).fetchone()
