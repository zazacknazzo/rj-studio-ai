# ADR0030 — Bounded YCloud envelope time, strict original Message time

- Date:2026-12-06
- Status: accepted, scoped correction to the owner-requested Acer recovery

An authenticated customer Message after resume was suppressed before generation:
its original sendTime was already in the past, while the YCloud envelope
createTime was227ms ahead of the synchronized local receipt clock. Strictly
requiring source<=event<=receipt made independent envelope-clock precision an
accidental generation and delivery gate.

Only the YCloud Store allows event-receipt<=1second. The original Message time
must still be aware, non-future at first receipt, <=event and strictly newer than
each applicable global/conversation resume cutoff. Missing, old, future or
inconsistent source evidence still denies work. Other providers retain zero
envelope skew. There is no clock change, wait/retry, reactivation by timestamp,
new authority or alteration of the received data.

Persist the original receipt unchanged. For eligibility only, validate that bound
and derive event=min(event,receipt) before calling the unchanged provider-neutral
WhatsApp policy. The24-hour age and customer-initiated scope remain based on the
original source time; receipt/envelope cannot renew them. Pause, opt-out, human
takeover, sealed journal and one-shot submission controls retain authority.

Do not revive already suppressed Messages. The existing operator CAS may resume
only the owner's test Conversation for future customer input. Business App
messages will pause it again; disabling that protection is outside this fix.
