"""Historical YCloud evidence is readable, but cannot issue a new reply or an offer."""

import hashlib
import json

from rj_studio_ai.ycloud_policy import logical_identity

from .archive_data import check


def line_id(store, tenant, number, waba):
    return store.digest("import-line:" + tenant, json.dumps([number, waba], separators=(",", ":")))


def deny_token(store, tenant, prior):
    return store.digest("import-stop:" + tenant, prior)


def contact_restrictions(store, tenant):
    """Check a destination within a single transaction. Never use it as a customer ID."""

    def load(db):
        stopped = {r[0] for r in db.execute("SELECT participant FROM whatsapp_stops")}
        imported = {r[0] for r in db.execute("SELECT digest FROM inherited_revocations")}
        if not stopped and not imported:
            return None

        def restricted(digits):
            if not digits:
                return False
            peer = "+" + digits
            if stopped and store.digest("participant:" + tenant, peer) in stopped:
                return True
            return (
                bool(imported)
                and deny_token(store, tenant, hashlib.sha256(peer.encode()).hexdigest()) in imported
            )

        return restricted

    return load


def token(store, tenant, kind, *args):
    return store.digest(
        "import-receipt:" + tenant, json.dumps([kind, *args], separators=(",", ":"))
    )


def duplicate(store, db, line, event, provider_id, aliases):
    t = line["tenant"]
    values = [token(store, t, "event", event), token(store, t, "inbound", provider_id)]
    values.append(token(store, t, "retired", logical_identity(provider_id)))
    values.extend(token(store, t, "alias", ns, ref) for ns, ref in aliases)
    return (
        db.execute(
            "SELECT 1 FROM inherited_receipts WHERE digest=ANY(%s) LIMIT 1", (values,)
        ).fetchone()
        is not None
    )


def remember(store, db, line, credentials):
    check(line.get("verified_at") and line.get("credentials"))
    binding = line_id(store, line["tenant"], credentials.number, credentials.waba)
    origin = db.execute("SELECT line FROM origin_proof").fetchone()
    check(not origin or origin[0] == binding)
    db.execute(
        """INSERT INTO whatsapp_accounts(channel,binding)
                 VALUES (%s,%s) ON CONFLICT DO NOTHING""",
        (line["id"], binding),
    )
    check(
        db.execute(
            "SELECT binding FROM whatsapp_accounts WHERE channel=%s", (line["id"],)
        ).fetchone()
        == (binding,)
    )


def series(db, channel):
    rows = db.execute(
        """SELECT channel FROM whatsapp_accounts WHERE binding=(
                     SELECT binding FROM whatsapp_accounts WHERE channel=%s)""",
        (channel,),
    ).fetchall()
    return [r[0] for r in rows] or [channel]


def ambiguous(db, channel):
    # A retired line without a verifiable business account cannot grant a
    # new owner the right to reply automatically to an old conversation.
    return bool(
        db.execute(
            """SELECT 1 FROM whatsapp_threads t
        LEFT JOIN whatsapp_accounts a ON a.channel=t.channel
        WHERE a.binding IS NULL AND t.channel<>%s
        UNION ALL SELECT 1 FROM whatsapp_threads t
          JOIN whatsapp_accounts a ON a.channel=t.channel
          GROUP BY a.binding,t.participant HAVING count(*)>1 LIMIT 1""",
            (channel,),
        ).fetchone()
    )


def existing_thread(store, db, line, peer):
    # Only authenticated, verified YCloud bindings can continue the same conversation.
    # A rehearsal cannot access a real customer, even with the same synthetic phone.
    if not line.get("verified_at") or not line.get("credentials"):
        return None
    tenant = line["tenant"]
    participant = store.digest("participant:" + tenant, peer)
    if db.execute(
        "SELECT 1 FROM inherited_revocations WHERE digest=%s",
        (deny_token(store, tenant, hashlib.sha256(peer.encode()).hexdigest()),),
    ).fetchone():
        db.execute(
            "INSERT INTO whatsapp_stops(participant) VALUES (%s) ON CONFLICT DO NOTHING",
            (participant,),
        )
    # Preserve the card, an old stop and human review. A new route cannot inherit
    # a confirmation, a reply window or an in-progress operation.
    return db.execute(
        """UPDATE whatsapp_threads t SET channel=%s,revision=revision+1,pending=NULL,
               last_inbound=NULL,history_after=coalesce((
                    SELECT max(id) FROM whatsapp_entries WHERE thread=t.id),0)
             WHERE id=(SELECT id FROM whatsapp_threads WHERE channel=ANY(%s)
                 AND peer=%s AND participant=%s ORDER BY updated_at DESC,id LIMIT 1)
             RETURNING id""",
        (line["id"], series(db, line["id"]), peer, participant),
    ).fetchone()


