"""Cold copy of a brand new socket-only cluster and company files. No Docker."""

import hashlib
import secrets
import shutil
import subprocess
from tempfile import TemporaryDirectory
from time import monotonic

import pytest
from test_pg_pilot import A, B, drain, post, pytestmark
from test_pg_pilot import salon as salon

pytestmark = pytestmark


@pytest.fixture
def cold(tmp_path, monkeypatch):
    from rj_studio_ai.livia_pg import cluster

    if not all(shutil.which(cmd) for cmd in ("initdb", "pg_ctl")):
        pytest.skip("Requires disposable PostgreSQL binaries")
    with TemporaryDirectory(dir="/tmp") as sock:
        root = tmp_path / "source"
        root.mkdir(mode=0o700)
        password = root / "pg-owner"
        password.write_text(secrets.token_hex(32))
        password.chmod(0o600)
        subprocess.run(
            [
                "initdb",
                "-D",
                root / "db",
                "--locale=C",
                "-E",
                "UTF8",
                "-U",
                "postgres",
                "-A",
                "scram-sha-256",
                "--pwfile",
                password,
            ],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        monkeypatch.setattr(cluster, "ROOT", root)
        monkeypatch.setattr(cluster, "LOCAL", dict(host=sock, port=59477, connect_timeout=3))
        active = []

        def switch(target=None):
            if active:
                subprocess.run(
                    ["pg_ctl", "-D", active[0] / "db", "-m", "fast", "stop", "-w"],
                    check=True,
                    stdout=subprocess.DEVNULL,
                )
                active.clear()
            if target:
                subprocess.run(
                    [
                        "pg_ctl",
                        "-D",
                        target / "db",
                        "-l",
                        tmp_path / "pg.log",
                        "-o",
                        f"-p 59477 -h '' -k {sock}",
                        "start",
                        "-w",
                    ],
                    check=True,
                    stdout=subprocess.DEVNULL,
                )
                active.append(target)
                monkeypatch.setattr(cluster, "ROOT", target)

        try:
            switch(root)
            yield switch
        finally:
            switch()


def hashes(root):
    return {
        f.relative_to(root): hashlib.sha256(f.read_bytes()).digest()
        for f in root.rglob("*")
        if f.is_file()
    }


def test_cold_reversal(cold, salon, tmp_path):
    from rj_studio_ai.livia_pg import cluster
    from rj_studio_ai.livia_pg.ycloud import seal_query

    lab = salon
    assert post(lab, A, "a", "Quanto custa o corte?") == 204
    drain(lab, 1)
    assert post(lab, B, "b", "Posso falar com alguém?") == 204
    assert post(lab, B, "phone", "Atendendo.", "smb.message.echoes") == 204
    assert lab.ops.post("/ops/pause").status_code == 200
    j = lab.state.journal
    assert j.paused and j.monthly_budget_status()["reserved_microbrl"] > 0
    name = lab.state.store.pg.db.info.dbname

    def evidence():
        with cluster.owner(name) as db:
            return db.execute(seal_query(db)).fetchall()

    expected = evidence()
    lab.close()
    root = cluster.ROOT
    cold()
    try:
        start = monotonic()
        backup = tmp_path / "backup"
        restored = tmp_path / "restored"
        for folder in ("accounts", "channels"):
            shutil.copytree(tmp_path / folder, root / folder)
        shutil.copytree(root, backup)
        assert hashes(backup) == hashes(root)
        copied = monotonic()
        shutil.copytree(backup, restored)
        assert hashes(restored) == hashes(backup)
        cold(restored)
        assert evidence() == expected
        with cluster.owner(name) as db:
            assert db.execute(
                "SELECT count(*) FROM outbound_deliveries WHERE state='accepted'"
            ).fetchone() == (1,)
            assert (
                db.execute(
                    "SELECT count(*) FROM conversation_automation_controls WHERE paused=1"
                ).fetchone()[0]
                >= 1
            )
        print("cold copy+verify", copied - start, "restore+verify", monotonic() - copied)
    finally:
        cold(root)
    assert evidence() == expected
