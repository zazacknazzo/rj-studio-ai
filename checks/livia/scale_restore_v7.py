"""Full application and database checks of a synthetic 100-business recovery."""

import json
import os
import secrets
import shutil
import time
from pathlib import Path

import pytest
from capacity_v7 import answer, incoming, register, work
from restore_company_v7 import cold as cold
from restore_company_v7 import fresh
from tribel_lab import Line, authority, offer, permit, switch

from rj_studio_ai.livia_pg import cluster
from rj_studio_ai.tribel import activation, archive, archive_data, provision, quarantine
from rj_studio_ai.tribel.storage import Storage
from rj_studio_ai.tribel.vault import Vault

pytestmark = pytest.mark.skipif(
    not all(
        os.environ.get(k) == "1"
        for k in ("LIVIA_PG_TEST", "LIVIA_WORKER_TEST", "LIVIA_CAPACITY_TEST", "LIVIA_RESTORE_TEST")
    )
    or os.getenv("LIVIA_COMPOSE") != "0"
    or not shutil.which("restic"),
    reason="disposable native capacity and recovery lab only",
)


def generate(tmp_path, count):
    store = provision.bootstrap(tmp_path / "original", slots=12, fresh=True)
    line = Line(store, mail_per_day=500)
    admin = line.web.admin()
    line.web.request("tribel/plan", admin, offer(cap_microbrl=100000))
    seats, _ = register(line, count, admin)
    with (
        authority(store.instance, limit=10_000_000) as service,
        activation.Run(store, service.runtime, client=line.client) as run,
        line.web.client,
        line.hooks,
        store.reuse(),
    ):
        for key in seats:
            run.beat()
            switch(line, line.users[key])
            permit(line, key, service)
            assert run.activate(key)
        result = work(line, seats, run, 8)
        assert result["outcomes"]["accepted"] == count
    return store, seats


def check_rows(store, seats):
    names = {cluster.credentials(*store.location(part))[0] for part in (*seats, "control")}
    assert len(names) == len(seats) + 1
    with cluster.owner() as db:
        quarantine.inventory(db, names)
    control = cluster.credentials(*store.location("control"))[0]
    with cluster.owner(control) as db:
        assert set(db.execute("SELECT id FROM tenants WHERE state='quarantine'").fetchall()) == {
            (k,) for k in seats
        }
        assert db.execute(
            "SELECT count(*) FROM channels WHERE state='paused' AND worker IS NULL"
        ).fetchone() == (len(seats),)
        assert db.execute("""SELECT (SELECT count(*) FROM dispatch_boot),
                           (SELECT count(*) FROM challenges),
                           (SELECT count(*) FROM sessions)""").fetchone() == (0, 0, 0)
    for key, (i, _) in seats.items():
        name = cluster.credentials(*store.location(key))[0]
        with cluster.owner(name) as db:
            assert db.execute(
                "SELECT count(*) FROM agenda_records WHERE kind='visits'"
            ).fetchone() == (1,)
            assert db.execute(
                """SELECT body,state FROM whatsapp_entries ORDER BY id"""
            ).fetchall() == [(incoming(f"Loja {i}"), "answered"), (answer(f"Loja {i}"), "accepted")]
            assert db.execute("SELECT state FROM whatsapp_jobs").fetchall() == [("sent",)]
            assert db.execute(
                "SELECT count(*) FROM whatsapp_attempts WHERE settled_at IS NOT NULL"
            ).fetchone() == (3,)
            assert db.execute("SELECT pending FROM whatsapp_threads").fetchall() == [(None,)]


def test_rebuild_every_database(tmp_path, cold):
    assert tmp_path / "source" == cluster.ROOT and Path(cluster.LOCAL["host"]).is_dir()
    count = int(os.getenv("TRIBEL_LAB_COUNT", "100"))
    assert 1 <= count <= 100
    store, seats = generate(tmp_path, count)
    spool = tmp_path / "spool"
    spool.mkdir(mode=0o700)
    phrase, escrow = tmp_path / "pass", tmp_path / "escrow"
    archive_data.write(phrase, secrets.token_hex(32).encode())
    archive_data.write(escrow, (store.root / "key").read_bytes())
    vault = Vault(repository=str(tmp_path / "repo"), password_file=str(phrase))
    vault._run("init", cwd=tmp_path)
    result = archive.backup(store, vault, spool)
    assert result["companies"] == count and not result["external"] and not list(spool.iterdir())
    print("Captured", count, result["seconds"], "seconds", flush=True)
    start = time.monotonic()
    dest = tmp_path / "recovery"
    target = tmp_path / "quarantine"
    cold()
    fresh(dest)
    cold(dest)
    proof = quarantine.restore(vault, result["snapshot"], escrow, spool, target)
    assert proof["quarantined"] and not proof["partial"] and not proof["external"]
    assert proof["companies"] == count and proof["coverage"] == result["coverage"]
    assert proof["seconds"] < 7200 and not list(spool.iterdir())
    assert archive.verify(escrow.read_bytes(), "restore", target / "proof.json") == proof
    # Restart before examining application data and the PG roles.
    cold(dest)
    restored = Storage(target, quarantine_key=escrow.read_bytes())
    assert not restored.available() and not (target / "key").exists()
    assert (target / "FREEZE").is_file() and (target / "QUARANTINE").is_file()
    check_rows(restored, seats)
    elapsed = round(time.monotonic() - start, 3)
    cold(tmp_path / "source")
    record = archive.record_drill(store, vault, target / "proof.json", spool)
    assert record["companies"] == count and not record["external"]
    with store.control() as db:
        assert (
            db.execute("SELECT health FROM heartbeat WHERE component='restore'").fetchone()[
                "health"
            ]
            == "degraded"
        )
    print(
        "RECOVERY",
        json.dumps(
            dict(
                companies=count,
                databases=count + 1,
                rows=proof["rows"],
                capture_seconds=result["seconds"],
                data_bytes=result["bytes"],
                added_bytes=result["added_bytes"],
                seconds=proof["seconds"],
                stop_create_restore_restart_verify=elapsed,
            )
        ),
        flush=True,
    )
