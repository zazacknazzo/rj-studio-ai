# Shared turns, team context and observed operational state

Accepted 2026-12-06 within the owner's approved V1 final-review scope.

Message batching belongs to shared orchestration. The real YCloud composition
uses the same bounded durable batching component as WAHA, with an explicit
provider predicate. The historic `waha_message_batches` table remains in place:
its canonical Message foreign keys preserve identity and restart behavior.
Renaming or rebuilding persisted history is unnecessary. WAHA echo detection
and channel-specific gates remain transport responsibilities. Supersession
requires positive local proof of no submission, under the same journal lock
as the strict YCloud submission boundary. Unknown/in-flight outcomes and their
reservations are never rearmed or silently cancelled.

Manual pause is a durable control. A model reservation being unresolved while
the generator is actually running is healthy work, not a manual pause. Runtime
observations and timestamped connection probes explain status; they do not
authorize generation or sending. Unknown availability remains unknown, including
OpenAI, the public webhook and Cloudflare when no fresh probe exists. A backend
HTTP response alone proves none of those external capabilities.

Authenticated team text is separate private context, not an AI Reply, an outbox
intent or a new generation job. It participates in bounded Conversation history
after human release while handoff-suppressed inbound work remains terminal.
Provider/channel/customer boundaries remain authoritative; cross-provider
customer identity or local numeric Message IDs do not imply trace identity.

The private console stores review evidence and ten human scores separately from
approved Knowledge. Model prose remains untrusted: source facts shown in a trace
are reference context, not proof that all statements were verified. Narrow
mechanical claim checks may escalate unsafe replies; they cannot certify the
semantics of arbitrary prose. This limitation remains a supervised-release gate.

Integrity checks, full authenticated journal replay and budget controls remain.
Polling avoids per-terminal-Message replay and shares an authenticated clock
sample across threads. During a time-authority outage, a short retry backoff
continues to deny spending; it does not reuse expired time evidence.

No unrestricted commercial activation, main merge, new paid call or provider
change follows from this decision. AUD-01 remains technically open under the
existing owner's explicit residual-risk acceptance.

Independent-review amendment, 2026-12-06: a real-lifespan executor's death blocks
generation and strict send authority and appears as an operational failure even
under manual pause. HTTP200 /ready remains a diagnostic response; runtime_ready,
executor_failure and per-executor health report actual capability. The console
blocks activation and explains review/restart. No automatic thread restart or
regeneration follows a post-commit trace failure: completed processing and any
submitted/unknown outcomes must first be reviewed, then restart boots paused.
Pre-lifespan manual runners remain an explicit test/maintenance mode, not a claim
that production workers are alive. Paused/suppressed unattempted later Customer
Messages invalidate only provably unsubmitted obsolete Replies. Intake effects
remain conserved, without pretending to undo business transactions or spending.
