# V1 inbound voice transcription

Status: complete; installed, active and physical voice acceptance verified

Owner request on2026-12-07 in the same exclusive chat: "quero que a livia ouça
audio, como fazer". Baseline5ee4b3a960229941c74815e5d410457879e1faa7 verified
against origin. Add inbound audio transcription to the existing active YCloud
composition. Replies remain text. This is not historical-chat import or speech
generation, and does not authorize main merge or raising the BRL50 monthly cap.

Use existing OpenAI credentials with current gpt-transcribe (metadata HTTP200).
Reference: https://developers.openai.com/api/docs/guides/speech-to-text and
https://developers.openai.com/api/docs/pricing, consulted2026-12-07. Current
duration rate USD0.0045/minute. A separate signed audio authorization, bound to
the same policy/scope/audience, prices a conservative three-minute reservation
(13500microUSD=162000microBRL) per attempted transcription. Preserve all existing
usage and consumed keys; local and external accounting share the same BRL50 cap.
No automatic refund or retry of an ambiguous transcription attempt.

Accept authenticated fresh inbound audio, persist source metadata and acknowledge
before download/decoding/transcription. Keep original Message/identity immutable;
store transcript separately and use it as labelled Customer context. Audio is an
ordering barrier, never a placeholder sent to the model or a fragment absorbed
across an untranscribed clip. Transcribed opt-out/human requests follow existing
controls. Paused/old input remains context only and never gains a retroactive job.

Download only fixed YCloud media paths, with bounded bytes/no redirects and hash
verification. Decode locally with bounded ffmpeg, no network protocols, max16MB
input and180 seconds actual decoded audio. Reject oversized/malformed/unsupported
or unclear audio to human review; never invent missing content or silently trim.
Delete temporary recordings; keep the private transcript subject to existing
retention/deletion. Never log media URLs, credentials, recordings or customer text.

Transcription happens in durable processing before the existing generation claim.
Only after known success is the transcript eligible for the normal context,
factual, window, budget, human and one-use egress gates. Unknown paid outcome is
retained without retranscription and routes that Conversation to the team.
Shutdown drains bounded preparation before closing the journal.

Required evidence: synthetic actual composition, replay/restart/pause/opt-out,
two authorities and unchanged shared financial ceiling, media validation, no
network/paid calls in tests, complete CI, private backup/deployment, matching
audio authorization and one fresh physical voice test before claiming live success.

Installed2026-12-07 at6a1ba2b052f9e19806f5a96596d718caae3fc86a after exact
CI47896884822 passed2844 Python tests,20 protocol fixtures and the Worker suite.
Private backup/configuration/financial history/Knowledge preserved. Same Worker
and Durable Object updated as8cb110af; matching additive audio grant adopted.
Commercial service active, audio180s/text replies enabled. Owner separately
authorized resuming only the existing test Conversation; that resume is done.
Owner sent a fresh physical voice on2026-12-07. Observed durable transcript,
completed normal text generation and actual delivered reply. Exactly one new
transcription and one text generation were recorded after the test marker.
No automatic replay/retry, executor failure or customer-content export. This
verifies the real processing/delivery path, not universal speech accuracy.
