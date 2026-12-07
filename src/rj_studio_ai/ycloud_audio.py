"""Bounded voice preparation before generation; original Messages stay immutable."""

import asyncio
import base64
import hashlib
import io
import json
import os
import resource
import subprocess
import tempfile
import wave
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from time import monotonic
from urllib.parse import urlsplit
from uuid import uuid4

import httpx

from rj_studio_ai.conversation_context import ConversationContextTooLarge
from rj_studio_ai.generation import GenerationFailure
from rj_studio_ai.providers.base import OutboundOutcomeUnknown
from rj_studio_ai.providers.waha import is_waha_opt_out
from rj_studio_ai.ycloud_audio_budget import (
    AUDIO_MICROBRL,
    AUDIO_MODEL,
    MAX_AUDIO_BYTES,
    MAX_AUDIO_SECONDS,
)


class AudioUnavailable(ValueError):
    pass


def audio_identity(message):
    return hashlib.sha256(("ycloud:audio:" + message.provider_message_id).encode()).hexdigest()


def media_url(url):
    import re

    try:
        value = urlsplit(url)
        port = value.port
    except ValueError:
        raise AudioUnavailable("audio_media_url_rejected") from None
    if (
        len(url) > 8192
        or value.scheme != "https"
        or value.hostname != "api.ycloud.com"
        or port not in {None, 443}
        or any(ord(char) < 33 for char in url)
        or value.username
        or value.password
        or value.fragment
        or not re.fullmatch(r"/v2/whatsapp/media/download/[0-9]{1,64}", value.path)
    ):
        raise AudioUnavailable("audio_media_url_rejected")
    return url


def download_audio(key, url, expected_hash, *, client_factory=httpx.Client):
    url = media_url(url)
    try:
        expected = base64.b64decode(expected_hash, validate=True)
        if len(expected) != 32:
            raise ValueError()
        started = monotonic()
        with (
            client_factory(trust_env=False, timeout=3, follow_redirects=False) as client,
            client.stream(
                "GET", url, headers={"X-API-Key": key, "Accept-Encoding": "identity"}
            ) as response,
        ):
            if response.status_code != 200:
                raise AudioUnavailable("audio_download_failed")
            content = bytearray()
            for part in response.iter_raw():
                if len(content) + len(part) > MAX_AUDIO_BYTES or monotonic() - started > 5:
                    raise AudioUnavailable("audio_download_limit")
                content.extend(part)
        if not content or hashlib.sha256(content).digest() != expected:
            raise AudioUnavailable("audio_media_hash_mismatch")
        return bytes(content)
    except (ValueError, httpx.HTTPError) as error:
        if isinstance(error, AudioUnavailable):
            raise
        raise AudioUnavailable("audio_download_unavailable") from None


def _decoder_limits():
    resource.setrlimit(resource.RLIMIT_CPU, (6, 6))
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024, 512 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_FSIZE, (6_000_000, 6_000_000))


