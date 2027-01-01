"""Use the signed channel and its actual operational database."""

from datetime import UTC, datetime, timedelta, timezone

import pytest
from test_luna87_channel import book
from test_luna87_channel import offer as offer
from test_luna87_channel import pytestmark as marks
from test_luna87_channel import salon as salon
from test_luna87_channel import sessions as sessions
from test_pg_pilot import A, post

from rj_studio_ai.livia_pg import cluster
from rj_studio_ai.livia_pg.channel_metrics import report

pytestmark = marks


def test_totals_without_text_and_unknowns_are_not_zeros(salon, sessions, offer):
    assert book(salon, offer)["completed"] == "book"
    name = salon.state.store.pg.db.info.dbname
    now = datetime.now(UTC)
    start = now - timedelta(hours=1)
    end = now + timedelta(minutes=10)
    with cluster.owner(name) as db, db.transaction():
        totals = report(db, start, end)
        assert totals["conversations"] == 1
        assert totals["inbound"] == totals["processed"] == totals["accepted"] == 2
        assert totals["unknown_delivery"] == totals["pending"] == 0
        assert totals["last_suppressed_check"] == totals["last_suppressed_paused"] == 0
        assert totals["attempted_stages"] == 8
        assert totals["traced_turns"] == 2
        assert totals["known_microbrl"] == totals["reply_microbrl"] > 0
        assert totals["unknown_cost_stages"] == 0
        assert totals["provider_samples"] == 8
        assert totals["bookings"] == 2 and totals["whatsapp_active"] == 1
        assert totals["valid_times"] == 2 and totals["p95_ms"] >= totals["p50_ms"]
        assert all(
            type(value) is int or value is None
            for key, value in totals.items()
            if key not in {"start", "end"}
        )
        btz = timezone(timedelta(hours=-3))
        assert totals == report(db, start.astimezone(btz), end.astimezone(btz))
        empty = report(db, start - timedelta(days=1), start)
        assert empty["inbound"] == empty["bookings"] == empty["traced_turns"] == 0
        assert empty["p95_ms"] is None and empty["provider_ms"] is None
        for begin, until in (
            (end, start),
            (start, start),
            (start, now + timedelta(days=31)),
            (start.replace(tzinfo=None), end),
        ):
            with pytest.raises(ValueError):
                report(db, begin, until)
        check_batch(db, start, end, now, answered=True)
        assert salon.ops.post("/ops/pause").status_code == 200
        assert post(salon, A, "paused-inspection", "Mais uma dúvida") == 204
        paused = report(db, start, end)
        assert paused["last_suppressed_check"] == 1
        check_batch(db, start, end, now, answered=False)
        # Exercise alternative operator states only in an uncommitted transaction.
        with db.transaction(force_rollback=True):
            db.execute(
                """INSERT INTO conversation_automation_controls
                       SELECT id,'synthetic',1,1,%s,NULL FROM conversations
                       ON CONFLICT (conversation_id) DO UPDATE SET paused=1,resumed_at=NULL""",
                (now.isoformat(),),
            )
            assert report(db, start, end)["last_suppressed_paused"] == 1
            db.execute(
                "UPDATE conversation_automation_controls SET paused=0, resumed_at=%s",
                (end.isoformat(),),
            )
            assert report(db, start, end)["last_suppressed_released"] == 1
            db.execute("""UPDATE livia_channel_traces
                       SET payload=(payload::jsonb #- '{stages,0,cost_microbrl}')::text""")
            assert report(db, start, end)["unknown_cost_stages"] == 2
            for state in ("missed", "done", "cancelled"):
                db.execute(
                    """UPDATE agenda_records SET body=jsonb_set(body,'{status}',to_jsonb(%s::text))
                              WHERE kind='visits' AND body->>'origin'='WhatsApp'""",
                    (state,),
                )
                assert report(db, start, end)["whatsapp_active"] == 0
        assert report(db, start, end) == paused


def check_batch(db, start, end, now, *, answered):
    # The fragment may be in a later reporting window than its leader.
    with db.transaction(force_rollback=True):
        boundary = now + timedelta(minutes=2)
        (leader,) = db.execute("SELECT max(id) FROM messages WHERE direction='inbound'").fetchone()
        (member,) = db.execute(
            """INSERT INTO messages(conversation_id,provider,provider_message_id,
                       direction,body,created_at,recipient_address)
                       SELECT conversation_id,provider,'fragment','inbound','Mais tarde',%s,
                       recipient_address FROM messages WHERE id=%s RETURNING id""",
            (boundary.isoformat(), leader),
        ).fetchone()
        db.execute(
            "UPDATE message_processing SET state='suppressed' WHERE inbound_message_id=%s",
            (member,),
        )
        db.execute("INSERT INTO waha_message_batches VALUES(%s,%s,1)", (leader, member))
        assert report(db, start, end)["last_suppressed_check"] == int(not answered)
        later = report(db, boundary, end)
        assert later["inbound"] == later["grouped_suppressed"] == 1
        assert later["last_suppressed_check"] == int(not answered)
