"""Bounded idle sessions. Never hand a physical connection to a different business."""

import time
from contextlib import contextmanager
from hashlib import sha256
from threading import Lock

import psycopg
from psycopg.pq import TransactionStatus


def open_db(dsn, factory):
    return psycopg.connect(
        dsn,
        connect_timeout=3,
        options="-c search_path=public -c lock_timeout=5000 -c statement_timeout=10000 "
        "-c idle_in_transaction_session_timeout=30000 -c idle_session_timeout=90000",
        row_factory=factory,
        prepare_threshold=None,
    )


class Sessions:
    """The caller's semaphore covers checkout through cleanup, separately for each kind."""

    def __init__(self, slots):
        self.slots = slots
        self.mutex = Lock()
        self.idle = []
        self.opened = {}
        self.live = self.peak = self.reused = self.created = 0
        self.closed = False

    def _retire(self, conn):
        self.opened.pop(conn, None)
        conn.close()
        self.live -= 1

    def close(self):
        with self.mutex:
            self.closed = True
            for _, _, conn in self.idle:
                self._retire(conn)
            self.idle.clear()

    def checkout(self, route, dsn, factory, *, fresh=False):
        with self.mutex:
            if self.closed:
                raise RuntimeError("Serviço encerrado.")
            now = time.monotonic()
            while self.idle and self.idle[0][0] + 30 < now:
                self._retire(self.idle.pop(0)[2])
            for i in range(len(self.idle) - 1, -1, -1):
                _, bound, conn = self.idle[i]
                if bound == route and not fresh:
                    self.idle.pop(i)
                    if (
                        conn.closed
                        or conn.info.transaction_status != TransactionStatus.IDLE
                        or self.opened[conn] + 300 <= now
                    ):
                        self._retire(conn)
                        continue
                    return conn, True
            if self.live >= self.slots:
                if not self.idle:
                    raise RuntimeError("Capacidade esgotada.")
                self._retire(self.idle.pop(0)[2])
            self.live += 1
            self.peak = max(self.peak, self.live)
            self.created += 1
        try:
            conn = open_db(dsn, factory)
            with self.mutex:
                self.opened[conn] = time.monotonic()
            return conn, False
        except BaseException:
            with self.mutex:
                self.live -= 1
            raise

    def release(self, route, conn, clean):
        ok = False
        try:
            if (
                clean
                and not conn.closed
                and not conn.autocommit
                and conn.info.transaction_status == TransactionStatus.IDLE
            ):
                # No prepared statement cache. DISCARD also releases session locks,
                # resets role, search_path, custom parameters, temp tables and LISTEN.
                conn.autocommit = True
                conn.execute("DISCARD ALL")
                conn.autocommit = False
                ok = True
        except (psycopg.Error, ValueError):
            # The transaction has already committed. Never retry the business action.
            ok = False
        finally:
            with self.mutex:
                if self.closed or not ok:
                    self._retire(conn)
                else:
                    self.idle.append((time.monotonic(), route, conn))

    @contextmanager
    def lease(self, key, dsn, factory):
        route = (key, sha256(dsn.encode()).digest())
        conn, reusing = self.checkout(route, dsn, factory)
        if reusing:
            # A killed backend can still look IDLE until the next real I/O.
            # Only this probe may replace a stale socket, before BEGIN and before
            # the caller gets access. Never retry a transaction or its commit.
            try:
                conn.autocommit = True
                conn.execute("SELECT 1")
                conn.autocommit = False
            except (psycopg.Error, ValueError):
                with self.mutex:
                    self._retire(conn)
                conn, _ = self.checkout(route, dsn, factory, fresh=True)
            else:
                with self.mutex:
                    self.reused += 1
        clean = False
        try:
            conn.row_factory = factory
            with conn.transaction():
                yield conn
            clean = True
        finally:
            self.release(route, conn, clean)
