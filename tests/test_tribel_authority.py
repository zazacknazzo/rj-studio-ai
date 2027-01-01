"""Real workerd via a loopback-only Miniflare bridge. Fresh keys on each run."""

import os
import time
from dataclasses import replace
from secrets import token_hex

import pytest

pytest.importorskip("psycopg")
from tribel_lab import authority, isolated

from rj_studio_ai.tribel.authority import Claim, Denied, Grant, Unavailable
from rj_studio_ai.waha_monthly_budget import period

pytestmark = [
    isolated,
    pytest.mark.skipif(os.getenv("LIVIA_WORKER_TEST") != "1", reason="local workerd"),
]


def test_grant_and_lost_reservation_do_not_repeat():
    with authority(token_hex(32)) as lab:
        service = lab.runtime
        now = time.time_ns() // 1_000_000
        grant = Grant(
            token_hex(16), token_hex(16), token_hex(16), token_hex(32), now + 60000, 50000, 3, 4
        )
        claim = Claim("model", token_hex(32), token_hex(32), token_hex(32), 6000, period(now))
        with pytest.raises(Denied):
            service.consume(grant, claim)
        lab.operator.approve(grant, 0)
        with pytest.raises(Denied):
            service.consume(replace(grant, policy=token_hex(32)), claim)
        lab.fail = "consume"
        before = lab.count
        with pytest.raises(Unavailable):
            service.consume(grant, claim)
        assert lab.count == before + 1
        lab.fail = None
        state = service.command(grant.tenant, "status")
        assert state["committed"] == 6000 and state["pending"]["id"] == claim.identity
        with pytest.raises(Denied):
            service.consume(grant, claim)
        with pytest.raises(Denied):
            lab.operator.command(
                grant.tenant,
                "reconcile",
                id=claim.identity,
                kind=claim.kind,
                wire=claim.wire,
                receipt=token_hex(32),
                cost=3000,
            )
        service.settle(grant, claim, token_hex(32), 3000)
        with pytest.raises(Denied):
            service.consume(grant, claim)
        message = replace(claim, kind="send", identity=token_hex(32), cost=0)
        service.consume(grant, message)
        service.settle(grant, message, token_hex(32), 0)
        status = service.command(grant.tenant, "status")
        assert status["committed"] == 3000 and not status["pending"]
        # A genuine signed response to the previous challenge cannot be reused.
        lab.replace = lab.previous
        with pytest.raises(Unavailable):
            service.command(grant.tenant, "status")