def decode_audio(content, *, private_root, timeout=7):
    """Bound actual decoded samples, not attacker-controlled duration headers."""
    if not 0 < len(content) <= MAX_AUDIO_BYTES:
        raise AudioUnavailable("audio_size_limit")
    with tempfile.TemporaryDirectory(prefix="voice-", dir=private_root) as directory:
        os.chmod(directory, 0o700)
        source, output = Path(directory) / "source", Path(directory) / "voice.wav"
        source.write_bytes(content)
        source.chmod(0o600)
        try:
            result = subprocess.run(
                [
                    "ffmpeg",
                    "-nostdin",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-xerror",
                    "-threads",
                    "1",
                    "-filter_threads",
                    "1",
                    "-protocol_whitelist",
                    "file,pipe",
                    "-format_whitelist",
                    "ogg,wav,mp3,mov,aac,flac,amr",
                    "-i",
                    str(source),
                    "-map",
                    "0:a:0",
                    "-t",
                    "181",
                    "-vn",
                    "-sn",
                    "-dn",
                    "-ac",
                    "1",
                    "-ar",
                    "16000",
                    "-c:a",
                    "pcm_s16le",
                    "-fs",
                    "5900000",
                    "-f",
                    "wav",
                    str(output),
                ],
                capture_output=True,
                timeout=timeout,
                check=False,
                preexec_fn=_decoder_limits,
                env={"PATH": "/usr/bin:/bin", "HOME": str(private_root)},
            )
            if result.returncode != 0 or not output.exists():
                raise AudioUnavailable("audio_decode_failed")
            data = output.read_bytes()
            with wave.open(io.BytesIO(data), "rb") as recording:
                duration_ms = (recording.getnframes() * 1000 + 15999) // 16000
                if (
                    recording.getnchannels() != 1
                    or recording.getframerate() != 16000
                    or recording.getsampwidth() != 2
                    or not 0 < duration_ms <= MAX_AUDIO_SECONDS * 1000
                ):
                    raise AudioUnavailable("audio_duration_limit")
            return data, duration_ms
        except subprocess.TimeoutExpired:
            raise AudioUnavailable("audio_decode_timeout") from None
        except (wave.Error, EOFError):
            raise AudioUnavailable("audio_decoded_wave_invalid") from None
        except (OSError, subprocess.SubprocessError):
            raise AudioUnavailable("audio_decoder_unavailable") from None


class OpenAITranscriber:
    def __init__(self, key, *, client_factory=None):
        self.key = key
        self.client_factory = client_factory or (
            lambda: httpx.AsyncClient(trust_env=False, follow_redirects=False)
        )

    def transcribe(self, wav, *, timeout):
        async def request():
            async with asyncio.timeout(timeout):
                async with self.client_factory() as client:
                    response = await client.post(
                        "https://api.openai.com/v1/audio/transcriptions",
                        headers={"Authorization": "Bearer " + self.key},
                        data={"model": AUDIO_MODEL},
                        files={"file": ("voice.wav", wav, "audio/wav")},
                        timeout=timeout,
                    )
            if response.status_code != 200:
                raise AudioUnavailable("audio_transcription_failed")
            value = response.json().get("text")
            if not isinstance(value, str) or not value.strip() or len(value.encode()) > 16000:
                raise AudioUnavailable("audio_transcription_empty_or_large")
            return value.strip()

        try:
            return asyncio.run(request())
        except (TimeoutError, httpx.HTTPError, ValueError, TypeError, AttributeError):
            # The request may have been billed. Never issue another for this identity.
            raise OutboundOutcomeUnknown("audio_transcription_outcome_unknown") from None


