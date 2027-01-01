"""A separate, socket-only PostgreSQL 17 cluster, local Restic and fake providers.

Run explicitly with LIVIA_PG_TEST=1 LIVIA_WORKER_TEST=1 LIVIA_RESTORE_TEST=1.
No DSN, real account, S3 endpoint or network credential is accepted.
"""

import json
import os
import secrets
import shutil
import subprocess
import tempfile
from pathlib import Path
from time import monotonic

import pytest
from test_agenda_pg import get, item, post
from test_luna87_channel import book
from test_luna87_channel import offer as offer
from test_luna87_channel import pytestmark as marks
from test_luna87_channel import salon as salon
from test_luna87_channel import sessions as sessions
from test_pg_pilot_restore import cold as cold
from test_pg_pilot_restore import hashes

from rj_studio_ai.livia_pg import cluster, recovery
from rj_studio_ai.livia_pg.ycloud import seal_query

pytestmark = [
    *marks,
    pytest.mark.skipif(os.getenv("LIVIA_RESTORE_TEST") != "1", reason="local lab only"),
]


def run(*args, env, cwd=None, fails=False):
    process = subprocess.run(
        args,
        cwd=cwd,
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=120,
        text=True,
    )
    if fails:
        assert process.returncode != 0
    elif process.returncode != 0:
        # Commands and diagnostic output here reference synthetic tests only.
        pytest.fail(f"{args[0]} failed ({process.returncode}): {process.stderr[:300]}")
    return process.stdout


def proof(names):
    result = []
    for name in names:
        with cluster.owner(name) as db:
            rows = db.execute(seal_query(db)).fetchall()
            result.append({table: (count, bytes(digest)) for table, count, digest in rows})
    return result


def test_physical_recovery_into_empty_quarantine(
    cold, salon, sessions, offer, tmp_path, monkeypatch
):
    assert book(salon, offer)["completed"] == "book"
    assert len(salon.sent) == 2
    assert len(get(sessions[0])["visits"]) == 2
    source = cluster.ROOT
    assert source == tmp_path / "source"
    assert Path(cluster.LOCAL["host"]).is_dir()
    key = salon.state.store.pg.desk.company_key
    names = [
        cluster.credentials(tmp_path / "accounts", "control")[0],
        cluster.credentials(tmp_path / "accounts", key)[0],
        cluster.credentials(tmp_path / "channels" / key, "channel")[0],
    ]
    names = tuple(names)
    expected = proof(names)
    assert expected[0]["accounts"][0] >= 3
    assert expected[2]["agenda_records"][0] >= 2
    assert expected[2]["agenda_receipts"][0] >= 1
    assert expected[2]["outbound_deliveries"][0] == 2
    assert not salon.state.journal.paused
    with tempfile.TemporaryDirectory(dir=tmp_path) as temporary:
        lab = Path(temporary)
        env = dict(PATH=os.environ["PATH"], HOME=str(lab), TMPDIR=str(lab), LC_ALL="C")
        password = lab / "password"
        password.write_text(secrets.token_hex(32))
        password.chmod(0o600)
        repository = lab / "vault"
        vault = dict(env, RESTIC_REPOSITORY=str(repository), RESTIC_PASSWORD_FILE=str(password))
        run("restic", "init", env=vault)
        stage = lab / "stage"
        stage.mkdir(mode=0o700)
        taken = monotonic()
        for directory in ["accounts", "channels"]:
            shutil.copytree(
                tmp_path / directory, stage / directory, ignore=shutil.ignore_patterns("admin.txt")
            )
        shutil.copy2(source / "pg-owner", stage / "pg-owner")
        run(
            "pg_basebackup",
            "--no-password",
            "--checkpoint=fast",
            "--wal-method=stream",
            "--manifest-checksums=SHA256",
            "--pgdata",
            stage / "db",
            env=dict(
                env,
                PGHOST=cluster.LOCAL["host"],
                PGPORT=str(cluster.LOCAL["port"]),
                PGUSER="postgres",
                PGPASSWORD=(source / "pg-owner").read_text().strip(),
            ),
        )
        run("pg_verifybackup", "--quiet", stage / "db", env=env)
        assert expected == proof(names)
        files = hashes(stage)
        assert recovery.installation_matches(salon.state.store)
        assert salon.proof.is_file() and salon.proof.name not in {f.name for f in files}
        with monkeypatch.context() as guard:
            guard.setattr(recovery, "Path", lambda _: stage / "approvals")
            assert not recovery.installation_matches(salon.state.store)
        result = run("restic", "backup", "--json", "--tag", "synthetic", ".", env=vault, cwd=stage)
        (summary,) = [
            event
            for event in map(json.loads, result.splitlines())
            if event["message_type"] == "summary"
        ]
        ref = summary["snapshot_id"]
        copied = monotonic()
        (snapshot,) = json.loads(run("restic", "snapshots", "--json", ref, env=vault))
        assert snapshot["id"].startswith(ref) and snapshot["tags"] == ["synthetic"]
        run("restic", "check", "--read-data", env=vault)
        bad_key = lab / "wrong"
        bad_key.write_text(secrets.token_hex(36))
        bad_key.chmod(0o600)
        run("restic", "snapshots", env=dict(vault, RESTIC_PASSWORD_FILE=str(bad_key)), fails=True)
        # A later booking on the original must survive the recovery drill.
        staff = get(sessions[0])["staff"][0]["id"]
        post(
            sessions[0],
            "visit",
            day=offer["day"],
            customer=dict(name="Mia Reis", phone="11000000045"),
            items=[item(staff, 1020, "s81")],
        )
        assert len(get(sessions[0])["visits"]) == 3
        assert salon.ops.post("/ops/pause").status_code == 200
        salon.close()
        later = proof(names)
        assert later[2]["agenda_records"][0] > expected[2]["agenda_records"][0]
        sent = len(salon.sent)
        cold()
        try:
            recovering = monotonic()
            target = lab / "quarantine"
            assert not target.exists()
            run("restic", "restore", snapshot["id"], "--verify", "--target", target, env=vault)
            assert hashes(target) == files
            assert not (target / "approvals").exists()
            assert not (target / "proof").exists()
            assert (target / "channels" / key / "channel.json").is_file()
            (target / "RESTORED").touch()
            (target / "accounts" / "FREEZE").touch()
            run("pg_verifybackup", "--quiet", target / "db", env=env)
            cold(target)
            assert proof(names) == expected
            assert len(salon.sent) == sent
            measured = monotonic()
        finally:
            cold(source)
        assert proof(names) == later
        assert len(salon.sent) == sent
        print(
            json.dumps(
                dict(
                    backup_seconds=round(copied - taken, 2),
                    restore_seconds=round(measured - recovering, 2),
                    age_at_restore_seconds=round(measured - taken, 2),
                    bytes=summary["total_bytes_processed"],
                    packed_bytes=summary.get("data_added_packed"),
                    verified_databases=len(names),
                    outbound_during_recovery=len(salon.sent) - sent,
                )
            )
        )
