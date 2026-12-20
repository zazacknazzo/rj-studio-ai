"""Repeat the S3 HTTP load against disposable dedicated PostgreSQL stores."""

import json
import multiprocessing
import subprocess
import tempfile
import time
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from threading import Event, Thread

import livia_s3_load as s3
import psycopg

from rj_studio_ai.livia_local.companies import create_companies
from rj_studio_ai.livia_pg.cluster import dsn_for, owner, provision_db
from rj_studio_ai.livia_pg.driver import migrate
from rj_studio_ai.livia_pg.store import PgStore


def serve(root, pipe):
    def factory(folder, key, channel, settings):
        return PgStore(provision_db(root, key, migrate), folder, key, channel, settings)

    s3.create_companies = lambda directory: create_companies(directory, store_factory=factory)
    s3.server(root, pipe)


def sample():
    metrics = subprocess.check_output(
        [
            "docker",
            "exec",
            "livia-m1-postgres-1",
            "sh",
            "-c",
            "head -1 /sys/fs/cgroup/cpu.stat; cat /sys/fs/cgroup/memory.current",
        ],
        text=True,
    ).split()
    return time.monotonic(), int(metrics[1]), int(metrics[2])


def measure(root, parent):
    s3.WAVES, s3.CONTACTS = 4, 12
    finished = Event()
    samples, waits = [], []

    def monitor():
        with owner() as c:
            while not finished.is_set():
                samples.append(sample())
                waits.append(
                    c.execute(
                        "SELECT count(*) FROM pg_stat_activity WHERE datname LIKE 'lv_%' "
                        "AND wait_event_type='Lock'"
                    ).fetchone()[0]
                )
                finished.wait(0.4)

    s3.sqlite3 = type(
        "Database", (), {"connect": lambda p: psycopg.connect(dsn_for(root, p.parent.name))}
    )

    class Ready:
        def recv(self):
            result = parent.recv()
            if isinstance(result, dict):
                Thread(target=monitor, daemon=True).start()
            return result

        def send(self, value):
            parent.send(value)

    out = StringIO()
    try:
        with redirect_stdout(out):
            s3.measure(root, Ready())
    finally:
        finished.set()
    start = next(v for v in samples if v[0] - samples[0][0] >= 5)
    end = sample()
    print(
        json.dumps(
            dict(
                json.loads(out.getvalue()),
                postgres=dict(
                    samples=len(samples),
                    peak_cgroup_mib=round(max(v[2] for v in samples) / 2**20, 2),
                    cpu_pct_one_core=round((end[1] - start[1]) / 10000 / (end[0] - start[0]), 2),
                    peak_lock_waiters=max(waits),
                ),
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        parent, child = multiprocessing.Pipe()
        process = multiprocessing.Process(target=serve, args=(root, child))
        process.start()
        child.close()
        try:
            measure(root, parent)
        finally:
            if process.is_alive():
                parent.send("stop")
            process.join(10)
            if process.is_alive():
                process.terminate()
                process.join()
