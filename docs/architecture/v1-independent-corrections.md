# Independent V1 corrections — 2026-12-06

The owner authorized both reproductions and fixes explicitly. Both supplied
harnesses reproduced against eae0b400967c3cabdbba6d4ad8338a2930d9f5ee using
synthetic SQLite, fake model/API/witness and a kernel network namespace.

The trace failure left completed processing and a mock-accepted delivery while
processing was dead; ready incorrectly reported idle, no failure and egress=true.
The paused correction stayed suppressed and an older pending Reply was sent
after restart/activation without a fresh inbound. These observations withdraw
the previous unconditional stability assessment; CI alone did not cover them.

## Corrected behavior

Real application lifespan reports both executors' health. Loss of either blocks
new generation and strict send authority, reports operational_failure (including
while manually paused), and rejects generic activation/resume with HTTP409.
The console explains review and paused restart and hides its activation control.
HTTP200 /ready intentionally remains an authenticated diagnostic response:
consumers must examine executor_failure, executors and runtime_ready.

Later unattempted Customer Messages in retryable or suppressed state supersede
obsolete Replies only with positive absence of every submission/acceptance
marker. The same check runs at ingress, completion, claim and authorization.
Pause/restart cannot release those obsolete Replies. Suppressed input remains
context, not a queued regeneration; fresh input can continue the Conversation.
Submitted/unknown outcomes and handoff confirmations are preserved. Ordinary
ordered intake questions keep their existing behavior
when later input is retryable; a later suppressed correction invalidates those
questions too. Original Messages, attempts, intake effects and financial reservations are never erased
or refunded. Retained intake counters can cause conservative earlier escalation.

## Recovery after executor failure

1. Pause globally using the private console; retain the existing witness and
   individual Conversation controls. Do not use repeated activation attempts.
2. Inspect sanitized service error types and the intelligence SQLite failure
   (lock, storage, integrity or permissions), plus processing/outbox/journal state.
   Fix the underlying condition. A completed core transaction with a failed trace
   is still completed: do not regenerate it to reconstruct missing review evidence.
3. Examine pending and submitted/unknown outcomes before restarting. Unknown
   requires the existing exact provider-evidence reconciliation, never a resend.
   Do not clear markers, rewrite SQLite, reset usage or restore a stale journal.
4. Restart the service under supervision, which boots paused. Confirm both
   executors healthy, no executor_failure, unchanged usage/publication/policy,
   SQLite integrity and all individual controls. Review any remaining pending
   Replies; restart alone is not evidence they are appropriate to send.
5. Resume only the existing authorized scope after those checks. This procedure
   does not grant broader customer access or commercial release.

No automatic worker resurrection, missing-trace fabrication or ambiguous replay
is introduced. A submission already past its marker cannot be recalled by a
subsequent failure or Customer correction.

## Verification checkpoint

Eight added regression cases cover real-lifespan trace failure and paused recovery,
outbound executor loss, submitted/unknown preservation and obsolete Reply
cancellation with/without restart, with/without committed intake effects. The
existing ordinary WAHA intake-ordering regression is also required. Final local
regression/intake seam9 passed. CI47679215315 on code1c79454 passed2774 Python
tests plus20 Worker protocol tests, real workerd fixtures and quality/security
checks. The paused Acer installation completed after a private stopped-service
backup: both executors alive, all private configuration/policy/publication/usage
preserved, no pending/unknown YCloud deliveries. Authenticated live console and9
concurrent ready samples confirmed health, pause and budget consistency. No new real
customer flow, paid inference or physical WhatsApp send is part of this fix run.
The previous human test remains historical evidence; a new supervised real flow
is still needed before any commercial release. AUD-01, partial semantic factual
validation and longitudinal availability retain their existing limitations.
