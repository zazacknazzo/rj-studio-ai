"""Independent scratch clusters, local Restic and synthetic contact data only."""

import os
import secrets
import shutil
import subprocess
from pathlib import Path
from uuid import uuid4

import pytest
from test_pg_pilot_restore import cold as cold
from tribel_lab import Line, profile, staff, visit

from rj_studio_ai.livia_pg import cluster
from rj_studio_ai.tribel import archive, archive_data, provision
from rj_studio_ai.tribel.vault import Vault

pytestmark = pytest.mark.skipif(
    os.environ.get("LIVIA_PG_TEST") != "1"
    or os.environ.get("LIVIA_RESTORE_TEST") != "1"
    or os.getenv("LIVIA_COMPOSE") != "0"
    or not shutil.which("restic"),
    reason="PostgreSQL and Restic lab only",
)


def fresh(root):
    root.mkdir(mode=0o700)
    password = root / "pg-owner"
    archive_data.write(password, secrets.token_hex(32).encode())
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


@pytest.fixture
def lab(tmp_path, cold):
    from types import SimpleNamespace

    assert tmp_path / "source" == cluster.ROOT and Path(cluster.LOCAL["host"]).is_dir()
    store = provision.bootstrap(tmp_path / "platform")
    spool = tmp_path / "spool"
    spool.mkdir(mode=0o700)
    phrase = tmp_path / "pass"
    archive_data.write(phrase, secrets.token_hex(32).encode())
    escrow = tmp_path / "custody"
    archive_data.write(escrow, (store.root / "key").read_bytes())
    repo = tmp_path / "repo"
    vault = Vault(repository=str(repo), password_file=str(phrase))
    vault._run("init", cwd=tmp_path)
    line = Line(store)
    web = line.web
    a, token = line.setup()
    b, _ = line.setup(2)
    profile(web, token)
    pro = staff(web, token)
    web.request("agenda", token, visit(token, web, pro))
    web.request(
        "contacts",
        token,
        dict(op="customer", key=uuid4().hex, name="Outra Pessoa", phone="11000000001"),
    )
    line.emit(a, text="PalavraAmostraPrivadaA")
    line.emit(b, text="PalavraAmostraPrivadaB")
    return SimpleNamespace(**locals())


def test_local_capture_and_bounded_restore(lab):
    s = lab
    result = archive.backup(s.store, s.vault, s.spool)
    assert result["companies"] == 2 and result["added_bytes"] > 0
    assert not list(s.spool.iterdir())
    assert not result["external"]
    for file in s.repo.rglob("*"):
        if file.is_file():
            data = file.read_bytes()
            assert b"PalavraAmostraPrivada" not in data and s.escrow.read_bytes() not in data
    with s.store.control() as db:
        assert (
            db.execute("SELECT health FROM heartbeat WHERE component='backup'").fetchone()["health"]
            != "ok"
        )
    with archive.download(s.vault, result["snapshot"], s.escrow, s.spool, tenant=s.a) as (
        folder,
        key,
        idx,
        plan,
    ):
        assert (
            set(plan) == {s.a} and not (folder / s.b).exists() and not (folder / "control").exists()
        )
        assert plan[s.a]["tables"]["whatsapp_entries"]["rows"] == 1
        data = folder / s.a / "data" / "whatsapp_entries.copy"
        assert b"PalavraAmostraPrivadaA" in data.read_bytes()
        data.write_bytes(data.read_bytes().replace(b"PrivadaA", b"PrivadaB"))
        with pytest.raises(ValueError):
            archive.inspect(folder, key, s.a)
    assert not list(s.spool.iterdir())
    assert not s.line.sent


