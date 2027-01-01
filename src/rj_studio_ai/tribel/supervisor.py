"""One observer per installation. No HTTP payloads or business identifiers in the mail feed."""

import logging
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from . import observe, runtime, signals
from .archive_data import check, outside

ZONE = ZoneInfo("America/Sao_Paulo")
WINDOW = 30


def sample(store, folder, role):
    try:
        return runtime.probe(store, folder, role) == {"ready": True}
    except Exception:
        # The socket may be absent, stale, refused, or have failed the database check.
        return False


def calendar(db, role, first, last):
    check(role in ("hooks", "web") and first < last)
    counts = db.execute(
        """SELECT count(*) AS sampled,
        count(*) FILTER (WHERE NOT CASE WHEN %s='web' THEN web ELSE hooks END) AS failed
        FROM observed_minutes WHERE minute>=%s AND minute<%s""",
        (role, first, last),
    ).fetchone()
    return dict(minutes=last - first, unobserved=last - first - counts["sampled"], **counts)


def readings(db, now, web, hooks):
    """A failed sample wins for that minute. Never call an unobserved minute healthy."""
    minute = now // 60
    current = datetime.fromtimestamp(now, ZONE).replace(
        day=1, hour=0, minute=0, second=0, microsecond=0
    )
    previous = (current - timedelta(days=1)).replace(day=1)
    start = int(current.timestamp()) // 60
    prior = int(previous.timestamp()) // 60
    db.execute(
        """INSERT INTO observed_minutes AS o(minute,web,hooks) VALUES(%s,%s,%s)
         ON CONFLICT(minute) DO UPDATE SET
              web=o.web AND excluded.web,hooks=o.hooks AND excluded.hooks""",
        (minute, web, hooks),
    )
    db.execute("DELETE FROM observed_minutes WHERE minute<%s", (prior,))
    first = minute - 1439
    hours = {
        item["slot"]: item
        for item in db.execute(
            """
        SELECT (minute-%s)/60 AS slot, count(*) AS measured,
            count(*) FILTER(WHERE NOT web) AS web,
            count(*) FILTER(WHERE NOT hooks) AS hooks
        FROM observed_minutes WHERE minute BETWEEN %s AND %s
        GROUP BY slot""",
            (first, first, minute),
        )
    }
    for role, ready in (("web", web), ("hooks", hooks)):
        data = calendar(db, role, start, minute + 1)
        prior_data = calendar(db, role, prior, start)
        observe.heartbeat(
            db,
            role,
            "ok" if ready else "degraded",
            dict(
                month=current.strftime("%Y-%m"),
                day=dict(
                    first=first,
                    hours=[
                        [hours[index]["measured"], hours[index][role]] if index in hours else [0, 0]
                        for index in range(24)
                    ],
                ),
                **data,
                previous=dict(month=previous.strftime("%Y-%m"), **prior_data),
            ),
        )
        observe.signal(db, "edge." + role, issue=not ready)


def service_status(db, store, now, receiver):
    active = receiver is not None
    info = {"configured": active}
    health = "stopped"
    if active:
        try:
            item = signals.read(receiver, signals.Status, store.instance, now)
        except (OSError, ValueError):
            health = "degraded"
        else:
            health = "ok" if item.healthy else "degraded"
            info.update(last_accepted=item.last_accepted, test_accepted=item.test_accepted)
    observe.heartbeat(db, "alerts", health, info)
    observe.signal(db, "alert.offline", issue=active and health != "ok")
    observe.signal(db, "alert.unconfirmed", issue=not info.get("test_accepted"), level="warning")
    fresh = db.execute("""SELECT 1 FROM heartbeat WHERE component='provisioner' AND health='ok'
                        AND observed_at BETWEEN now()-interval '60 seconds' AND now()""").fetchone()
    observe.signal(db, "provision.offline", issue=not fresh)


def cycle(store, web_sockets, hook_sockets, receiver):
    web = sample(store, web_sockets, "web")
    hooks = sample(store, hook_sockets, "hooks")
    with store.control() as db:
        now = int(time.time())
        readings(db, now, web, hooks)
        service_status(db, store, now, receiver)
    observe.monitor(store)
    with store.control(snapshot=True) as db:
        return signals.report(db, store.instance, int(time.time()))


def run(store, stop, *, feed, web_sockets, hook_sockets, receiver=None, once=False):
    outside(feed, store.root, web_sockets, hook_sockets)
    if receiver is not None:
        outside(receiver, store.root, feed, web_sockets, hook_sockets)
    # Two different feed directories must not allow two observers for the same installation.
    with (
        runtime.single(store.root),
        runtime.single(feed),
        store.reuse(),
        runtime.started.service("observe"),
    ):
        while not stop.is_set():
            start = time.monotonic()
            try:
                pulse = cycle(store, web_sockets, hook_sockets, receiver)
            except Exception:
                # Do not send SQL, paths or provider errors to the mail process.
                logging.getLogger("tribel").error("observer.failed")
                pulse = signals.Pulse(
                    installation=store.instance,
                    at=int(time.time()),
                    critical={"system": 1},
                    warning={},
                )
                signals.publish(feed, "pulse.json", pulse)
                if once:
                    raise
            else:
                signals.publish(feed, "pulse.json", pulse)
                if once:
                    return pulse.summary()
            stop.wait(max(2, WINDOW - (time.monotonic() - start)))
