"""Exercise a real, quarantined restore and classify both rollback boundaries."""

import os
import subprocess
import time
from pathlib import Path

import pytest
import test_livia_companies as s3
from fastapi.testclient import TestClient

from rj_studio_ai.livia_local.companies import ORIGIN, create_companies
from rj_studio_ai.providers.base import OutboundOutcomeUnknown

psycopg = pytest.importorskip("psycopg")
pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="local PG only")


def test_import_repeat_backup_and_freeze(tmp_path: Path, monkeypatch):
    from rj_studio_ai.livia_pg import cutover as job
    from rj_studio_ai.livia_pg.cluster import credentials, owner, provision_db

    source, target = tmp_path / "s3", tmp_path / "archive"
    app = create_companies(source)
    sender = app.state.pumps["A"].delivery.sender
    send = sender.send

    def lose(*a, **kw):
        send(*a, **kw)
        raise OutboundOutcomeUnknown()

    monkeypatch.setattr(sender, "send", lose)
    with TestClient(app, base_url=ORIGIN) as client:
        with pytest.raises(BlockingIOError):
            job.cutover(source, target, apply=True)
        for k in "ABC":
            s3.api(client, k, "action", s3.incoming(client, k, "horário?", operation="a" * 32))
        for k in "BC":
            s3.wait_for(client, k, 2)
        s3.switch(client, "C", True)
        for _ in range(100):
            if s3.api(client, "A")["chats"][0]["control"] == "blocked":
                break
            time.sleep(0.05)
    report = job.cutover(source, target)
    assert not target.exists()
    assert all(counts["outbound_deliveries"] == 1 for counts in report.values())
    verify = job.verify

    def interrupt(db, tables):
        verify(db, tables)
        if tables["local_company"][1][0][0] == "simulation-B":
            raise InterruptedError()

    with monkeypatch.context() as m:
        m.setattr(job, "verify", interrupt)
        with pytest.raises(InterruptedError):
            job.cutover(source, target, apply=True)
    for _ in range(2):
        assert job.cutover(source, target, apply=True) == report
    for k in "ABC":
        assert job.compare(target, k)
        with owner(credentials(target, k)[0]) as db:
            assert db.execute("SELECT state,attempt_count FROM outbound_deliveries").fetchone() == (
                "unknown" if k == "A" else "accepted",
                1,
            )
            assert db.execute("SELECT paused,used FROM local_company").fetchone() == (
                int(k == "C"),
                1,
            )
    # A fresh database with no worker, witness, or permission to emit.
    name = credentials(target, "A")[0]
    command = ["docker", "exec", "-i", os.getenv("LIVIA_TEST_PG_CONTAINER", "livia-m1-postgres-1")]
    if os.getenv("LIVIA_TEST_PG_NATIVE") == "1":
        from rj_studio_ai.livia_pg import cluster

        # Use the same disposable loopback cluster for both connections.
        # Do not inherit service selectors or put a password in command arguments.
        assert cluster.LOCAL["host"] == "127.0.0.1"
        assert cluster.LOCAL["port"] in (56446, 56450)
        for var in list(os.environ):
            if var.startswith("PG"):
                monkeypatch.delenv(var)
        password_file = tmp_path / "dump-credentials"
        password_file.touch(mode=0o600)
        password_file.write_text(
            f"127.0.0.1:{cluster.LOCAL['port']}:*:postgres:"
            + (cluster.ROOT / "pg-owner").read_text().strip()
            + "\n"
        )
        monkeypatch.setenv("PGPASSFILE", str(password_file))
        monkeypatch.setenv("PGHOST", "127.0.0.1")
        monkeypatch.setenv("PGPORT", str(cluster.LOCAL["port"]))
        command = []
    t = time.monotonic()
    backup = subprocess.check_output(
        [*command, "pg_dump", "-U", "postgres", "-Fc", "--no-acl", name]
    )
    start = time.monotonic()
    provision_db(target, "restore", lambda db: None)
    restored = credentials(target, "restore")[0]
    subprocess.run(
        [
            *command,
            "pg_restore",
            "--exit-on-error",
            "--single-transaction",
            "-U",
            "postgres",
            "-d",
            restored,
        ],
        input=backup,
        check=True,
    )
    assert job.compare(target, "restore")
    print("Backup s", round(start - t, 3), "RTO verification s", round(time.monotonic() - start, 3))
    with owner(name) as db:
        db.execute("UPDATE local_company SET used=used+1")
    assert not job.compare(target, "A")
    with pytest.raises(ValueError, match="Divergência"):
        job.cutover(source, target, apply=True)
    with owner(name) as db:
        assert db.execute("SELECT used FROM local_company").fetchone() == (2,)
    with owner() as db:
        for key in ("A", "B", "C", "restore"):
            ident = psycopg.sql.Identifier(credentials(target, key)[0])
            db.execute(psycopg.sql.SQL("DROP DATABASE {}").format(ident))
            db.execute(psycopg.sql.SQL("DROP ROLE {}").format(ident))
