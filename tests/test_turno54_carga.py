"""A repeatable synthetic measurement of a busy manual Agenda, not an SLA."""

import gzip
import os
from datetime import datetime
from statistics import median, quantiles
from time import perf_counter

import pytest

pytest.importorskip("psycopg")
from test_agenda_pg import MANAGER, PRO, appointment, login, post
from test_agenda_team53 import DESK, panel, register, setup
from test_agenda_team53 import fresh as disposable
from test_turno54 import together

from rj_studio_ai.livia_pg import agenda

fresh = disposable
pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="disposable PG only")


def test_read_and_write_cost_with_history(fresh, monkeypatch):
    moment = datetime.now().astimezone()

    class Frozen(datetime):
        @classmethod
        def now(cls, tz=None):
            return moment.astimezone(tz)

    monkeypatch.setattr(agenda, "datetime", Frozen)
    root = fresh("load")
    with panel(root) as c:
        _, key, users = register(c, root)
        hair, _, day = setup(c, users)
        original = post(c, "visit", day=day, **appointment(hair, 480))["result"]["id"]
        sessions = [login(c, role, users[role]) for role in (MANAGER, DESK, PRO)]
        store = c.app.state.pumps[key].store

        def read(index, conditional=False):
            headers = sessions[index].copy()
            if conditional:
                headers["If-None-Match"] = tags[index]
            started = perf_counter()
            response = c.get("/api/agenda", headers=headers)
            elapsed = perf_counter() - started
            if conditional:
                assert response.status_code == 304 and not response.content
            else:
                response.raise_for_status()
                assert len(response.json()["visits"]) == (0 if index == 2 else count)
            return elapsed, response.content, response.headers["etag"]

        def write():
            started = perf_counter()
            response = c.post(
                "/api/agenda",
                headers=sessions[1],
                json=dict(
                    op="block",
                    key=f"load-{count}",
                    day=day,
                    staff=hair,
                    start=780 if count == 1 else 840,
                    end=810 if count == 1 else 870,
                    reason="Pausa",
                ),
            )
            elapsed = perf_counter() - started
            response.raise_for_status()
            return elapsed, response.content

        for count in (1, 1001):
            if count > 1:
                # Reuse a valid shape with one old appointment per day. This is NOT an
                # importer. Only the measured reads and block writes go through the API.
                with store._connect() as db:
                    db.execute(
                        """INSERT INTO agenda_records(kind,id,body)
                           SELECT 'visits',k,body || jsonb_build_object(
                             'id',k,'day',to_char(current_date-n-1,'YYYY-MM-DD'),
                             'status','done','history','[]'::jsonb)
                           FROM agenda_records CROSS JOIN
                             (SELECT n,lpad(to_hex(n),32,'0') AS k
                                FROM generate_series(1,1000) n) samples
                           WHERE kind='visits' AND id=?""",
                        (original,),
                    )
            times = []
            for _ in range(8):
                results = together(lambda: read(0), lambda: read(1), lambda: read(2))
                times.extend(t * 1000 for t, _, _ in results)
            desk = results[1][1]
            tags = [tag for _, _, tag in results]
            polls = []
            for _ in range(8):
                validated = together(
                    lambda: read(0, True), lambda: read(1, True), lambda: read(2, True)
                )
                polls.extend(t * 1000 for t, _, _ in validated)
            w, _ = write()
            assert len(c.get("/api/agenda", headers=sessions[0]).json()["blocks"]) == (
                1 if count == 1 else 2
            )
            print(
                f"visits={count}, 24 reads, p50={median(times):.0f} ms, "
                f"p95={quantiles(times, n=20, method='inclusive')[18]:.0f} ms, "
                f"write={1000 * w:.0f} ms, desk={len(desk)} bytes, "
                f"gzip6={len(gzip.compress(desk, compresslevel=6))} bytes; "
                f"24 polls, p50={median(polls):.0f} ms, "
                f"p95={quantiles(polls, n=20, method='inclusive')[18]:.0f} ms"
            )
