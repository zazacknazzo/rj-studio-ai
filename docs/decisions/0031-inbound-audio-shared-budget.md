# 0031 — Inbound audio in the existing durable Conversation

Status: accepted, 2026-12-07. Owner requested inbound audio in the existing chat.

Authenticate and atomically persist the original placeholder, provenance and a
separate audio job before ACK. The existing runner prepares media before
generation ownership. Successful transcripts overlay effective current input
and bounded prior history, labelled as Customer audio. Original Messages remain
immutable. Audio is an ordering/batching barrier and cannot authorize generation
before transcription. Replies remain text.

Download only fixed HTTPS YCloud media paths, no redirects, verify the signed
media hash, max16MiB. Bounded ffmpeg decoding allows audio demuxers and file/pipe,
one stream, mono16k PCM and at most180 seconds actual decoded samples. Reject
longer clips without silent truncation. Remove private temporary recordings.
Apply process limits through util-linux prlimit, without Python preexec callbacks
in the multithreaded service. Subprocess timeout covers process execution.
Transcripts exceeding normal context bounds pause the Conversation for review.

Use existing OpenAI credentials and gpt-transcribe, USD0.0045/minute in official
documentation consulted2026-12-07. Reserve the full three-minute limit per
attempt:13500microUSD/162000microBRL at the existing conservative exchange rate.
This over-reserves short clips. Local and the same external Durable Object
charge the existing BRL50 monthly pool and model count. No new financial policy,
fresh pool, refund, reset or automatic paid retry.

Audio pricing is an immutable operator grant adopted while paused, bound to the
existing policy/scope/audience and pricing expiry. Once adopted, activation and
all model/send actions require its ID. An older runtime cannot silently
undercount audio after rollback. Preserve the Worker, Durable Object name, GATE
binding, secrets and consumed keys.

Mark submission durably before paid I/O. Failed/ambiguous attempts retain their
reservation and pause that Conversation for human review. The operator listens
in WhatsApp. Boot/pause never revives unstarted work. Drain preparation before
journal shutdown. Transcribed opt-outs reuse revocation/pause; all reply, human
and egress gates remain. This adds speech recognition, not historical-chat
import, speech generation or assured interpretation of noisy speech. A physical
voice test follows complete CI and private backup before live acceptance.
