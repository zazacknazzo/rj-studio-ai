"""Use the real adapter with a loopback-free, failing HTTP transport."""

import json
from base64 import b64decode
from types import SimpleNamespace

import httpx
import pytest
from test_luna_conditional54 import PROOF, Desk, action
from test_luna_review52 import FACTS, reading, vote

from rj_studio_ai.livia_pg import live_diagnosis, luna, owner_session
from rj_studio_ai.providers.openai import OpenAIReplyGenerator


@pytest.mark.parametrize(
    "failure,phase",
    [
        (httpx.ConnectError, "connect"),
        (httpx.ConnectTimeout, "connect"),
        (httpx.PoolTimeout, "pool"),
        (httpx.WriteTimeout, "write"),
        (httpx.WriteError, "write"),
        (httpx.ReadError, "read"),
        (httpx.ReadTimeout, "read"),
        (TimeoutError, "deadline"),
        (httpx.RemoteProtocolError, "transport"),
    ],
)
@pytest.mark.parametrize("stage", ["audit", "correction"])
def test_transport_has_one_attempt_and_private_stage_only(monkeypatch, failure, phase, stage):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    monkeypatch.setattr(owner_session, "configured", lambda s: True)
    requests = []

    def fail(request):
        requests.append(request)
        raise failure("sensitive hostname")

    client = OpenAIReplyGenerator(
        api_key="fake-secret",
        client_factory=lambda: httpx.AsyncClient(transport=httpx.MockTransport(fail)),
    )

    def call(current, wire):
        if current == stage:
            return client.infer(wire, 7.25)
        if current == "generation":
            return json.dumps(reading(agenda=action())), None
        assert current == "audit"
        return json.dumps(vote("customer", "agenda")), None

    desk = Desk(PROOF)
    row = luna.run_turn(
        company="test",
        version="1",
        facts=FACTS,
        voice={},
        history=[],
        message="private message",
        call=call,
        tools=desk,
        source="real",
    )
    assert len(requests) == 1 and not row["final"]
    assert bool(desk.calls) == (stage == "correction")
    assert row["failure"] == (
        "provider_timeout"
        if issubclass(failure, (httpx.TimeoutException, TimeoutError))
        else "provider_connection"
    )
    store = SimpleNamespace(
        settings=SimpleNamespace(installation_id="isolated", waha_journal_key="test")
    )
    sealed = live_diagnosis.protect(store, 5, row)
    raw = live_diagnosis.box(store, 5).decrypt(b64decode(sealed))
    for secret in (b"sensitive hostname", b"private message", b"fake-secret"):
        assert secret not in raw
    meta = json.loads(raw)["transport"]
    assert meta["stage"] == stage and meta["phase"] == phase and meta["budget_ms"] == 7250
    assert meta["elapsed_ms"] >= 0 and meta["committed"] == (stage == "correction")
    assert row["cost_microbrl"] is None
