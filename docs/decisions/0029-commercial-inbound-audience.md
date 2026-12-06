# Additive commercial inbound audience authorization

Accepted 2026-12-06 following the owner's explicit full commercial release in
the same exclusive chat. See approved V1-commercial-release spec. Existing
financial policy is immutable: changing its allowlist scope/ID or replacing its
Durable Object would lose or bypass historical carry and consumed identities.

Append a separate audience authorization bound to original scope/policy ID,
owner-approval digest and timestamp, while both authorities are paused. The
external operator performs CAS and stores it in the existing object. Local
adoption occurs only after exact remote verification. Response loss is recovered
by reading and adopting the same authorization, without automatically repeating
the mutation. A different grant cannot overwrite it. Original journal scope,
financial approval, consumed identities and monthly counters stay unchanged.

After adoption, external model/submission/activation calls require its ID. An
old restored local checkpoint cannot activate or spend through the newer remote
approval without adopting it. This retains the existing AUD-01 joint-rollback
limitation; it does not claim administrative independence.

Authenticated customer-initiated text can enter beyond the original list. All
replies still require canonical inbound window evidence, no opt-out, human
release, healthy executors, approved budget and the existing strict transport.
Pausable ingress is context only and never a backlog campaign. No list wildcard,
new tenant, proactive campaign, budget increase, credential rotation or main merge.
Commercial authorization does not certify arbitrary model prose or24/7 uptime.