def history(db, store, snap, archive_channel):
    tenant = snap.key
    db.execute(
        "INSERT INTO whatsapp_accounts(channel,binding) VALUES(%s,%s)",
        (archive_channel, line_id(store, tenant, snap.phone, snap.waba)),
    )
    if snap.prior_seen:
        db.execute(
            "INSERT INTO inherited_receipts(digest) SELECT unnest(%s::text[])",
            ([token(store, tenant, "retired", digest) for digest in snap.prior_seen],),
        )
    for prior in snap.stops:
        db.execute(
            "INSERT INTO inherited_revocations(digest) VALUES (%s)",
            (deny_token(store, tenant, prior),),
        )
    for email, account in snap.members.items():
        if account["role"] == "agenda":
            db.execute("INSERT INTO inherited_calendar(actor) VALUES (%s)", (email,))
    for channel, event, identifier, aliases in db.execute("""SELECT channel_id,event_id,
                     provider_message_id,aliases_json FROM inbound_event_receipts""").fetchall():
        check(channel == snap.phone)
        entries = [
            token(store, tenant, "event", event),
            token(store, tenant, "inbound", identifier),
        ]
        entries.extend(token(store, tenant, "alias", ns, ref) for ns, ref in json.loads(aliases))
        db.execute(
            """INSERT INTO inherited_receipts(digest)
                       SELECT unnest(%s::text[]) ON CONFLICT DO NOTHING""",
            (entries,),
        )
    rows = db.execute("""SELECT c.id,o.opaque_id,c.customer_address,c.updated_at,
        EXISTS(SELECT FROM conversation_handoffs h WHERE h.conversation_id=c.id AND active=1)
        OR EXISTS(SELECT FROM conversation_automation_controls p
                  WHERE p.conversation_id=c.id AND paused=1)
        FROM conversations c LEFT JOIN conversation_operation_ids o
           ON o.conversation_id=c.id""").fetchall()
    for conversation, identity, peer, stamp, previous_hold in rows:
        check(identity and peer)
        participant = store.digest("participant:" + tenant, peer)
        stopped = hashlib.sha256(peer.encode()).hexdigest() in snap.stops
        if stopped:
            db.execute("INSERT INTO whatsapp_stops(participant) VALUES (%s)", (participant,))
        # Unknown context and administrative pauses require review. No imported
        # timestamp grants a new 24-hour reply window. Clear pending proposals.
        mode = "stopped" if stopped else "human"
        reason = "stop" if stopped else ("legacy.hold" if previous_hold else "legacy.review")
        db.execute(
            """INSERT INTO whatsapp_threads(id,channel,peer,participant,mode,reason,
                    updated_at,stopped_at) VALUES (%s,%s,%s,%s,%s,%s,%s,
                    CASE WHEN %s THEN now() END)""",
            (identity, archive_channel, peer, participant, mode, reason, stamp, stopped),
        )
        if not stopped:
            db.execute(
                """INSERT INTO whatsapp_reviews(id,thread,reason) VALUES (%s,%s,%s)""",
                (identity, identity, reason),
            )
        rows = db.execute(
            """SELECT m.id,
                 CASE WHEN m.direction='inbound' THEN 'peer' ELSE 'assistant' END AS actor,
                 m.body,m.created_at::timestamptz AS at,
                 CASE WHEN m.direction='inbound' AND EXISTS(
                    SELECT 1 FROM messages a JOIN outbound_deliveries x
                    ON x.outbound_message_id=a.id WHERE a.in_reply_to_message_id=m.id
                    AND x.state IN ('accepted','sent','delivered','read','accepted_legacy'))
                     THEN 'answered'
                   WHEN m.direction='inbound' OR d.state IS NULL OR d.state='cancelled' THEN 'held'
                   WHEN d.state='accepted_legacy' THEN 'accepted' ELSE d.state END,
                 d.provider_message_id
              FROM messages m LEFT JOIN outbound_deliveries d ON d.outbound_message_id=m.id
              WHERE m.conversation_id=%s
              UNION ALL SELECT h.id,'human',h.body,h.occurred_at::timestamptz,'observed',NULL
              FROM human_message_context h WHERE h.conversation_id=%s
              ORDER BY 4,1,2""",
            (conversation, conversation),
        ).fetchall()
        last = 0
        for original, actor, body, at, state, external in rows:
            check(
                state in {"answered", "held", "observed", "accepted", "sent", "delivered", "read"}
            )
            last = db.execute(
                """INSERT INTO whatsapp_entries(thread,channel,actor,identity,
                  happened_at,body,state,recorded_at,seen_at,external_id)
                  VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
                (
                    identity,
                    archive_channel,
                    actor,
                    "history-" + str(original),
                    at,
                    body,
                    state,
                    at,
                    at,
                    external,
                ),
            ).fetchone()[0]
        db.execute("UPDATE whatsapp_threads SET history_after=%s WHERE id=%s", (last, identity))
