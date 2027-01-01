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
        self.live = self.peak = self.reused = self.created = 0
        self.closed = False

    def _retire(self, conn):
        conn.close()
        self.live -= 1

    def close(self):
        with self.mutex:
            self.closed = True
            for _, _, conn in self.idle:
                self._retire(conn)
            self.idle.clear()

    def checkout(self, route, dsn, factory):
        with self.mutex:
            if self.closed:
                raise RuntimeError("Serviço encerrado.")
            now = time.monotonic()
            while self.idle and self.idle[0][0] + 30 < now:
                self._retire(self.idle.pop(0)[2])
            for i in range(len(self.idle) - 1, -1, -1):
                _, bound, conn = self.idle[i]
                if bound == route:
                    self.idle.pop(i)
                    if conn.closed or conn.info.transaction_status != TransactionStatus.IDLE:
                        self._retire(conn)
                        continue
                    self.reused += 1
                    return conn
            if self.live >= self.slots:
                if not self.idle:
                    raise RuntimeError("Capacidade esgotada.")
                self._retire(self.idle.pop(0)[2])
            self.live += 1
            self.peak = max(self.peak, self.live)
            self.created += 1
        try:
            return open_db(dsn, factory)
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
        conn = self.checkout(route, dsn, factory)
        clean = False
        try:
            conn.row_factory = factory
            with conn.transaction():
                yield conn
            clean = True
        finally:
            self.release(route, conn, clean)
