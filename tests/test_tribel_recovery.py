"""An operator can attest independent evidence, never trigger a retry."""

import os
from secrets import token_hex

import pytest

pytest.importorskip("psycopg")
from test_tribel_dispatch import conversation, incoming, turn
from tribel_lab import isolated, line_fixture, operating  # noqa: F401

from rj_studio_ai.tribel import authority, recovery
from rj_studio_ai.tribel.activation import Blocked

pytestmark = [isolated, pytest.mark.skipif(os.getenv("LIVIA_WORKER_TEST") != "1", reason="workerd")]


def resolution(line, run, key, **kwargs):
    data = recovery.pending(line.store, run.runtime, key)
    assert len(data["attempts"]) == 1
    row = data["attempts"][0]
    return recovery.Resolution(
        installation=data["installation"],
        tenant=key,
        kind=row["kind"],
        id=row["id"],
        wire=row["wire"],
        evidence=token_hex(32),
        **kwargs,
    )


def test_model_resolution_signed_by_operator_does_not_revive_channel(line):
    with operating(line) as (key, user, admin, lab, run):
        model, engine = turn(line, run)
        model.actions.append(("plan7", "timeout"))
        assert incoming(line, key, engine, "Bom dia") == "paused"
        report = resolution(line, run, key, outcome="consumed", cost=1234)
        with pytest.raises(authority.Denied):
            recovery.sign(lab.operator, report)
        run.flush_revocations()
        with pytest.raises(Blocked):
            recovery.apply(line.store, lab.runtime, report)
        with pytest.raises(Blocked):
            recovery.sign(lab.runtime, report)
        for _ in range(2):
            assert recovery.sign(lab.operator, report)["amount"] == 1234
            assert recovery.apply(line.store, lab.runtime, report)["paused"]
        changed = report.model_copy(update=dict(cost=0))
        with pytest.raises(Blocked):
            recovery.apply(line.store, lab.runtime, changed)
        assert recovery.pending(line.store, run.runtime, key)["attempts"] == []
        assert line.web.request("tribel", admin)["usage"][0]["committed_microbrl"] == 1234
        assert lab.runtime.command(key, "status")["committed"] == 1234
        assert conversation(line, user)["mode"] == "human"
        assert line.web.request("channel", user)["state"] == "paused"
        assert len(model.seen) == 1 and not line.sent


def test_ambiguous_delivery_verified_by_receipt_no_duplicate(line):
    with operating(line) as (key, user, admin, lab, run):
        model, engine = turn(line, run)
        line.behavior = "timeout"
        model.say()
        assert incoming(line, key, engine, "Olá") == "paused"
        assert len(line.sent) == 1
        run.flush_revocations()
        ref = token_hex(16)
        report = resolution(line, run, key, outcome="accepted", external=ref, cost=0)
        recovery.sign(lab.operator, report)
        message = line.sent[0] | dict(id=ref, status="delivered", wabaId=line.keys[key]["waba"])
        for change in (
            {"to": "+15550000001"},
            {"text": {"body": "Diferente"}},
            {"externalId": "other"},
        ):
            line.report = message | change
            with pytest.raises(ValueError):
                recovery.apply(line.store, lab.runtime, report, client=line.client)
        line.report = message
        line.emit(key, identity=ref, kind="message.updated", changes={"status": "read"})
        assert recovery.apply(line.store, lab.runtime, report, client=line.client)["paused"]
        assert conversation(line, user)["messages"][-1]["state"] == "read"
        assert not recovery.pending(line.store, run.runtime, key)["attempts"]
        assert len(line.sent) == 1 and not lab.runtime.command(key, "status")["active"]


@pytest.mark.parametrize("kind", ["model", "send"])
def test_lost_receipt_of_preflight_is_visible_without_claiming_a_provider_call(
    line, kind, monkeypatch
):
    from tribel_lab import switch

    with operating(line) as (key, user, admin, lab, run):
        model, engine = turn(line, run)
        original = lab.runtime.consume

        def lose(grant, claim):
            if claim.kind == kind:
                lab.fail = "consume"
            return original(grant, claim)

        monkeypatch.setattr(lab.runtime, "consume", lose)
        model.say()
        assert incoming(line, key, engine, "Olá") == "paused"
        lab.fail = None
        assert not line.sent
        usage = line.web.request("tribel", admin)["usage"][0]
        assert usage["calls"] == len(model.seen) == (2 if kind == "send" else 0)
        assert usage["not_started"] == int(kind == "model")
        assert usage["reservations"] == usage["calls"] + usage["not_started"]
        if kind == "send":
            assert conversation(line, user)["messages"][-1]["state"] == "held"
        run.flush_revocations()
        switch(line, user, "request", 409)
        switch(line, user, "disconnect", 409)
        report = resolution(line, run, key, outcome="not_started", cost=0)
        assert report.kind == kind
        recovery.sign(lab.operator, report)
        recovery.apply(line.store, lab.runtime, report)
        assert lab.runtime.command(key, "status")["pending"] is None
        switch(line, user, "request")
        assert not line.sent