@pytest.mark.parametrize("one", [True, False])
def test_restore_in_quarantine_proves_contents_and_inhibits_replay(lab, one):
    from fastapi import HTTPException

    from rj_studio_ai.tribel import quarantine
    from rj_studio_ai.tribel.storage import Storage

    s = lab
    with s.store.control() as db:
        db.execute(
            """UPDATE channels SET state='active',worker='old',epoch=id,
                  activated_at=now(),expires_at=now()+interval '1 hour',
                  tenant_revision=1,policy='fixture',config_revision=1 WHERE tenant=%s""",
            (s.a,),
        )
    with s.store.company(s.a, write=True) as db:
        db.execute("""UPDATE whatsapp_entries SET state='queued'""")
        db.execute("""INSERT INTO whatsapp_entries(thread,channel,actor,identity,
                 happened_at,body,state) SELECT id,channel,'team','pending',now(),
                  'Linha um'||chr(10)||'Linha dois','submitting' FROM whatsapp_threads""")
        db.execute("""UPDATE whatsapp_threads SET pending='{"synthetic":true}'::jsonb""")
    result = archive.backup(s.store, s.vault, s.spool)
    snap = result["snapshot"]
    s.line.emit(s.a, text="Evento posterior")
    s.web.request(
        "contacts",
        s.token,
        dict(op="customer", key=uuid4().hex, name="Registro Posterior", phone="11000000003"),
    )
    source = s.tmp_path / "source"
    dest = s.tmp_path / "dest"
    target = s.tmp_path / "quarantine"
    with pytest.raises(ValueError):
        quarantine.restore(s.vault, snap, s.escrow, s.spool, target)
    assert not target.exists()
    fresh(dest)
    s.cold(dest)
    proof = quarantine.restore(
        s.vault, snap, s.escrow, s.spool, target, tenant=s.a if one else None
    )
    assert proof["quarantined"] and proof["partial"] == one
    assert proof["companies"] == (1 if one else 2)
    assert archive.verify(s.escrow.read_bytes(), "restore", target / "proof.json") == proof
    assert not list(s.spool.iterdir())
    store = Storage(target)
    assert not store.available()
    assert (target / "FREEZE").is_file() and (target / "QUARANTINE").is_file()
    (target / "FREEZE").unlink()
    assert not store.available()
    with pytest.raises(HTTPException), store.company(s.a):
        pytest.fail("runtime must not open quarantine")
    company = cluster.credentials(*store.location(s.a))[0]
    with cluster.owner(company) as db:
        assert db.execute("SELECT count(*) FROM agenda_records WHERE kind='visits'").fetchone() == (
            1,
        )
        assert db.execute(
            "SELECT count(*) FROM agenda_records WHERE kind='customers'"
        ).fetchone() == (2,)
        assert db.execute("SELECT body,state FROM whatsapp_entries ORDER BY id").fetchall() == [
            ("PalavraAmostraPrivadaA", "held"),
            ("Linha um\nLinha dois", "unknown"),
        ]
        assert db.execute("SELECT pending FROM whatsapp_threads").fetchall() == [(None,)]
        assert db.execute(
            "SELECT rolcanlogin FROM pg_roles WHERE rolname=%s", (company,)
        ).fetchone() == (False,)
    if one:
        assert not (target / "db-control").exists() and not store.location(s.b)[0].exists()
    else:
        control = cluster.credentials(*store.location("control"))[0]
        with cluster.owner(control) as db:
            assert db.execute("SELECT DISTINCT state FROM tenants").fetchall() == [("quarantine",)]
            assert db.execute("SELECT DISTINCT state FROM channels").fetchall() == [("paused",)]
            assert db.execute("SELECT count(*) FROM sessions").fetchone() == (0,)
            assert db.execute("SELECT count(*) FROM revocations").fetchone() == (1,)
    with pytest.raises(ValueError):
        quarantine.restore(s.vault, snap, s.escrow, s.spool, target)
    s.cold(source)
    if one:
        with pytest.raises(ValueError):
            archive.record_drill(s.store, s.vault, target / "proof.json", s.spool)
    else:
        record = archive.record_drill(s.store, s.vault, target / "proof.json", s.spool)
        assert record["companies"] == 2 and not record["external"]
        with s.store.control() as db:
            assert (
                db.execute("SELECT health FROM heartbeat WHERE component='restore'").fetchone()[
                    "health"
                ]
                == "degraded"
            )
    assert len(s.web.request("agenda", s.token)["customers"]) == 3
    with s.store.company(s.a) as db:
        assert db.execute("SELECT count(*) FROM whatsapp_entries").fetchone() == (3,)
    assert not s.line.sent
    print(
        "Restored", proof["companies"], "companies", proof["rows"], "rows in", proof["seconds"], "s"
    )


def test_fail_closed_if_missing_company_or_wrong_custody(lab):
    from rj_studio_ai.tribel import observe

    s = lab
    folder = s.store.location(s.a)[0]
    folder.rename(folder.parent / "offline")
    with pytest.raises(ValueError):
        archive.backup(s.store, s.vault, s.spool)
    assert not list(s.spool.iterdir())
    with s.store.control() as db:
        assert (
            db.execute("""SELECT count(*) n FROM incidents WHERE
           code='backup.failed' AND resolved_at IS NULL""").fetchone()["n"]
            == 1
        )
    (folder.parent / "offline").rename(folder)
    snap = archive.backup(s.store, s.vault, s.spool)["snapshot"]
    assert not observe.monitor(s.store)
    with s.store.control() as db:
        open_codes = {
            x["code"] for x in db.execute("SELECT code FROM incidents WHERE resolved_at IS NULL")
        }
        assert {
            "backup.unproven",
            "restore.unproven",
        } <= open_codes and "backup.failed" not in open_codes
    other = s.tmp_path / "other"
    archive_data.write(other, secrets.token_bytes(32))
    with pytest.raises(ValueError), archive.download(s.vault, snap, other, s.spool):
        pytest.fail("Unrelated installation key accepted")
    with pytest.raises(ValueError), archive.download(s.vault, "latest", s.escrow, s.spool):
        pytest.fail("Only an immutable snapshot reference is admissible")
    with (
        pytest.raises(ValueError),
        archive.download(s.vault, snap, s.escrow, s.spool, tenant="../control"),
    ):
        pytest.fail("Invalid tenant path")
    assert not list(s.spool.iterdir())
    assert not s.line.sent
