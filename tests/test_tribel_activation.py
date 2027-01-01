"""Verified business + independent approval, only against workerd and signed fixtures."""

import os
from datetime import date
from uuid import uuid4

import pytest

pytest.importorskip("psycopg")
from tribel_lab import (
    authority,
    check_business,
    isolated,
    line_fixture,  # noqa: F401
    offer,
    operating,
    permit,
    profile,
    signed_business,
    subscribe,
    switch,
)

from rj_studio_ai.tribel import activation, billing
from rj_studio_ai.tribel import authority as ledger

pytestmark = [isolated, pytest.mark.skipif(os.getenv("LIVIA_WORKER_TEST") != "1", reason="workerd")]


def test_new_owner_scope_real_verification_and_worker_restart(line):
    key, user, admin = signed_business(line)
    switch(line, user, status=409)
    call = line.web.request
    with authority(line.store.instance) as lab:
        with activation.Run(line.store, lab.runtime, client=line.client) as runner:
            with (
                pytest.raises(BlockingIOError),
                activation.Run(line.store, lab.runtime, client=line.client),
            ):
                pass
            assert switch(line, user)["state"] == "requested"
            assert not runner.activate(key)
            with pytest.raises(activation.Blocked, match="limit"):
                permit(line, key, lab, cap=100001)
            packet = permit(line, key, lab)
            line.emit(key, text="Antes")
            assert runner.activate(key)
            assert call("channel", user)["state"] == "active"
            line.emit(key, text="Depois")
            tid = call("inbox", user)[0]["id"]
            states = [x["state"] for x in call("inbox/" + tid, user)["messages"]]
            assert states == ["held", "queued"]
            assert not line.sent
            # Simulate an abrupt process death with its local record left behind.
            runner._lock.close()
            runner._lock = None
        with activation.Run(line.store, lab.runtime, client=line.client) as restarted:
            assert call("channel", user)["state"] == "paused"
            assert all(x["state"] == "held" for x in call("inbox/" + tid, user)["messages"])
            assert restarted.flush_revocations() == 1
            assert not lab.runtime.command(key, "status")["active"]
            with pytest.raises(ledger.Denied):
                activation.authorize(lab.operator, packet, revision=2)
            switch(line, user)
            assert not restarted.activate(key)
            permit(line, key, lab)
            assert restarted.activate(key)
            line.emit(key, "PARE")
            assert restarted.mirror_stops(key) == 1 and restarted.mirror_stops(key) == 0
            assert all(x["state"] == "held" for x in call("inbox/" + tid, user)["messages"])
        assert call("channel", user)["state"] == "paused"


def test_queued_revocation_survives_interruption_and_rejects_late_approval(line):
    key, user, _ = signed_business(line)
    with (
        authority(line.store.instance) as lab,
        activation.Run(line.store, lab.runtime, client=line.client) as runner,
    ):
        switch(line, user)
        packet = activation.request_packet(
            line.store, key, expires_ms=activation.now_ms() + 60000, cap=50000, calls=20, sends=10
        )
        switch(line, user, "pause")
        lab.fail = "retire"
        assert not runner.flush_revocations()
        lab.fail = None
        assert runner.flush_revocations() == 1 and not runner.flush_revocations()
        with pytest.raises(ledger.Denied):
            activation.authorize(lab.operator, packet, revision=0)
        assert not line.sent


def test_plan_change_only_at_boundary_and_expired_worker_is_fenced(line, monkeypatch):
    now = date(2026, 12, 30)
    monkeypatch.setattr(billing, "today", lambda _: now)
    with operating(line) as (key, user, admin, lab, run):
        web = line.web
        web.request("tribel/plan", admin, offer("extra", modules=["crm", "agenda"]))
        subscribe(web, admin, key, 3, "plan", plan="extra")
        line.emit(key, "Ativo")
        subscribe(web, admin, key, 4, "cancel_change")
        line.emit(key, "Ainda ativo")
        tid = web.request("inbox", user)[0]["id"]
        assert [x["state"] for x in web.request("inbox/" + tid, user)["messages"]] == [
            "queued",
            "queued",
        ]
        subscribe(web, admin, key, 5, "plan", plan="extra")
        now = date(2027, 1, 30)
        assert billing.roll(line.store) == 1
        assert web.request("channel", user)["state"] == "paused"
        assert run.flush_revocations() == 1
        web.request("inbox", user, status=403)
        with line.store.control() as db:
            db.execute("UPDATE dispatch_boot SET seen_at=now()-interval '61 seconds'")
        with pytest.raises(activation.Blocked, match="stale"):
            run.beat()


def test_edited_company_stops_live_channel_and_invalidates_rehearsal(line):
    with operating(line) as (key, user, _, lab, run):
        profile(line.web, user, name="Outra")
        assert line.web.request("channel", user)["state"] == "paused"
        assert run.flush_revocations() == 1
        switch(line, user, status=409)
        check_business(line.web, user)
        switch(line, user)
        assert not run.activate(key)
        assert not line.sent


def test_cannot_activate_replaced_or_disconnected_provider(line):
    key, user, _ = signed_business(line)
    with (
        authority(line.store.instance) as lab,
        activation.Run(line.store, lab.runtime, client=line.client) as runner,
    ):
        switch(line, user)
        permit(line, key, lab)
        line.keys[key]["waba"] = uuid4().hex
        with pytest.raises(activation.Blocked, match="verification"):
            runner.activate(key)
        assert line.web.request("channel", user)["state"] == "requested"
        assert not line.sent


