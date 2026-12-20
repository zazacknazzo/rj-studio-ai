"""Persist authenticated team text without turning it into an AI Reply or work."""


def record_human_text(connection, event, timestamp):
    if event.body is None:
        return
    effect = connection.execute(
        "SELECT conversation_id FROM human_pause_effects WHERE provider=? AND channel_id=? "
        "AND customer_address=? AND provider_message_id=?",
        (event.provider, event.channel_id, event.customer_address, event.provider_message_id),
    ).fetchone()
    if effect is None:
        return
    # An echo proven to be an existing AI submission is not new team speech.
    if connection.execute(
        "SELECT 1 FROM outbound_deliveries WHERE provider=? AND provider_channel_id=? "
        "AND recipient_address=? AND provider_message_id=?",
        (event.provider, event.channel_id, event.customer_address, event.provider_message_id),
    ).fetchone():
        return
    occurred = (event.metadata.message_occurred_at or event.metadata.occurred_at).isoformat()
    values = (effect[0], event.body, occurred)
    prior = connection.execute(
        "SELECT conversation_id,body,occurred_at FROM human_message_context "
        "WHERE provider=? AND channel_id=? AND provider_message_id=?",
        (event.provider, event.channel_id, event.provider_message_id),
    ).fetchone()
    if prior is not None:
        if tuple(prior) != values:
            raise ValueError("Conflicting human Message context")
        return
    connection.execute(
        "INSERT INTO human_message_context "
        "(conversation_id,provider,provider_message_id,channel_id,body,occurred_at,received_at) "
        "VALUES (?,?,?,?,?,?,?)",
        (
            effect[0],
            event.provider,
            event.provider_message_id,
            event.channel_id,
            event.body,
            occurred,
            timestamp,
        ),
    )
