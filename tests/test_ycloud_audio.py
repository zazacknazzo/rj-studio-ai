"""Synthetic media only: production ingress, ledger, preparation, context and delivery."""

import base64
import copy
import hashlib
import io
import wave
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from test_ycloud_commercial import authorize, proposal
from test_ycloud_commercial import commercial as commercial
from test_ycloud_continuous import AUTH
from test_ycloud_continuous import continuous as continuous
from test_ycloud_live import CUSTOMER, event, post, process_ready

from rj_studio_ai.delivery import OutboundDeliveryRunner
from rj_studio_ai.providers.base import OutboundOutcomeUnknown
from rj_studio_ai.waha_monthly_budget import MODEL
from rj_studio_ai.ycloud_audio import (
    AudioUnavailable,
    OpenAITranscriber,
    decode_audio,
    download_audio,
)
from rj_studio_ai.ycloud_audio_budget import (
    AUDIO_MICROBRL,
    AUDIO_MICROUSD,
    AUDIO_MODEL,
    MAX_AUDIO_BYTES,
)
from rj_studio_ai.ycloud_live import create_ycloud_app


def recording(seconds=1):
    output = io.BytesIO()
    with wave.open(output, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(16000)
        audio.writeframes(b"\x00\x01" * (seconds * 16000))
    return output.getvalue()


RAW = recording()
DIGEST = base64.b64encode(hashlib.sha256(RAW).digest()).decode()


def voice(identity="voice"):
    return event(
        identity=identity,
        type="audio",
        audio={
            "link": "https://api.ycloud.com/v2/whatsapp/media/download/123?sig=synthetic",
            "mime_type": "audio/ogg; codecs=opus",
            "sha256": DIGEST,
        },
    )


def audio_proposal(app, clock):
    ready = TestClient(app).get("/ready", headers=AUTH).json()
    return {
        "confirmed_scope": ready["scope"],
        "control_revision": ready["control_revision"],
        "inbound_audio_authorized": True,
        "authorization": {
            "version": 1,
            "id": uuid4().hex,
            "policy_id": ready["persistent_policy"]["id"],
            "scope": ready["scope"],
            "audience_authorization_id": ready["audience_authorization"]["id"],
            "approved_at": clock["at"],
            "approval_sha256": "e" * 64,
            "model": AUDIO_MODEL,
            "maximum_seconds": 180,
            "maximum_bytes": MAX_AUDIO_BYTES,
            "reservation_microusd": AUDIO_MICROUSD,
            "reservation_microbrl": AUDIO_MICROBRL,
            "valid_until": ready["persistent_policy"]["monthly_budget"]["valid_until"],
        },
    }


@pytest.fixture
def audio(commercial):
    settings, app, api, model, witness, clock = commercial
    assert authorize(app, proposal(app, clock)).status_code == 200
    witness.audio_authorization = None
    witness.audio_used = set()
    witness.audio_loss = False
    original = witness.command

    def command(action, **kwargs):
        if action == "authorize_audio":
            assert kwargs["operator"] and not witness.active
            assert kwargs["expected_revision"] == witness.revision
            witness.audio_authorization = copy.deepcopy(kwargs["authorization"])
            witness.revision += 1
            witness.commands.append((action, kwargs))
            if witness.audio_loss:
                witness.audio_loss = False
                raise OutboundOutcomeUnknown("synthetic_response_loss")
        elif action == "transcribe":
            assert witness.active and kwargs["identity"] not in witness.audio_used
            assert kwargs["amount_microbrl"] == AUDIO_MICROBRL
            witness.audio_used.add(kwargs["identity"])
        result = original("status" if action == "authorize_audio" else action, **kwargs)
        result["audio_authorization"] = copy.deepcopy(witness.audio_authorization)
        return result

    witness.command = command
    generate = model.generate
    model.inputs = []

    def observe(message, **kwargs):
        model.inputs.append((message.body, kwargs["context"]))
        return generate(message, **kwargs)

    model.generate = observe
    prep = app.state.processing.runner.prepare
    prep.download = lambda url, digest: RAW
    prep.decode = lambda raw: (RAW, 1000)
    prep.transcriber.calls = []
    prep.transcriber.text = "Meu cabelo é longo e quero fazer escova."

    def transcribe(wav, *, timeout):
        prep.transcriber.calls.append(wav)
        assert timeout > 0
        return prep.transcriber.text

    prep.transcriber.transcribe = transcribe
    return commercial


def enable(app, clock):
    client = TestClient(app)
    data = audio_proposal(app, clock)
    result = client.post("/ops/audio-authorization", headers=AUTH, json=data)
    assert result.status_code == 200, result.text
    client.post("/ops/activate", headers=AUTH).raise_for_status()
    return data


def test_audio_ack_is_unpaid_then_transcript_enters_model_history_and_delivers_once(audio):
    _, app, api, model, witness, clock = audio
    client, store = TestClient(app), app.state.store
    before = client.get("/ready", headers=AUTH).json()
    enable(app, clock)
    raw = voice()
    assert post(client, raw).status_code == 204
    assert not witness.audio_used and not model.calls
    life = store.get_generation(provider="ycloud", provider_message_id="wamid.voice")
    assert store.audio_job(life.inbound_message_id)["state"] == "pending"
    message = store.load_recoverable_inbound_message(inbound_message_id=life.inbound_message_id)
    assert not store.claim_generation(message).acquired
    assert process_ready(app) is not None
    assert model.calls == ["wamid.voice"]
    assert (
        model.inputs[0][0]
        == "[Áudio transcrito] " + app.state.processing.runner.prepare.transcriber.text
    )
    assert len(witness.audio_used) == 1
    with store._connect() as db:
        assert (
            db.execute(
                "SELECT body FROM messages WHERE id=?", (life.inbound_message_id,)
            ).fetchone()[0]
            == "[Mensagem de áudio]"
        )
    job = store.audio_job(life.inbound_message_id)
    assert job["state"] == "transcribed" and job["url"] is None
    assert job["transcript"] == app.state.processing.runner.prepare.transcriber.text
    assert (
        OutboundDeliveryRunner(store, app.state.sender, 1, provider="ycloud").run_once().state.value
        == "accepted"
    )
    assert len(api.sent) == 1
    assert post(client, raw).status_code == 204
    process_ready(app)
    assert len(witness.audio_used) == 1 and len(api.sent) == 1
    post(client, event(identity="follow", text={"body": "Quanto custa?"}))
    follow = store.get_generation(provider="ycloud", provider_message_id="wamid.follow")
    history = store.load_recent_context_history(
        inbound_message_id=follow.inbound_message_id,
        maximum_age=timedelta(days=30),
        maximum_messages=12,
    )
    if store.pg is not None:
        assert any(r.body == job["transcript"] and r.source == "audio" for r in history.records)
    else:
        assert any(r.body == "[Áudio transcrito] " + job["transcript"] for r in history.records)
    budget = app.state.journal.monthly_budget_status()
    assert budget["transcriptions_reserved"] == 1 and budget["models_reserved"] == 2
    assert (
        budget["reserved_microbrl"]
        >= before["monthly_ai_budget"]["reserved_microbrl"] + AUDIO_MICROBRL
    )
    app.state.journal.refresh()
    assert app.state.journal.monthly_budget_status() == budget


@pytest.mark.parametrize("failure", ["download", "decode", "transcribe", "optout", "pause"])
def test_audio_failure_or_pause_never_repeats_paid_io_or_generates_placeholder(audio, failure):
    _, app, api, model, witness, clock = audio
    enable(app, clock)
    prep = app.state.processing.runner.prepare

    def fail(*args, **kwargs):
        raise AudioUnavailable("synthetic_unavailable")

    if failure in {"download", "decode"}:
        setattr(prep, failure, fail)
    elif failure == "transcribe":
        prep.transcriber.transcribe = fail
    elif failure == "optout":
        prep.transcriber.text = "parar"
    else:

        def paused(raw):
            app.state.journal.change("pause")
            return RAW, 1000

        prep.decode = paused
    client = TestClient(app)
    raw = voice()
    post(client, raw)
    assert process_ready(app) is None
    for _ in range(2):
        post(client, raw)
        assert process_ready(app) is None
    assert not model.calls and not api.sent
    assert len(witness.audio_used) == int(failure in {"transcribe", "optout"})
    if failure == "optout":
        assert not app.state.journal.permits_generation(CUSTOMER)


def test_audio_budget_and_lost_authorization_response_keep_existing_ceiling(audio):
    _, app, _, _, witness, clock = audio
    data = audio_proposal(app, clock)
    client = TestClient(app)
    before = client.get("/ready", headers=AUTH).json()
    witness.audio_loss = True
    assert client.post("/ops/audio-authorization", headers=AUTH, json=data).status_code == 503
    assert app.state.journal.audio_authorization is None
    assert client.post("/ops/audio-authorization", headers=AUTH, json=data).status_code == 200
    after = client.get("/ready", headers=AUTH).json()
    assert after["monthly_ai_budget"] == before["monthly_ai_budget"]
    assert after["persistent_policy"] == before["persistent_policy"]
    assert sum(a == "authorize_audio" for a, _ in witness.commands) == 1
    other = copy.deepcopy(data)
    other["authorization"]["id"] = uuid4().hex
    assert client.post("/ops/audio-authorization", headers=AUTH, json=other).status_code == 409


def test_text_audio_text_is_order_barrier_and_never_batches_placeholder(audio):
    _, app, _, model, _, clock = audio
    enable(app, clock)
    client, store = TestClient(app), app.state.store
    post(client, event(identity="first"))
    post(client, voice())
    post(client, event(identity="third"))
    for _ in range(3):
        process_ready(app)
    assert model.calls == ["wamid.first", "wamid.voice", "wamid.third"]
    with store._connect() as db:
        assert not db.execute(
            "SELECT 1 FROM waha_message_batches b JOIN ycloud_audio_jobs a "
            "ON a.inbound_message_id=b.member_id"
        ).fetchone()


@pytest.mark.parametrize("submitted", [False, True])
def test_restart_never_retranscribes_unfinished_audio_and_preserves_budget(audio, submitted):
    settings, app, _, model, witness, clock = audio
    enable(app, clock)
    post(TestClient(app), voice())
    store, journal = app.state.store, app.state.journal
    life = store.get_generation(provider="ycloud", provider_message_id="wamid.voice")
    owner = store.claim_audio(life.inbound_message_id)
    if submitted:
        from rj_studio_ai.ycloud_audio import audio_identity

        message = store.load_recoverable_inbound_message(inbound_message_id=life.inbound_message_id)
        journal.reserve_audio(audio_identity(message))
        assert store.mark_audio_submission(life.inbound_message_id, owner)
    before = journal.monthly_budget_status()["reserved_microbrl"]
    journal.close()
    app.state.lease.close()
    restarted = create_ycloud_app(
        settings, api=app.state.sender.api, witness=witness, budget_clock=lambda: clock["at"]
    )
    try:
        job = restarted.state.store.audio_job(life.inbound_message_id)
        assert job["state"] == ("unknown" if submitted else "suppressed")
        assert restarted.state.journal.monthly_budget_status()["reserved_microbrl"] == before
        TestClient(restarted).post("/ops/activate", headers=AUTH).raise_for_status()
        assert process_ready(restarted) is None
        assert not model.calls and not witness.audio_used
    finally:
        restarted.state.journal.close()
        restarted.state.lease.close()


def test_audio_cannot_spend_remaining_text_budget_or_bypass_human_pause(audio):
    _, app, _, model, witness, clock = audio
    enable(app, clock)
    journal = app.state.journal
    for _ in range(5):
        journal.reserve(input_tokens=128000, output_tokens=8192, model=MODEL)
        journal.settle(known=True)
    journal.company_limit = 2_500_000
    remaining = journal.monthly_budget_status()["remaining_microbrl"]
    journal.reserve(input_tokens=(remaining - 100000 - 6) // 3, output_tokens=1, model=MODEL)
    journal.settle(known=True)
    before = journal.monthly_budget_status()["reserved_microbrl"]
    post(TestClient(app), voice())
    assert process_ready(app) is None
    assert journal.monthly_budget_status()["reserved_microbrl"] == before
    assert not witness.audio_used and not model.calls


@pytest.mark.parametrize(
    "url",
    [
        "http://api.ycloud.com/v2/whatsapp/media/download/123",
        "https://evil.test/v2/whatsapp/media/download/123",
        "https://api.ycloud.com@evil.test/x",
        "https://api.ycloud.com/v2/whatsapp/media/download/123#frag",
        "https://api.ycloud.com/v2/whatsapp/messages/123",
    ],
)
def test_media_rejects_other_origins_paths_and_credentials_before_network(url):
    def never(**kwargs):
        pytest.fail("URL rejection must precede credential-bearing I/O")

    with pytest.raises(AudioUnavailable):
        download_audio("synthetic", url, DIGEST, client_factory=never)


@pytest.mark.parametrize("case", ["ok", "redirect", "hash", "large"])
def test_media_download_verifies_bytes_and_does_not_follow_redirects(case):
    calls = []

    def exchange(request):
        calls.append(request)
        assert request.headers["X-API-Key"] == "synthetic"
        return httpx.Response(
            302 if case == "redirect" else 200,
            headers={"Location": "https://evil.test/audio"},
            stream=httpx.ByteStream(b"x" * (MAX_AUDIO_BYTES + 1) if case == "large" else RAW),
        )

    def factory(**kw):
        return httpx.Client(transport=httpx.MockTransport(exchange), **kw)

    if case == "ok":
        assert (
            download_audio(
                "synthetic",
                voice()["whatsappInboundMessage"]["audio"]["link"],
                DIGEST,
                client_factory=factory,
            )
            == RAW
        )
    else:
        with pytest.raises(AudioUnavailable):
            download_audio(
                "synthetic",
                voice()["whatsappInboundMessage"]["audio"]["link"],
                base64.b64encode(b"z" * 32).decode() if case == "hash" else DIGEST,
                client_factory=factory,
            )
    assert len(calls) == 1


def test_actual_decoder_bounds_duration_and_removes_private_files(tmp_path):
    # Production preparation runs in a thread. Avoid Python preexec callbacks
    # after fork, which can deadlock before subprocess timeouts take effect.
    with ThreadPoolExecutor(max_workers=1) as pool:
        result, duration = pool.submit(decode_audio, RAW, private_root=tmp_path, timeout=30).result(
            timeout=40
        )
    assert duration == 1000 and result.startswith(b"RIFF")
    with pytest.raises(AudioUnavailable):
        decode_audio(recording(181), private_root=tmp_path, timeout=30)
    with pytest.raises(AudioUnavailable):
        decode_audio(b"not audio", private_root=tmp_path, timeout=30)
    assert not list(tmp_path.iterdir())


def test_transcriber_sends_bounded_file_to_current_model_once():
    calls = []

    def exchange(request):
        calls.append(request)
        assert request.url == "https://api.openai.com/v1/audio/transcriptions"
        assert b"gpt-transcribe" in request.content and RAW in request.content
        return httpx.Response(200, json={"text": "Texto sintético."})

    def client():
        return httpx.AsyncClient(transport=httpx.MockTransport(exchange))

    assert (
        OpenAITranscriber("synthetic", client_factory=client).transcribe(RAW, timeout=2)
        == "Texto sintético."
    )
    assert len(calls) == 1
