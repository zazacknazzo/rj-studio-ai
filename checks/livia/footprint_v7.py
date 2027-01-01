"""Inspect legacy connection pressure with an isolated fake desk and signed channel."""

import json
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter

from test_agenda_pg import get
from test_luna87_channel import offer as offer
from test_luna87_channel import pytestmark as marks
from test_luna87_channel import salon as salon
from test_luna87_channel import sessions as sessions

from rj_studio_ai.livia_pg import cluster

pytestmark = marks


def test_installation_connections_and_bounded_reads(salon, sessions, offer, tmp_path):
    key = salon.state.store.pg.desk.company_key
    names = [
        cluster.credentials(tmp_path / "accounts", "control")[0],
        cluster.credentials(tmp_path / "accounts", key)[0],
        cluster.credentials(tmp_path / "channels" / key, "channel")[0],
    ]
    with cluster.owner() as db:

        def counts():
            return db.execute(
                """SELECT count(*),count(distinct datname) FROM pg_stat_activity
                   WHERE datname=ANY(%s) AND backend_type='client backend'""",
                (names,),
            ).fetchone()

        before = counts()
        size = db.execute(
            "SELECT sum(pg_database_size(name)) FROM unnest(%s::text[]) AS name", (names,)
        ).fetchone()[0]
        writers = db.execute(
            """SELECT count(*) FROM pg_locks
                          WHERE locktype='advisory' AND granted
                            AND database IN (SELECT oid FROM pg_database WHERE datname=ANY(%s))""",
            (names,),
        ).fetchone()[0]
        assert writers == 2 and before[0] >= 2
        manager, desk, pro = sessions
        assert len(get(manager)["visits"]) == 1

        def read(index):
            client = (manager, desk, pro)[index % 3]
            begin = perf_counter()
            response = client.get("/api/agenda")
            response.raise_for_status()
            assert len(response.json()["visits"]) == int(client is manager)
            return round((perf_counter() - begin) * 1000)

        start = perf_counter()
        with ThreadPoolExecutor(8) as pool:
            times = sorted(pool.map(read, range(100)))
        elapsed = perf_counter() - start
        after = counts()
        assert after[0] <= before[0] + 1
        print(
            json.dumps(
                dict(
                    visits=1,
                    requests=len(times),
                    concurrent=8,
                    p95_ms=times[94],
                    seconds=round(elapsed, 3),
                    sessions_before=before[0],
                    sessions_after=after[0],
                    writer_locks=writers,
                    size_bytes=int(size),
                )
            )
        )
