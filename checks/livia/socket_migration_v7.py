"""Exercise V2 on a cold copy and V7 on another PG17, using fictional records only."""

import os
import subprocess
import tempfile
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

import psycopg
import pytest
from migration_v7 import (
    fresh as fresh,
)
from migration_v7 import (
    mailbox as mailbox,
)
from migration_v7 import (
    offer as offer,
)
from migration_v7 import (
    salon as salon,
)
from migration_v7 import (
    sessions as sessions,
)
from migration_v7 import (
    source as source,
)
from migration_v7 import (
    use_numeric_business_account as use_numeric_business_account,
)
from tribel_lab import platform

from rj_studio_ai.livia_pg import cluster
from rj_studio_ai.tribel import legacy_source as legacy
from rj_studio_ai.tribel import maintenance, migration, source_files
from rj_studio_ai.tribel.archive_data import durable

pytestmark = pytest.mark.skipif(
    not all(
        os.getenv(k) == "1"
        for k in (
            "LIVIA_PG_TEST",
            "LIVIA_WORKER_TEST",
            "LIVIA_TEST_PG_NATIVE",
            "TRIBEL_LAB_COLD_COPY",
        )
    )
    or os.getenv("LIVIA_COMPOSE") != "0",
    reason="local isolated native PG17 only",
)


@contextmanager
def replica(folder, origin):
    from fixture_migration_v7 import closed

    closed(folder, origin)
    port = cluster.LOCAL["port"]
    auth = folder / "passfile"
    durable(
        auth,
        (
            f"127.0.0.1:{port}:replication:postgres:".encode()
            + (cluster.ROOT / "pg-owner").read_bytes().strip()
            + b"\n"
        ),
    )
    copy = folder / "copy"
    subprocess.run(
        [
            "pg_basebackup",
            "-h",
            "127.0.0.1",
            "-p",
            str(port),
            "-U",
            "postgres",
            "--no-password",
            "-D",
            copy,
            "--checkpoint=fast",
            "--wal-method=stream",
            "--manifest-checksums=SHA256",
        ],
        check=True,
        timeout=90,
        env=dict(PATH=os.environ["PATH"], PGPASSFILE=str(auth)),
    )
    subprocess.run(["pg_verifybackup", copy], check=True, timeout=60, stdout=subprocess.DEVNULL)
    with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
        root = Path(tmp).resolve()
        sockets = root / "db"
        sockets.mkdir(mode=0o700)
        hba = root / "reader"
        durable(hba, b"local sameuser all scram-sha-256\n")
        opts = f"-p 5432 -h '' -k {sockets} -c hba_file={hba} -c default_transaction_read_only=on"
        postgres = ["pg_ctl", "-D", copy]
        (copy / "backup_manifest").rename(folder / "backup_manifest")
        # The disposable base backup first becomes a completely stopped, recovered host.
        subprocess.run([*postgres, "-l", folder / "db.log", "-o", opts, "start", "-w"], check=True)
        subprocess.run([*postgres, "-m", "fast", "stop", "-w"], check=True)
        image = source_files.cold_digest(copy)
        subprocess.run([*postgres, "-l", folder / "db.log", "-o", opts, "start", "-w"], check=True)
        try:
            yield replace(origin, socket=sockets), image
        finally:
            subprocess.run([*postgres, "-m", "fast", "stop", "-w"], check=True)


@pytest.mark.parametrize("salon", ["internal"], indirect=True)
def test_import_via_an_independent_physical_copy(source, tmp_path, monkeypatch):
    with replica(tmp_path, source) as pair, platform(tmp_path, samples=False) as store:
        other, image = pair
        maintenance.freeze(store)
        from fixture_migration_v7 import include

        duplicate = tmp_path / "input"
        duplicate.mkdir(mode=0o700)
        include(duplicate, other)
        other = replace(other, config_path=duplicate / "linked.json")
        monkeypatch.setenv("TRIBEL_PACKAGED", "1")
        monkeypatch.delenv("TRIBEL_SOURCE_DIGEST", raising=False)
        with pytest.raises(ValueError), legacy.open_source(other):
            pytest.fail("A packaged import must have the checked image digest")
        monkeypatch.setenv("TRIBEL_SOURCE_DIGEST", image)
        with pytest.raises(ValueError), legacy.open_source(source):
            pytest.fail("Source socket was mandatory")
        for key in ("PGHOSTADDR", "PGSERVICE"):
            with monkeypatch.context() as context:
                context.setenv(key, "unwanted")
                with pytest.raises(ValueError):
                    legacy.endpoint(other.socket)
        with pytest.raises(ValueError):
            legacy.endpoint(tmp_path / "directory,host")
        with legacy.open_source(other) as snap:
            for db in (snap.access, snap.profile, snap.linked):
                assert db.info.host == str(other.socket)
                assert db.execute("SHOW default_transaction_read_only").fetchone() == ("on",)
                assert db.execute("SELECT inet_server_addr()").fetchone() == (None,)
            assert snap.linked.execute(
                "SELECT count(*) FROM agenda_records WHERE kind='visits'"
            ).fetchone() == (2,)
        mounted = legacy.Origin.read(
            duplicate / "origin", duplicate / "linked.json", socket=other.socket
        )
        first = migration.stage(store, mounted)
        assert first["counts"]["visits"] == 2 and first["counts"]["revocations"] == 1
        assert migration.stage(store, other) == first
        with monkeypatch.context() as context:
            context.setenv("TRIBEL_SOURCE_DIGEST", "a" * 64)
            with pytest.raises(ValueError):
                migration.stage(store, mounted)
        previous = mounted.config_path.read_bytes()
        mounted.config_path.write_bytes(previous + b" ")
        with pytest.raises(ValueError):
            migration.stage(store, mounted)
        mounted.config_path.write_bytes(previous)
        assert not store.available() and (other.access / "FREEZE").exists()
        # If a new source session appears, the import must not proceed.
        user, password = cluster.credentials(other.access, "control")
        with (
            psycopg.connect(
                host=str(other.socket), user=user, dbname=user, password=password, port=5432
            ),
            pytest.raises(ValueError),
        ):
            migration.stage(store, other)
        assert migration.stage(store, other) == first