class AudioStoreMixin:
    def audio_job(self, inbound_id):
        with self._connect() as db:
            row = db.execute(
                "SELECT state,media_url,mime_type,expected_sha256,transcript,owner_token,"
                "lease_expires_at,submission_started_at "
                "FROM ycloud_audio_jobs WHERE inbound_message_id=?",
                (inbound_id,),
            ).fetchone()
        return (
            dict(
                zip(
                    ("state", "url", "mime", "sha256", "transcript", "owner", "lease", "submitted"),
                    row,
                    strict=True,
                )
            )
            if row
            else None
        )

    def claim_audio(self, inbound_id):
        with self.journal.lock, self._connect() as db:
            now = datetime.now(UTC)
            owner = uuid4().hex
            changed = db.execute(
                "UPDATE ycloud_audio_jobs SET state='claimed',owner_token=?,"
                "lease_expires_at=?,updated_at=? "
                "WHERE inbound_message_id=? AND state='pending'",
                (owner, (now + timedelta(seconds=40)).isoformat(), now.isoformat(), inbound_id),
            ).rowcount
            return owner if changed else None

    def audio_may_run(self, inbound_id):
        if not self.generation_channel_is_available(inbound_message_id=inbound_id):
            return False
        control = self.get_automation_state(self.automation_identifier(inbound_id))
        with self._connect() as db:
            row = db.execute(
                "SELECT state,attempt_count FROM message_processing WHERE inbound_message_id=?",
                (inbound_id,),
            ).fetchone()
        return not control["paused"] and not control["handoff_active"] and row == ("retryable", 0)

    def mark_audio_submission(self, inbound_id, owner):
        with self.journal.lock:
            if not self.audio_may_run(inbound_id):
                return False
            with self._connect() as db:
                return (
                    db.execute(
                        "UPDATE ycloud_audio_jobs SET state='submitted',"
                        "submission_started_at=?,updated_at=? "
                        "WHERE inbound_message_id=? AND state='claimed' AND owner_token=?",
                        (
                            datetime.now(UTC).isoformat(),
                            datetime.now(UTC).isoformat(),
                            inbound_id,
                            owner,
                        ),
                    ).rowcount
                    == 1
                )

    def finish_audio(self, inbound_id, *, state, transcript=None, safe_error=None):
        with self.journal.lock:
            with self._connect() as db:
                changed = db.execute(
                    "UPDATE ycloud_audio_jobs SET state=?,transcript=?,media_url=NULL,"
                    "owner_token=NULL,lease_expires_at=NULL,safe_error_code=?,updated_at=? "
                    "WHERE inbound_message_id=? "
                    "AND state IN ('pending','claimed','submitted')",
                    (state, transcript, safe_error, datetime.now(UTC).isoformat(), inbound_id),
                ).rowcount
                if state != "transcribed" and changed:
                    db.execute(
                        "UPDATE message_processing SET state='suppressed',updated_at=? "
                        "WHERE inbound_message_id=? "
                        "AND state='retryable' AND attempt_count=0",
                        (datetime.now(UTC).isoformat(), inbound_id),
                    )
            if changed and state in {"failed", "unknown"}:
                opaque = self.automation_identifier(inbound_id)
                control = self.get_automation_state(opaque)
                if not control["paused"]:
                    self.change_automation(
                        opaque,
                        "pause",
                        uuid4().hex,
                        control["revision"],
                        "audio-requires-human-review",
                    )
            return bool(changed)

    def suppress_unstarted_audio(self):
        with self.journal.lock, self._connect() as db:
            rows = db.execute(
                "SELECT a.inbound_message_id,m.provider_message_id,a.state "
                "FROM ycloud_audio_jobs a "
                "JOIN messages m ON m.id=a.inbound_message_id "
                "JOIN message_processing p ON p.inbound_message_id=m.id "
                "WHERE p.state='suppressed' AND a.state IN ('pending','claimed','submitted')"
            ).fetchall()
        for inbound_id, identity, state in rows:
            key = hashlib.sha256(("ycloud:audio:" + identity).encode()).hexdigest()
            uncertain = state == "submitted" or key in self.journal.audio_reservations
            self.finish_audio(
                inbound_id,
                state="unknown" if uncertain else "suppressed",
                safe_error="audio_interrupted_before_completion",
            )
            self.journal.settle_audio(key, "unknown")

    def claim_generation(self, message, **kwargs):
        with self.journal.lock:
            current = self.get_generation(
                provider=message.provider, provider_message_id=message.provider_message_id
            )
            job = self.audio_job(current.inbound_message_id) if current else None
            if job and job["state"] != "transcribed":
                return replace(current, acquired=False, blocked_by_predecessor=True)
            claim = super().claim_generation(message, **kwargs)
            if job:
                return replace(claim, inbound_body="[Áudio transcrito] " + job["transcript"])
            return claim


