# Shared Message batching

Status: in-progress

Implement the shared YCloud/WAHA turn boundaries, durable leaders, bounded
adaptive debounce and proof-before-supersession behavior in the approved
`docs/specs/V1-final-review.md`. Preserve AR-02 and reservations. Verify restart,
replay, concurrency, human control and provider parity with synthetic fixtures.

## Comments

2026-12-06: baseline gap reproduced by missing mixin and WAHA-specific filters.
