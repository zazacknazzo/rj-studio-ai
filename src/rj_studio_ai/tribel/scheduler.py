"""Durable wake-up hints and bounded cross-business parallelism in the single dispatcher."""

import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from . import activation, authority, observe
from .activation import Blocked, require


def due(run, busy, count):
    if count <= 0:
        return []
    with run.store.control() as db:
        # Taking a hint must never erase a later one. A local company commit that
        # survived a lost directory transaction is picked up on the next sweep.
        return db.execute(
            """WITH ready AS (
            SELECT id, state, wake_at, last_scan,
                state='active' AND (last_verified IS NULL
                  OR last_verified<=now()-interval '4 minutes') AS inspect
            FROM channels
            WHERE position=1 AND state NOT IN ('retired','awaiting')
              AND NOT tenant=ANY(%s::text[])
              AND (wake_at<=now() OR last_scan IS NULL
               OR (state='requested' AND last_scan<=now()-interval '1 minute')
               OR (state='active' AND (last_scan<=now()-interval '30 seconds'
                            OR expires_at<=now()))
               OR last_scan<=now()-interval '5 minutes')
            ORDER BY last_scan NULLS FIRST, wake_at NULLS LAST, id LIMIT %s
            FOR UPDATE SKIP LOCKED)
           UPDATE channels c SET last_scan=clock_timestamp(),
                 wake_at=CASE WHEN c.wake_at>now() THEN c.wake_at END
           FROM ready WHERE c.id=ready.id RETURNING c.tenant,c.id,c.epoch,c.state,
                 c.worker,c.authority_revision,c.policy,c.cap,c.sends,c.calls,
                 c.expires_at,ready.inspect""",
            (list(busy), count),
        ).fetchall()


def remind(run, row):
    """One turn per company per pass. Keep all other threads and newer arrivals eligible."""
    with run.store.company(row["tenant"]) as db:
        at = db.execute(
            """SELECT min(at) FROM (
             SELECT max(e.recorded_at)+interval '2 seconds' AS at FROM whatsapp_entries e
              JOIN whatsapp_threads t ON e.thread=t.id WHERE e.channel=%s
              AND e.actor='peer' AND e.state='queued' AND e.epoch=%s AND t.mode='auto'
              GROUP BY e.thread
             UNION ALL SELECT clock_timestamp() FROM whatsapp_jobs WHERE
               channel=%s AND state='prepared' AND source='team'
             UNION ALL SELECT clock_timestamp() FROM whatsapp_stops WHERE NOT witnessed
             ) ready""",
            (row["id"], row["epoch"], row["id"]),
        ).fetchone()[0]
    if not at:
        return
    with run.store.control() as db:
        db.execute(
            """UPDATE channels SET wake_at=least(wake_at,%s)
                     WHERE id=%s AND epoch IS NOT DISTINCT FROM %s AND state=%s""",
            (at, row["id"], row["epoch"], row["state"]),
        )


def verify(run, row):
    key = row["tenant"]
    proof = run.runtime.command(key, "status")
    require(
        proof["active"]
        and not proof["pending"]
        and proof["channel"] == row["id"]
        and proof["revision"] == row["authority_revision"]
        and proof["until"] == round(row["expires_at"].timestamp() * 1000)
        and all(proof[k] == row[k] for k in ("epoch", "policy", "cap", "calls", "sends")),
        "channel.policy",
    )
    with run.store.control() as db:
        require(
            db.execute(
                """UPDATE channels SET last_verified=clock_timestamp()
                  WHERE id=%s AND epoch=%s AND state='active' AND worker=%s
                  RETURNING id""",
                (row["id"], row["epoch"], run.boot),
            ).fetchone()
        )


def serve(engine, row):
    run = engine.run
    key = row["tenant"]
    try:
        if row["state"] == "requested":
            return "activated" if run.activate(key) else "awaiting"
        if row["state"] != "active":
            run.mirror_stops(key)
            remind(run, row)
            return "held"
        if row["inspect"]:
            verify(run, row)
        result = engine.process(key, epoch=row["epoch"])
        if result != "paused":
            remind(run, row)
        return result
    except Exception as error:
        if isinstance(error, authority.Unavailable):
            code = "authority.unavailable"
        elif isinstance(error, Blocked):
            code = str(error)
        else:
            code = "worker.failure"
        logging.getLogger("tribel").warning(
            "worker.hold code=%s type=%s", code, type(error).__name__
        )
        with run.store.control() as db:
            if row["state"] in {"requested", "active"}:
                if not row["epoch"] or not activation.pause(db, key, code, row["epoch"]):
                    return "obsolete"
            elif db.execute(
                """SELECT 1 FROM channels WHERE tenant=%s AND id=%s
                     AND epoch IS NOT DISTINCT FROM %s AND state=%s FOR SHARE""",
                (key, row["id"], row["epoch"], row["state"]),
            ).fetchone():
                observe.signal(db, code, tenant=key)
            else:
                return "obsolete"
        return "paused"


class Scheduler:
    def __init__(self, engine, workers=4):
        if type(workers) is not int or not 1 <= workers <= min(16, engine.run.store.slots - 2):
            raise ValueError("Reserve conexões para supervisão e revogações.")
        self.engine = engine
        self.run = engine.run
        self.workers = workers
        self.pending = {}
        self.pulse = self.release = 0
        self.revoking = None
        self.total = 0
        self.pool = None
        self.wake = threading.Event()

    def __enter__(self):
        require(self.run._lock and self.pool is None)
        self.pool = ThreadPoolExecutor(max_workers=self.workers + 1, thread_name_prefix="tribel")
        return self

    def __exit__(self, *args):
        self.pool.shutdown(wait=True, cancel_futures=False)
        self.pool = None
        self.collect()

    def collect(self):
        results = {}
        for key, future in list(self.pending.items()):
            if future.done():
                self.pending.pop(key)
                results[key] = future.result()
                self.total += 1
        if self.revoking and self.revoking.done():
            future, self.revoking = self.revoking, None
            future.result()
        return results

    def step(self):
        require(self.pool is not None and self.run.store.available())
        self.wake.clear()
        results = self.collect()
        now = time.monotonic()
        if now >= self.pulse:
            self.run.beat(dict(busy=len(self.pending), capacity=self.workers, cycles=self.total))
            self.pulse = now + 10
        if now >= self.release and not self.revoking:
            self.revoking = self.pool.submit(self.run.flush_revocations)
            self.release = now + 3
        for row in due(self.run, self.pending, self.workers - len(self.pending)):
            self.pending[row["tenant"]] = self.pool.submit(serve, self.engine, row)
            self.pending[row["tenant"]].add_done_callback(self.completed)
        return results

    def completed(self, _):
        self.wake.set()

    def wait(self):
        self.wake.wait(0.35)

    def loop(self, shutdown):
        while not shutdown.is_set():
            self.step()
            if not shutdown.is_set():
                self.wait()