class AudioPreparer:
    def __init__(self, store, witness, *, download, decode, transcriber, validate_context):
        self.store, self.witness = store, witness
        self.download, self.decode, self.transcriber = download, decode, transcriber
        self.validate_context = validate_context

    def __call__(self, message):
        store, journal = self.store, self.store.journal
        lifecycle = store.get_generation(
            provider=message.provider, provider_message_id=message.provider_message_id
        )
        job = store.audio_job(lifecycle.inbound_message_id)
        if not job:
            return message
        if job["state"] == "transcribed":
            return replace(message, body="[Áudio transcrito] " + job["transcript"])
        if job["state"] not in {"pending", "claimed", "submitted"}:
            return None
        identity = audio_identity(message)
        with journal.lock:
            journal.refresh()
            if job["state"] != "pending":
                if job["lease"] and datetime.fromisoformat(job["lease"]) > datetime.now(UTC):
                    return None
                store.finish_audio(
                    lifecycle.inbound_message_id, state="unknown", safe_error="audio_interrupted"
                )
                journal.settle_audio(identity, "unknown")
                return None
            if not journal.audio_authorization or not store.audio_may_run(
                lifecycle.inbound_message_id
            ):
                return None
            owner = store.claim_audio(lifecycle.inbound_message_id)
        if not owner:
            return None
        paid = False
        started = monotonic()
        try:
            raw = self.download(job["url"], job["sha256"])
            wav, duration_ms = self.decode(raw)
            with journal.lock:
                if not store.audio_may_run(lifecycle.inbound_message_id):
                    store.finish_audio(
                        lifecycle.inbound_message_id, state="suppressed", safe_error="audio_paused"
                    )
                    return None
                journal.reserve_audio(identity)
                paid = True
                descriptor = {
                    "model": AUDIO_MODEL,
                    "media_sha256": hashlib.sha256(wav).hexdigest(),
                    "duration_ms": duration_ms,
                    "media_bytes": len(wav),
                    "amount_microbrl": AUDIO_MICROBRL,
                }
                self.witness.command(
                    "transcribe",
                    identity=identity,
                    digest=hashlib.sha256(
                        json.dumps(descriptor, sort_keys=True).encode()
                    ).hexdigest(),
                    policy_id=self.witness.policy_id,
                    **descriptor,
                )
                if not store.mark_audio_submission(lifecycle.inbound_message_id, owner):
                    journal.settle_audio(identity, "failed")
                    store.finish_audio(
                        lifecycle.inbound_message_id, state="suppressed", safe_error="audio_paused"
                    )
                    return None
            transcript = self.transcriber.transcribe(
                wav, timeout=max(1, 25 - (monotonic() - started))
            )
            committed = store.finish_audio(
                lifecycle.inbound_message_id, state="transcribed", transcript=transcript
            )
            journal.settle_audio(identity, "transcribed")
            if not committed:
                return None
            try:
                self.validate_context(
                    inbound_message_id=lifecycle.inbound_message_id,
                    current_body="[Áudio transcrito] " + transcript,
                )
            except ConversationContextTooLarge:
                opaque = store.automation_identifier(lifecycle.inbound_message_id)
                control = store.get_automation_state(opaque)
                if not control["paused"]:
                    store.change_automation(
                        opaque,
                        "pause",
                        uuid4().hex,
                        control["revision"],
                        "audio-context-requires-human-review",
                    )
                return None
            if is_waha_opt_out(transcript):
                journal.change("revoke", participant=message.customer_address)
                opaque = store.automation_identifier(lifecycle.inbound_message_id)
                control = store.get_automation_state(opaque)
                if not control["paused"]:
                    store.change_automation(
                        opaque, "pause", uuid4().hex, control["revision"], "customer-audio-opt-out"
                    )
                with store._connect() as db:
                    db.execute(
                        "UPDATE message_processing SET state='suppressed',updated_at=? "
                        "WHERE inbound_message_id=? AND attempt_count=0",
                        (datetime.now(UTC).isoformat(), lifecycle.inbound_message_id),
                    )
                return None
            return replace(message, body="[Áudio transcrito] " + transcript)
        except (AudioUnavailable, GenerationFailure, OutboundOutcomeUnknown):
            journal.settle_audio(identity, "unknown" if paid else "failed")
            store.finish_audio(
                lifecycle.inbound_message_id,
                state="unknown" if paid else "failed",
                safe_error="audio_requires_human_review",
            )
            return None
