"""Explicit stop commands sent in consecutive text messages by one contact."""

from collections import deque
from datetime import timedelta

from rj_studio_ai.providers.waha import continued_opt_out, is_waha_opt_out

SILENCE = timedelta(seconds=2)
CONTEXT = 17


def adjacent(earlier, later):
    return timedelta(0) <= later - earlier <= SILENCE


def completed(db, thread):
    """Read only the tail of this thread, including the just-inserted event."""
    rows = db.execute(
        """SELECT channel,epoch,actor,happened_at,seen_at,body
           FROM whatsapp_entries WHERE thread=%s AND id>%s ORDER BY id DESC LIMIT %s""",
        (thread["id"], thread["history_after"], CONTEXT + 1),
    )
    channel, epoch, _, at, seen, body = rows.fetchone()
    partial = []
    for line, period, actor, prior_at, prior_seen, text in rows:
        if (
            actor != "peer"
            or line != channel
            or period != epoch
            or not adjacent(prior_at, at)
            or not adjacent(prior_seen, seen)
        ):
            break
        partial.append(text)
        at, seen = prior_at, prior_seen
    partial.reverse()
    return continued_opt_out(partial, body)


def historical(rows):
    """Read in thread order. An operator or outgoing entry breaks adjacency."""
    partial = deque(maxlen=CONTEXT)
    previous = prior_at = prior_seen = None
    for person, thread, channel, epoch, boundary, inbound, at, seen, body in rows:
        if not inbound:
            previous = None
            continue
        scope = (person, thread, channel, epoch, boundary)
        if scope != previous or not adjacent(prior_at, at) or not adjacent(prior_seen, seen):
            partial.clear()
        if is_waha_opt_out(body) or continued_opt_out(partial, body):
            yield person
        partial.append(body)
        previous, prior_at, prior_seen = scope, at, seen
