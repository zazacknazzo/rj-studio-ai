# Shared durable message batching

The final V1 review reuses one `MessageBatchingMixin` for YCloud and WAHA.
Each composition selects its canonical provider explicitly. Authentication,
scope, Business App echoes, transport and submission authority remain in the
respective adapter/composition. `FragmentBatchingMixin` is the compatibility
composition that adds WAHA's own-echo recognition and existing operational gates.

## Turn formation

Polling groups only new, unattempted, retryable inbound Messages from the same
Conversation and selected provider. Messages remain unchanged. A transaction
persists one immutable leader and ordered members before any model call; absorbed
members become suppressed. Replays and retries reuse that membership. Restart
preserves membership as history but suppresses unattempted backlog; a fresh
Customer Message after activation is needed to resume the Conversation.
The existing `waha_message_batches` table stores these FK-backed message IDs for
both compositions; its historical name does not identify or merge Customers.
No schema rebuild or cross-provider identity migration is needed.

The quiet interval is 1.2 seconds for short fragments, 0.75 seconds for longer
sentences ending in punctuation, and 1 second otherwise. A turn waits at most
3 seconds from its first fragment, contains at most eight Messages and 4096 UTF-8
bytes, and does not absorb a subsequent fragment separated by more than
1.8 seconds. Poll scheduling and work already in progress can add latency; these
values bound debounce, not provider or model response time. Short greetings with
a question mark receive the same quiet interval as other short fragments.

## New arrivals and submission evidence

An unattempted later Customer Message, including one suppressed by a pause,
can supersede an obsolete reply while it is
pending, definitively retryable or held by a current delivery claim. Cancellation
requires absent first/current submission markers, absent provider acceptance,
absent provider message ID and no delivery attempt with a submission marker.
An expired sending lease, unknown outcome, submitted reply or handoff confirmation
is preserved. Ordinary ordered appointment-intake questions retain the existing
exception while later input remains retryable; a later suppressed input (including
pause/boot) invalidates a proven-unsent question too. Cancellation does not undo
committed appointment-intake effects:
they remain conservative bookkeeping and can cause earlier human review, never
justify releasing an obsolete reply. Original
Messages, model reservations and delivery-attempt evidence are never refunded
or erased. Cancelled replies do not enter Customer-visible assistant history.

YCloud performs the supersession check inside the same journal lock immediately
before strict authorization records its submission marker. The one-use permit,
external witness, exact request bytes and rechecks before HTTP are unchanged.
After the marker, an arrival cannot recall the response or authorize a resend.
The residual race of a Message arriving after submission begins remains explicit.

This check also runs when the later Message is persisted during global or
Conversation pause, and at delivery claim/submission after restart. Suppressed
input stays terminal: resuming does not replay it or regenerate the old Reply.
A fresh Customer Message is needed for new generation.

The next generation sees previous Customer Messages and the new coherent turn.
It cannot cross an unresolved delivery barrier. Provider-specific opt-out,
manual intervention, consent, service window and budget gates remain authoritative.
Tests use synthetic identities and intercepted transports; they do not establish
real-world WhatsApp latency or authorize commercial activation.
