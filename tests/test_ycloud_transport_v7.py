"""One connection pool per service, no shared permissions or replay."""

import json
from types import SimpleNamespace

import httpx
import pytest

from rj_studio_ai import ycloud_live
from rj_studio_ai.livia_pg.luna import meter
from rj_studio_ai.providers.base import OutboundOutcomeUnknown


def test_keepalive_never_reuses_authority_or_retries_unknown(monkeypatch):
    calls = []
    clients = []

    def serve(request):
        assert "cookie" not in request.headers
        wire = json.loads(request.content)
        calls.append((wire["nonce"], request.headers["x-livia-role"], wire["action"]))
        if wire["action"] == "consume":
            raise httpx.ReadTimeout("outcome unknown")
        return httpx.Response(
            200, json=dict(revision=len(calls)), headers={"Set-Cookie": "id=local; Path=/"}
        )

    def client(**options):
        assert options["trust_env"] is False
        value = httpx.Client(**options, transport=httpx.MockTransport(serve))
        clients.append(value)
        return value

    monkeypatch.setattr(
        ycloud_live, "httpx", SimpleNamespace(Client=client, HTTPError=httpx.HTTPError)
    )
    settings = SimpleNamespace(
        ycloud_witness_url="https://issuer.example.test/command",
        ycloud_witness_operator_key="synthetic-operator",
        ycloud_witness_runtime_key="synthetic-runtime",
    )
    first = ycloud_live.YCloudWitness(settings, persistent=True)
    second = ycloud_live.YCloudWitness(settings, persistent=True)
    try:
        for i in range(4):
            assert first.command("status") == dict(revision=i + 1)
        assert len(clients) == 2
        assert second.command("status") == dict(revision=5)
        first.command("status", operator=True)
        assert len(clients) == 3 and clients[2].is_closed
        assert calls[-1][1] == "operator"
        with pytest.raises(OutboundOutcomeUnknown):
            first.consume("id", "digest")
        assert len(calls) == len({entry[0] for entry in calls}) == 7
        assert calls[-1][1:] == ("runtime", "consume")
        first.close()
        assert clients[0].is_closed and not clients[1].is_closed
        assert second.command("status") == dict(revision=8)
    finally:
        first.close()
        second.close()
    assert all(c.is_closed for c in clients)


def test_distinguish_provider_time_from_full_stage(monkeypatch):
    row = dict(stages=[], source="synthetic", cost_microbrl=0)
    time = iter((1, 2, 3, 4))
    monkeypatch.setattr("rj_studio_ai.livia_pg.luna.monotonic", lambda: next(time))
    for metric in (SimpleNamespace(latency_ms=412), None):
        call = meter(row, lambda *_, metric=metric: ("Original", metric), lambda: True)
        assert call("generation", {}) == "Original"
    assert [(s["latency_ms"], s["provider_ms"]) for s in row["stages"]] == [
        (1000, 412),
        (1000, None),
    ]
