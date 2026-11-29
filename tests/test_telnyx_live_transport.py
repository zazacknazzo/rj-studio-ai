"""Real HTTP client code, synthetic intercepted wire; never an external send."""

import asyncio
import time
import traceback
from dataclasses import replace

import httpx
import pytest
from test_telnyx_request import message as message
from test_telnyx_request import signer as signer
from test_telnyx_sender import MESSAGE_ID, acceptance

from rj_studio_ai.providers.telnyx_sender import TelnyxOutcomeUnknown, TelnyxWhatsAppSender
from rj_studio_ai.telnyx_live_transport import TelnyxLiveExchange
from rj_studio_ai.telnyx_request import InvalidTelnyxRequest

KEY = "synthetic-private-credential"
POLICY = dict(
    connect_timeout_seconds=0.1,
    read_timeout_seconds=0.2,
    retries=0,
    follow_redirects=False,
)


def test_exact_signed_wire_and_provider_acceptance(signer, message, monkeypatch):
    prepared = signer.prepare(message)
    calls = []
    monkeypatch.setenv("HTTPS_PROXY", "https://untrusted.invalid")
    monkeypatch.setenv("SSL_CERT_FILE", "/untrusted-missing-ca")

    def handler(request):
        calls.append(request)
        assert str(request.url) == "https://api.telnyx.com/v2/messages/whatsapp"
        assert request.method == "POST"
        assert request.content == prepared.content
        assert request.headers["Idempotency-Key"] == message.submission_key
        assert request.headers["Content-Type"] == "application/json"
        assert request.headers["Authorization"] == "Bearer " + KEY
        assert request.extensions["timeout"] == pytest.approx(
            dict(connect=0.1, read=0.2, write=0.2, pool=0.1)
        )
        return httpx.Response(200, json=acceptance(prepared))

    exchange = TelnyxLiveExchange(KEY, signer, httpx.MockTransport(handler))
    sender = TelnyxWhatsAppSender(signer, exchange)
    assert sender.send_prepared(prepared, timeout_seconds=0.3).provider_message_id == MESSAGE_ID
    assert len(calls) == 1
    assert KEY not in repr(exchange) and message.body not in repr(exchange)


@pytest.mark.parametrize("status", [301, 302, 307, 308, 401, 403, 409, 422, 429, 500, 503])
def test_no_redirect_retry_or_credential_forwarding(signer, message, status, caplog):
    prepared = signer.prepare(message)
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(
            status,
            headers={"Location": "https://untrusted.invalid/secret"},
            json={"errors": [{"detail": KEY + message.body}]},
        )

    sender = TelnyxWhatsAppSender(
        signer, TelnyxLiveExchange(KEY, signer, httpx.MockTransport(handler))
    )
    with pytest.raises(TelnyxOutcomeUnknown):
        sender.send_prepared(prepared, timeout_seconds=0.3)
    assert len(calls) == 1
    assert KEY not in caplog.text and message.body not in caplog.text


@pytest.mark.parametrize(
    "change",
    [
        dict(host="untrusted.invalid"),
        dict(content=b"{}"),
        dict(path="/v2/messages"),
        dict(request_mac="0" * 64),
    ],
)
def test_tampered_request_never_constructs_http(signer, message, change):
    calls = []
    exchange = TelnyxLiveExchange(KEY, signer, httpx.MockTransport(lambda r: calls.append(r)))
    with pytest.raises(InvalidTelnyxRequest, match="telnyx_request_invalid"):
        exchange(replace(signer.prepare(message), **change), **POLICY)
    assert not calls


@pytest.mark.parametrize(
    "overrides",
    [
        dict(retries=1),
        dict(follow_redirects=True),
        dict(connect_timeout_seconds=0),
        dict(read_timeout_seconds=float("nan")),
        dict(read_timeout_seconds=30),
        dict(read_timeout_seconds=True),
    ],
)
def test_invalid_transport_policy_denies_before_http(signer, message, overrides):
    calls = []
    exchange = TelnyxLiveExchange(KEY, signer, httpx.MockTransport(lambda r: calls.append(r)))
    with pytest.raises(ValueError, match="telnyx_transport_policy_invalid"):
        exchange(signer.prepare(message), **{**POLICY, **overrides})
    assert not calls


@pytest.mark.parametrize("key", ["", "key\nheader", "key with space", "x" * 4097, None])
def test_invalid_credential_is_redacted(key, signer):
    with pytest.raises(ValueError, match="^telnyx_credential_invalid$"):
        TelnyxLiveExchange(key, signer)


class Stream(httpx.AsyncByteStream):
    def __init__(self, *, oversized=False):
        self.closed = False
        self.oversized = oversized

    async def __aiter__(self):
        if self.oversized:
            for _ in range(65):
                yield b"x" * 16384
        else:
            for _ in range(10):
                await asyncio.sleep(0.02)
                yield b"x" * 16384

    async def aclose(self):
        self.closed = True


@pytest.mark.parametrize("oversized", [False, True])
def test_total_deadline_and_response_limit_close_stream_without_retry(signer, message, oversized):
    stream = Stream(oversized=oversized)
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(200, stream=stream)

    exchange = TelnyxLiveExchange(KEY, signer, httpx.MockTransport(handler))
    started = time.monotonic()
    with pytest.raises(TelnyxOutcomeUnknown, match="^telnyx_transport_unknown$"):
        exchange(
            signer.prepare(message),
            **{**POLICY, "connect_timeout_seconds": 0.03, "read_timeout_seconds": 0.03},
        )
    assert time.monotonic() - started < 1
    assert len(calls) == 1 and stream.closed


def test_transport_exception_does_not_expose_headers_body_or_remote_error(signer, message, caplog):
    def handler(_):
        raise httpx.ConnectError(KEY + message.body)

    exchange = TelnyxLiveExchange(KEY, signer, httpx.MockTransport(handler))
    with pytest.raises(TelnyxOutcomeUnknown) as error:
        exchange(signer.prepare(message), **POLICY)
    rendered = "".join(traceback.format_exception(error.value)) + caplog.text
    assert KEY not in rendered and message.body not in rendered


def test_default_transport_keeps_tls_verification_and_disables_env_and_retry(
    signer, message, monkeypatch
):
    policies = []
    original = httpx.AsyncHTTPTransport

    def transport(**kwargs):
        policies.append(kwargs)
        return original(**kwargs)

    # Inspect construction without performing any DNS or IP operation.
    monkeypatch.setattr(httpx, "AsyncHTTPTransport", transport)
    monkeypatch.setenv("SSL_CERT_FILE", "/untrusted-missing-ca")
    exchange = TelnyxLiveExchange(KEY, signer)

    # Intercept send at the client seam only, after default
    # transport construction has validated TLS context independently of env.
    async def no_send(self, *_args, **_kwargs):
        raise httpx.ConnectError("intercepted-before-network")

    monkeypatch.setattr(httpx.AsyncClient, "send", no_send)
    with pytest.raises(TelnyxOutcomeUnknown):
        exchange(signer.prepare(message), **POLICY)
    assert policies == [dict(retries=0, trust_env=False, verify=True)]
    assert exchange.transport is None