def test_real_clients_refused_and_revocation_during_account_check(line, monkeypatch):
    import httpx

    from rj_studio_ai.providers.openai import OpenAIReplyGenerator
    from rj_studio_ai.tribel import dispatch

    key, user, _ = signed_business(line)
    with (
        authority(line.store.instance) as lab,
        activation.Run(line.store, lab.runtime, client=line.client) as runner,
    ):
        with pytest.raises(ValueError), httpx.Client(trust_env=False) as client:
            activation.Run(line.store, lab.runtime, client=client)
        with pytest.raises(ValueError):
            dispatch.Dispatcher(runner, fixture=OpenAIReplyGenerator(api_key="test"))
        switch(line, user)
        packet = permit(line, key, lab)
        original = activation.YCloudAPI.account

        def interrupt(*args):
            original(*args)
            lab.operator.command(key, "pause", epoch=packet["grant"]["epoch"])

        monkeypatch.setattr(activation.YCloudAPI, "account", interrupt)
        with pytest.raises(activation.Blocked, match="channel.policy"):
            runner.activate(key)
        assert line.web.request("channel", user)["state"] == "requested"


def test_no_live_boot_or_owner_authorization_during_slow_recovery(line, monkeypatch):
    key, user, _ = signed_business(line)
    recover = activation.Run.recover
    with line.store.control() as db:
        db.execute(
            """INSERT INTO dispatch_boot(id,seen_at)
                VALUES(%s,clock_timestamp())""",
            (uuid4().hex,),
        )

    def slow(runner):
        with line.store.control() as db:
            assert not activation.ingress.active_boot(db)
        switch(line, user, status=409)
        # Advance the age of any existing lease without waiting for real time.
        with line.store.control() as db:
            db.execute("UPDATE dispatch_boot SET seen_at=now()-interval '90 seconds'")
        recover(runner)
        with line.store.control() as db:
            assert not activation.ingress.active_boot(db)

    monkeypatch.setattr(activation.Run, "recover", slow)
    with (
        authority(line.store.instance) as lab,
        activation.Run(line.store, lab.runtime, client=line.client) as runner,
    ):
        runner.beat()
        assert switch(line, user)["state"] == "requested"
        assert not runner.activate(key)
        assert not line.sent


@pytest.mark.parametrize("action", ["disconnect", "request"])
def test_failed_retention_cannot_strand_queued_messages_on_line_change(line, monkeypatch, action):
    with operating(line) as (key, user, _, lab, run):
        line.emit(key, "Bom dia")
        with monkeypatch.context() as patch:

            def offline(*a, **kw):
                raise ConnectionError()

            patch.setattr(line.store, "company", offline)
            assert switch(line, user, "pause")["state"] == "paused"
        assert line.web.request("reports", user)["service"]["waiting"] == 1
        switch(line, user, action)
        assert run.flush_revocations() == 1
        assert line.web.request("reports", user)["service"]["waiting"] == 0
        with line.store.company(key) as db:
            assert db.execute("SELECT state FROM whatsapp_entries").fetchall() == [("held",)]
        assert not line.sent


def test_new_request_after_recovery_clears_closed_custody_incidents(line):
    from tribel_lab import custody_reports

    from rj_studio_ai.tribel import observe

    key, user, _ = signed_business(line)
    with (
        authority(line.store.instance) as lab,
        activation.Run(line.store, lab.runtime, client=line.client) as run,
    ):
        switch(line, user)
        with line.store.control() as db:
            activation.pause(db, key, "custody.unproven")
            observe.signal(db, "custody.missing_business", tenant=key)
            custody_reports(line.store, db)
            activation.covered(line.store, db, key)
        assert run.flush_revocations() == 1
        switch(line, user)
        permit(line, key, lab)
        assert run.activate(key)
        with line.store.control() as db:
            rows = db.execute(
                "SELECT resolved_at FROM incidents WHERE tenant=%s AND code LIKE 'custody.%%'",
                (key,),
            ).fetchall()
            assert len(rows) == 2 and all(row["resolved_at"] for row in rows)


def test_recovered_stops_are_mirrored_in_batches_before_any_activation(line):
    from tribel_lab import Model

    from rj_studio_ai.tribel import dispatch, scheduler

    key, user, _ = signed_business(line)
    with (
        authority(line.store.instance) as lab,
        activation.Run(line.store, lab.runtime, client=line.client) as runner,
    ):
        switch(line, user)
        permit(line, key, lab)
        engine = dispatch.Dispatcher(runner, fixture=Model().transport)
        with line.store.company(key, write=True) as db:
            db.execute("""INSERT INTO whatsapp_stops(participant)
                SELECT lpad(i::text,64,'0') FROM generate_series(1,101) i""")
        row = scheduler.due(runner, [], 1)[0]
        assert scheduler.serve(engine, row) == "awaiting"
        assert line.web.request("channel", user)["state"] == "requested"
        with line.store.company(key) as db:
            assert db.execute(
                "SELECT count(*) FROM whatsapp_stops WHERE NOT witnessed"
            ).fetchone() == (1,)
        row = scheduler.due(runner, [], 1)[0]
        assert scheduler.serve(engine, row) == "activated"
        with line.store.company(key) as db:
            assert db.execute("SELECT count(*) FROM whatsapp_stops WHERE witnessed").fetchone() == (
                101,
            )
        assert not line.sent
