# YCloud live — owner-authorized integration, 2026-12-05

The owner authorized the official YCloud provider, existing console integration,
credentials/webhooks and a bounded real conversation with one explicitly named
participant. This chat owns `codex/ycloud-live-20261205` exclusively. No main merge,
account deletion, deregistration or continuous commercial release is authorized.

Keep the current published Knowledge/personality, OpenAI generation, context,
handoff and operational controls. Preserve the original WAHA database and ledgers.
Only one provider may emit; stop WAHA before selecting YCloud. Telnyx remains a
diagnostic/future alternative until its own readiness gates are satisfied.

Authenticate raw webhook bytes with YCloud-Signature, reject stale signatures,
bind WABA/phone/participant, deduplicate stable message IDs, preserve monotonic
delivery status, and treat Business App echoes as human intervention. Never
generate from history/sync/media. Respond only inside the customer service window.
Opt-out revokes the participant until explicit operator review.

Use local sealed state plus an external durable one-shot submission witness.
`externalId` is correlation, not provider idempotency. No automatic resend after
timeout, malformed response or unclear acceptance. Restart is paused; test is
bounded by one hour and 20 model reservations. AUD-01/AR-02 remain open: a new
provider or a same-account witness alone does not establish independent-principal
rollback safety. Continuous commercial activation is unavailable in this slice.

Acceptance: tests at signature/parser, transport ambiguity, durable dedup, manual
pause, opt-out, service window, exclusive provider and actual runtime seams;
real inbound → OpenAI → persisted reply → YCloud receipt → delivered status;
second turn sees history; existing console shows/control selected provider;
branch pushed and observed evidence separated from unproven behavior.
