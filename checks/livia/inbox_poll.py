"""Measure synthetic read cycles, including the real seal query. No gateway."""

import json
import os
import secrets
from concurrent.futures import ThreadPoolExecutor
from math import ceil
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from threading import Barrier
from time import perf_counter
from unittest.mock import patch

from fastapi.testclient import TestClient
from inbox_lab import attach, login, setup
from inbox_rehearsal import Rehearsal
from psycopg import sql

from rj_studio_ai.livia_pg import app, cluster, ycloud


def stats(values):
    return dict(
        n=len(values),
        median_ms=round(median(values) * 1000, 2),
        p95_ms=round(sorted(values)[ceil(len(values) * 0.95) - 1] * 1000, 2),
        max_ms=round(max(values) * 1000, 2),
    )


def run(client, channel, tabs, paired):
    times, locks, seals, sizes = [], [], [], []

    def read(form):
        start = perf_counter()
        r = client.post("/api/inbox", json=form)
        assert r.status_code == 200
        times.append(perf_counter() - start)
        sizes.append(len(r.content))
        return r.json()

    store = channel.pg.gate.store
    listing = read({})
    ref = listing["items"][0]["id"]
    chat = read(dict(conversation=ref))
    forms = [
        dict(cursor=listing["cursor"]),
        dict(
            conversation=ref,
            cursor=chat["cursor"],
            head=chat["latest"],
            fingerprint=chat["fingerprint"],
        ),
    ]
    assert listing["snapshot"] == chat["snapshot"]
    if not paired:
        forms = forms[:1]
    times.clear()
    sizes.clear()
    seal = ycloud.SealedChannel._seal

    def measure(db):
        start = perf_counter()
        value = seal(db)
        seals.append(perf_counter() - start)
        return value

    lock = store.journal.lock

    class Monitor:
        def __enter__(self):
            start = perf_counter()
            lock.acquire()
            locks.append(perf_counter() - start)
            return self

        def __exit__(self, *args):
            lock.release()

        def __getattr__(self, name):
            return getattr(lock, name)

    barrier = Barrier(tabs, timeout=60)

    def poll(_):
        for _ in range(5):
            barrier.wait()
            for form in forms:
                assert read(form)["unchanged"]

    with (
        patch.object(store.journal, "lock", Monitor()),
        patch.object(ycloud.SealedChannel, "_seal", measure),
        ThreadPoolExecutor(tabs) as pool,
    ):
        start = perf_counter()
        list(pool.map(poll, range(tabs)))
        elapsed = perf_counter() - start
    assert len(times) == len(seals) == 5 * tabs * len(forms)
    return dict(
        tabs=tabs,
        reads_per_cycle=len(forms),
        lock_total_ms=round(sum(locks) * 1000, 2),
        request=stats(times),
        lock=stats(locks),
        seal=stats(seals),
        bytes_per_cycle=sum(sizes) // (tabs * 5),
        burst_seconds=round(elapsed, 3),
    )


def main():
    if os.getenv("LIVIA_PG_TEST") != "1":
        raise RuntimeError("Disposable PostgreSQL only")
    cluster.LOCAL.update(host="127.0.0.1", port=59533)
    with TemporaryDirectory() as tmp:
        root, folder = Path(tmp) / "accounts", Path(tmp) / "channels"
        lab = Rehearsal()
        with TestClient(
            app.create_app(root, rehearsal=lab), base_url=app.ORIGIN, headers={"origin": app.ORIGIN}
        ) as client:
            password = secrets.token_urlsafe(24)
            setup(client, root, password)
            login(client, "operator@aurora.test", password)
            with attach(client.app, folder) as channels:
                channel = channels["Aurora"]
                lab.prepare(channel)
                with channel._connect() as db:
                    db.execute(
                        "INSERT INTO messages(conversation_id,provider,provider_message_id,"
                        "direction,body,created_at,recipient_address) SELECT id,'ycloud',"
                        "'load-'||n,"
                        "'inbound',repeat('texto de teste ',10),"
                        "(now()-interval '7 days'+n*interval '1 second')::text,'test-sender' "
                        "FROM conversations CROSS JOIN generate_series(1,2000) n "
                        "WHERE customer_address='test-0101'"
                    )
                for tabs in (1, 4):
                    for paired in (True, False, False, True):
                        print(json.dumps(run(client, channel, tabs, paired)), flush=True)
        with cluster.owner() as db:
            for directory in (root, folder):
                for entry in directory.glob("db-*"):
                    role = sql.Identifier(cluster.credentials(directory, entry.name[3:])[0])
                    db.execute(sql.SQL("DROP DATABASE {}").format(role))
                    db.execute(sql.SQL("DROP ROLE {}").format(role))


if __name__ == "__main__":
    main()
