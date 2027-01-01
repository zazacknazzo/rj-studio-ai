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
    with pytest.raises(ValueError), archive.download(s.vault, result["snapshot"], s.escrow, s.repo):
        pytest.fail("É proibido extrair no próprio repositório")
    from rj_studio_ai.tribel import quarantine

    with pytest.raises(ValueError):
        quarantine.restore(s.vault, result["snapshot"], s.escrow, s.spool, s.repo / "restore")
    assert not (s.repo / "restore").exists()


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
    assert not (target / "key").exists()
    store = Storage(target, quarantine_key=s.escrow.read_bytes())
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
        # Same snapshot and config ID, but an entirely different custody location.
        replica = shutil.copytree(s.repo, s.tmp_path / "replica")
        other = Vault(repository=str(replica), password_file=str(s.phrase))
        with pytest.raises(ValueError):
            archive.record_drill(s.store, other, target / "proof.json", s.spool)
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
    with s.store.control() as db:
        observe.heartbeat(db, "backup", "ok", {})
    with pytest.raises(FileNotFoundError):
        archive.backup(s.store, s.vault, s.tmp_path / "missing")
    with s.store.control() as db:
        assert (
            db.execute("SELECT health FROM heartbeat WHERE component='backup'").fetchone()["health"]
            == "degraded"
        )
        assert db.execute(
            "SELECT 1 FROM incidents WHERE code='backup.failed' AND resolved_at IS NULL"
        ).fetchone()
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


def destination(s):
    snap = archive.backup(s.store, s.vault, s.spool)["snapshot"]
    dest = s.tmp_path / "destruction-test"
    fresh(dest)
    s.cold(dest)
    return snap


def test_failure_before_marker_has_no_login_or_proof(lab, monkeypatch):
    from rj_studio_ai.tribel import quarantine
    from rj_studio_ai.tribel.storage import Storage

    s = lab
    snap = destination(s)
    target = s.tmp_path / "partial"

    def cut(store, key):
        assert key == s.a
        raise InterruptedError

    monkeypatch.setattr(Storage, "marker", cut)
    with pytest.raises(InterruptedError):
        quarantine.restore(s.vault, snap, s.escrow, s.spool, target, tenant=s.a)
    name, _ = cluster.credentials(target / "companies" / s.a, "company")
    with cluster.owner(name) as db:
        assert db.execute(
            "SELECT rolcanlogin,rolpassword IS NULL FROM pg_authid WHERE rolname=%s", (name,)
        ).fetchone() == (False, True)
        assert db.execute(
            "SELECT count(*) FROM agenda_records WHERE kind='customers'"
        ).fetchone() == (2,)
    assert not (target / "proof.json").exists() and not (target / "key").exists()


def test_one_restore_exclusively_owns_an_entire_cluster(lab, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from contextlib import contextmanager
    from threading import Barrier

    from rj_studio_ai.tribel import quarantine

    s = lab
    snap = destination(s)
    original = archive.download
    barrier = Barrier(2)

    @contextmanager
    def simultaneous(*args, **kwargs):
        with original(*args, **kwargs) as download:
            barrier.wait(30)
            yield download

    monkeypatch.setattr(archive, "download", simultaneous)

    def attempt(i):
        target = s.tmp_path / f"isolated{i}"
        try:
            quarantine.restore(s.vault, snap, s.escrow, s.spool, target)
        except ValueError:
            assert not target.exists()
            return False
        return (target / "proof.json").is_file()

    with ThreadPoolExecutor(2) as pool:
        assert sum(pool.map(attempt, (0, 1))) == 1
    with cluster.owner() as db:
        assert db.execute(
            "SELECT count(*) FROM pg_database WHERE NOT datistemplate AND datname<>'postgres'"
        ).fetchone() == (3,)
    assert not list(s.spool.iterdir())


@pytest.mark.parametrize("failure", ["core", "trigger"])
def test_import_requires_the_core_revision_and_active_identity_guards(lab, monkeypatch, failure):
    from rj_studio_ai.tribel import quarantine

    s = lab
    snap = destination(s)
    original = archive_data.load

    def mismatch(cur, *args):
        original(cur, *args)
        if failure == "core":
            cur.execute("UPDATE livia_schema SET digest=repeat('a',64)")
        else:
            cur.execute("ALTER TABLE crm_contacts DISABLE TRIGGER tribel_contact_revision")

    monkeypatch.setattr(archive_data, "load", mismatch)
    target = s.tmp_path / "incompatible"
    with pytest.raises(ValueError):
        quarantine.restore(s.vault, snap, s.escrow, s.spool, target, tenant=s.a)
    assert not (target / "proof.json").exists() and not (target / "key").exists()


def test_jobs_attempts_and_unapproved_rehearsals_cannot_restart(lab):
    from rj_studio_ai.tribel import quarantine

    s = lab
    cfg = s.web.request("business", s.token)
    rehearsal = s.web.request(
        "simulation",
        s.token,
        dict(revision=cfg["revision"], operation=uuid4().hex, scenario="standard"),
    )
    assert rehearsal["canReview"]
    for i in (2, 3):
        s.line.emit(s.a, peer=f"+1555000300{i}")
    with s.store.company(s.a, write=True) as db:
        entries = db.execute(
            "SELECT id,thread,channel FROM whatsapp_entries ORDER BY id"
        ).fetchall()
        for (entry, tid, channel), state in zip(
            entries, ("working", "prepared", "submitting"), strict=True
        ):
            db.execute(
                """INSERT INTO whatsapp_jobs(id,thread,revision,channel,epoch,leader,state,token)
                         VALUES (%s,%s,1,%s,'old',%s,%s,'fixture')""",
                (state, tid, channel, entry, state),
            )
            db.execute(
                "UPDATE whatsapp_entries SET job=%s,state='working' WHERE id=%s", (state, entry)
            )
            if state != "working":
                row = db.execute(
                    """INSERT INTO whatsapp_entries(thread,channel,actor,identity,happened_at,
                        body,state,job) VALUES (%s,%s,'assistant',%s,now(),'Olá',%s,%s)
                        RETURNING id""",
                    (tid, channel, uuid4().hex, state, state),
                ).fetchone()[0]
                db.execute("UPDATE whatsapp_jobs SET prepared=%s WHERE id=%s", (row, state))
            if state in {"working", "submitting"}:
                kind = "send" if state == "submitting" else "model"
                db.execute(
                    """INSERT INTO whatsapp_attempts(id,job,kind,phase,wire,
                        participant,amount,period)
                         VALUES (%s,%s,%s,'fixture','evidence','peer',0,'2000-01')""",
                    (uuid4().hex, state, kind),
                )
    snap = destination(s)
    target = s.tmp_path / "jobs"
    quarantine.restore(s.vault, snap, s.escrow, s.spool, target, tenant=s.a)
    name, _ = cluster.credentials(target / "companies" / s.a, "company")
    with cluster.owner(name) as db:
        assert dict(db.execute("SELECT id,state FROM whatsapp_jobs").fetchall()) == {
            "working": "cancelled",
            "prepared": "cancelled",
            "submitting": "unknown",
        }
        assert db.execute(
            "SELECT count(*) FROM whatsapp_attempts WHERE settled_at IS NULL"
        ).fetchone() == (2,)
        assert db.execute(
            "SELECT DISTINCT state FROM whatsapp_entries ORDER BY state"
        ).fetchall() == [("held",), ("unknown",)]
        assert db.execute(
            "SELECT count(*) FROM whatsapp_reviews WHERE closed_at IS NULL"
        ).fetchone() == (3,)
        assert db.execute(
            """SELECT c.revision>r.revision,c.simulation_revision,
                    c.simulation_policy,c.reviewed_by,c.reviewed_at
                 FROM company_settings c,rehearsals r WHERE r.id=%s""",
            (rehearsal["id"],),
        ).fetchone() == (True, None, None, None, None)
    assert not s.line.sent


@pytest.mark.parametrize("fail_first", [True, False])
def test_exactly_one_in_flight_backup_can_publish_health(lab, monkeypatch, fail_first):
    import threading
    from concurrent.futures import ThreadPoolExecutor

    s = lab
    started = threading.Event()
    release = threading.Event()
    original = Vault.save
    attempts = []

    def intercept(self, *args):
        attempts.append(1)
        started.set()
        assert release.wait(10)
        if fail_first:
            raise OSError("Synthetic loss")
        return original(self, *args)

    with ThreadPoolExecutor(1) as pool, monkeypatch.context() as patch:
        patch.setattr(Vault, "save", intercept)
        job = pool.submit(archive.backup, s.store, s.vault, s.spool)
        try:
            assert started.wait(10)
            with pytest.raises(BlockingIOError):
                archive.backup(s.store, s.vault, s.spool)
        finally:
            release.set()
        assert attempts == [1]
        if fail_first:
            with pytest.raises(OSError):
                job.result(10)
        else:
            assert job.result(15)["companies"] == 2

    def failed():
        with s.store.control() as db:
            return db.execute("""SELECT count(*) n FROM incidents
                    WHERE code='backup.failed' AND resolved_at IS NULL""").fetchone()["n"]

    assert failed() == int(fail_first)
    if fail_first:
        archive.backup(s.store, s.vault, s.spool)
    else:
        with pytest.raises(FileNotFoundError):
            archive.backup(s.store, s.vault, s.tmp_path / "missing")
    assert failed() == int(not fail_first)


@pytest.mark.parametrize("one", [True, False])
def test_private_handover_without_vault_or_outbound_connection(lab, monkeypatch, one):
    import json

    from rj_studio_ai.tribel import command, handover

    s = lab
    v = s.tmp_path / "vault.json"
    archive_data.write(v, s.vault.model_dump_json().encode())
    choice = s.tmp_path / "choice.json"

    def invoke(*args):
        return command.execute(command.parser().parse_args([str(x) for x in args]))

    args = ("--root", s.store.root)
    params = ("--vault", v, "--spool", s.spool)
    report = invoke(*args, "backup", *params, "--out", choice)
    assert set(report) == {"companies", "external", "bytes", "added_bytes", "seconds"}
    assert not report["external"] and report["companies"] == 2
    with pytest.raises(ValueError):
        invoke(*args, "backup", *params, "--interval", "300")
    selected = json.loads(choice.read_bytes())
    if one:
        selected["tenant"] = s.a
        choice.write_text(json.dumps(selected))
    stage = s.tmp_path / "transfer"
    for prohibited, extra in [
        (s.store.root / "companies" / "exchange", ()),
        (s.tmp_path / "untouched", ("--root", s.tmp_path / "untouched")),
    ]:
        with pytest.raises(ValueError):
            invoke(
                *extra,
                "fetch",
                "--choice",
                choice,
                "--escrow",
                s.escrow,
                "--exchange",
                prohibited,
                "--vault",
                v,
            )
        assert not prohibited.exists()
    common = ("--choice", choice, "--escrow", s.escrow, "--exchange", stage)
    ready = invoke("fetch", *common, "--vault", v)
    assert ready == dict(databases=1 if one else 3, partial=one, prepared=True)
    with pytest.raises(ValueError):
        invoke("fetch", *common, "--vault", v)
    assert (stage / "restored" / s.b).exists() != one
    selection = handover.Selection(**selected)
    with pytest.raises(ValueError):
        handover.verify(stage, selection.model_copy(update={"snapshot": "a" * 64}), s.escrow)
    with pytest.raises(ValueError):
        handover.verify(stage, selection.model_copy(update={"tenant": s.b}), s.escrow)
    bad = s.tmp_path / "different"
    archive_data.write(bad, secrets.token_bytes(32))
    with pytest.raises(ValueError):
        handover.verify(stage, selection, bad)
    marker = stage / "ready.json"
    raw = marker.read_bytes()
    marker.write_bytes(raw.replace(b'"external":false', b'"external":true'))
    with pytest.raises(ValueError):
        handover.verify(stage, selection, s.escrow)
    marker.write_bytes(raw)
    source = cluster.ROOT
    second = s.tmp_path / "receiver"
    fresh(second)
    s.cold(second)
    target = s.tmp_path / "quarantine"
    sock = Path(cluster.LOCAL["host"]).resolve()

    def denied(*args, **kwargs):
        pytest.fail("A restauração não pode invocar o repositório nem executar um programa externo")

    with monkeypatch.context() as p:
        p.setattr(Vault, "_run", denied)
        p.setattr(subprocess, "run", denied)
        result = invoke(
            "restore",
            *common,
            "--target",
            target,
            "--socket",
            sock,
            "--port",
            cluster.LOCAL["port"],
        )
    assert result["quarantined"] and result["partial"] == one
    assert result["companies"] == (1 if one else 2)
    assert not (target / "key").exists()
    proof = target / "proof.json"
    assert archive.verify(s.escrow.read_bytes(), "restore", proof)["coverage"] == archive.coverage(
        s.store, [s.a] if one else [s.a, s.b]
    )
    s.cold(source)

    def record():
        return invoke(*args, "record-drill", *params, "--proof", proof)

    if one:
        with pytest.raises(ValueError):
            record()
    else:
        assert record()["companies"] == 2
    assert not s.line.sent


def test_rollback_requires_the_exact_cold_copy_a_single_destination_and_a_retired_origin(
    lab, monkeypatch
):
    """Local encrypted repository; only the external flag is simulated. No owner in the station."""
    from hashlib import sha256
    from types import SimpleNamespace

    from psycopg.errors import DivisionByZero
    from test_tribel_maintenance import advance
    from tribel_lab import Web

    from rj_studio_ai.tribel import command, handover, maintenance, reversal, station, transition
    from rj_studio_ai.tribel.storage import Storage, private

    s = lab
    original = s.store
    base = s.tmp_path
    source = cluster.ROOT
    simulated = SimpleNamespace(
        external=True,
        **{
            k: getattr(s.vault, k)
            for k in ("repository", "_run", "save", "download", "separate", "resolve")
        },
    )
    command_base = ("--root", original.root)
    vault_config = base / "vault.json"

    def invoke(*args):
        return command.execute(command.parser().parse_args([str(x) for x in args]))

    def offline(*args):
        with monkeypatch.context() as off:
            off.setattr(cluster, "ROOT", base / "none")
            return station.execute(station.options().parse_args([str(x) for x in args]))

    keys = base / "sealed"
    info = base / "plan"
    command.export(
        info,
        dict(
            installation=original.instance,
            endpoint="https://autoridade.invalid/v7",
            global_microbrl=800000,
        ),
    )
    assert offline("generate", "--plan", info, "--target", keys)["generated"]
    private_station = keys / "station"
    assert maintenance.freeze(original)["frozen"]
    transition.pin(original, private(keys / "server" / "transition.pub").decode())
    maintenance.thaw(original)
    before = archive.backup(original, simulated, s.spool)
    selection = handover.Selection(installation=original.instance, snapshot=before["snapshot"])
    exchange = base / "older"
    assert handover.fetch(simulated, selection, s.escrow, exchange)["prepared"]
    second = base / "restore-run"
    fresh(second)
    s.cold(second)
    socket = Path(cluster.LOCAL["host"]).resolve()
    port = cluster.LOCAL["port"]
    proof = base / "proof"
    assert handover.recover(selection, s.escrow, exchange, proof, socket=socket, port=port)[
        "quarantined"
    ]
    s.cold(source)
    assert (
        archive.record_drill(original, simulated, proof / "proof.json", s.spool)["companies"] == 2
    )
    with monkeypatch.context() as p:
        target_version = advance(p, fail=True)
    with monkeypatch.context() as p:
        p.setattr(Vault, "read", lambda path: simulated if path == vault_config else None)
        assert (
            invoke(
                *command_base,
                "freeze",
                "--target",
                target_version,
                "--vault",
                vault_config,
                "--spool",
                s.spool,
            )["companies"]
            == 2
        )
    ticket = original.root / "upgrade.json"
    with monkeypatch.context() as p:
        assert target_version == advance(p, fail=True)
        with pytest.raises(DivisionByZero):
            invoke(*command_base, "upgrade")
    with pytest.raises(ValueError):
        invoke(*command_base, "thaw")
    chosen = base / "choice"
    assert invoke(*command_base, "return-choice", "--out", chosen) == {"saved": True}
    exact = handover.Selection.model_validate_json(private(chosen))
    assert exact != selection and exact.tenant is None
    transferred = base / "newest"
    assert handover.fetch(simulated, exact, s.escrow, transferred) == dict(
        databases=3, partial=False, prepared=True
    )

    third = base / "third"
    fresh(third)
    s.cold(third)
    target = base / "previous-edition"
    recovery = ("--escrow", s.escrow, "--socket", socket, "--port", port, "--target", target)
    prepare = ("return-prepare", *recovery, "--ticket", ticket, "--exchange")
    with pytest.raises(ValueError):
        invoke(*prepare, exchange)
    assert not target.exists()
    assert invoke(*prepare, transferred) == dict(companies=2, quarantined=True)
    assert not (target / "key").exists()
    with cluster.owner() as db:
        assert not reversal.cluster_state(db)[1]
    request = target / "review.json"
    review = reversal.Review.model_validate_json(private(request))
    assert review.source == archive.schema_id() and review.failed == target_version
    assert review.companies == 2 and review.snapshot == exact.snapshot
    decision, form, evidence = base / "decision", base / "form", base / "evidence"
    archive_data.write(evidence, b"Inspecao de reserva simulada")
    acceptance = dict(
        **review.model_dump(), operation="retire", evidence=sha256(private(evidence)).hexdigest()
    )
    submit = (
        "sign-return",
        "--station",
        private_station,
        "--request",
        request,
        "--evidence",
        evidence,
        "--out",
        decision,
        "--form",
    )
    incorrect = base / "incorrect"
    command.export(incorrect, acceptance | dict(receiver="0" * 64))
    with pytest.raises(ValueError):
        offline(*submit, incorrect)
    command.export(form, acceptance)
    assert offline(*submit, form) == {"saved": True}
    admit = ("return-admit", *recovery, "--receipt")
    with pytest.raises((ValueError, KeyError)):
        invoke(*admit, decision)
    assert not (target / "key").exists()
    s.cold(source)
    receipt = base / "receipt"
    retirement = (*command_base, "return-retire", "--decision", decision, "--out")
    with pytest.raises(FileExistsError):
        invoke(*retirement, decision)
    assert not (original.root / "retired.json").exists()
    from datetime import datetime, timedelta

    class Late(datetime):
        @classmethod
        def now(cls, zone):
            return datetime.now(zone) + timedelta(minutes=11)

    with monkeypatch.context() as p:
        p.setattr(reversal, "datetime", Late)
        with pytest.raises(ValueError):
            invoke(*retirement, receipt)
    assert not receipt.exists() and not (original.root / "retired.json").exists()
    assert invoke(*retirement, receipt) == {"saved": True}
    retry = base / "retry"
    assert invoke(*retirement, retry) == {"saved": True} and private(retry) == private(receipt)
    another = review.model_copy(update={"receiver": "2" * 64})
    other_decision = reversal.approve(
        private(private_station / "migration.key"), another, another, private(evidence)
    )
    with pytest.raises(ValueError):
        reversal.retire(original, other_decision)
    with pytest.raises(ValueError):
        invoke(*command_base, "thaw")
    with pytest.raises(ValueError):
        reversal.selection(original)
    assert not original.available()
    # Even a missing barrier and ticket cannot make this discarded origin usable.
    (original.root / "FREEZE").rename(original.root / "frozen-evidence")
    ticket.rename(original.root / "maintenance-evidence")
    assert not Storage(original.root).available()

    s.cold(third)
    # Binding includes database contents and credentials, not just the folder name.
    company_name, _ = cluster.credentials(
        *Storage(target, quarantine_key=private(s.escrow)).location(s.a)
    )
    with cluster.owner(company_name) as db:
        db.execute("CREATE TABLE changed_after_review(id int)")
    with pytest.raises(ValueError):
        invoke(*admit, receipt)
    assert not (target / "return.json").exists()
    with cluster.owner(company_name) as db:
        db.execute("DROP TABLE changed_after_review")

    from psycopg import sql

    def change_access(grant, privilege, role=company_name):
        with cluster.owner(company_name) as db:
            action, to = ("GRANT", "TO") if grant else ("REVOKE", "FROM")
            db.execute(
                sql.SQL("{} {} {} {}").format(
                    sql.SQL(action), privilege, sql.SQL(to), sql.Identifier(role)
                )
            )

    foreign, _ = cluster.credentials(
        *Storage(target, quarantine_key=private(s.escrow)).location(s.b)
    )
    update = sql.SQL("UPDATE ON company_events")
    for privilege, role in [
        (sql.SQL("CONNECT ON DATABASE {}").format(sql.Identifier(company_name)), foreign),
        (update, company_name),
        (sql.SQL("UPDATE (event) ON company_events"), company_name),
        (sql.SQL("CREATE ON SCHEMA public"), company_name),
    ]:
        change_access(True, privilege, role)
        with pytest.raises(ValueError):
            invoke(*admit, receipt)
        assert not (target / "return.json").exists()
        with cluster.owner() as db:
            assert not db.execute(
                """SELECT 1 FROM pg_roles WHERE left(rolname,3)='lv_' AND rolcanlogin"""
            ).fetchone()
        change_access(False, privilege, role)

    def failed(path, value):
        if path.name == "key":
            raise InterruptedError
        return archive_data.durable(path, value)

    with monkeypatch.context() as p:
        p.setattr(reversal, "durable", failed)
        with pytest.raises(InterruptedError):
            invoke(*admit, receipt)
    assert not (target / "key").exists() and (target / "QUARANTINE").exists()
    with cluster.owner() as db:
        assert reversal.cluster_state(db)[1]
    # Access can also drift during an interrupted activation.
    change_access(True, update)
    with pytest.raises(ValueError):
        invoke(*admit, receipt)
    assert not (target / "key").exists()
    change_access(False, update)

    def lost(_):
        raise InterruptedError

    with monkeypatch.context() as p:
        p.setattr(maintenance, "sync", lost)
        with pytest.raises(InterruptedError):
            invoke(*admit, receipt)
    receiver = Storage(target)
    assert not receiver.available() and not (target / "QUARANTINE").exists()
    with pytest.raises(ValueError):
        maintenance.thaw(receiver)

    # Fresh CLI processes, no in-memory cluster.LOCAL or configured TCP listener.
    import json
    import sys

    app = base / "independent"
    pkg = Path(cluster.__file__).resolve().parents[1]
    shutil.copytree(pkg, app / "src" / pkg.name, ignore=shutil.ignore_patterns("__pycache__"))
    (app / ".local").mkdir(mode=0o700)
    shutil.copy2(third / "pg-owner", app / ".local" / "pg-owner")

    def isolated_cli(*args):
        result = subprocess.run(
            [sys.executable, "-m", "rj_studio_ai.tribel", *map(str, args)],
            env={
                "PATH": os.environ["PATH"],
                "PYTHONPATH": str(app / "src"),
                "HOME": str(base),
                "LIVIA_COMPOSE": "0",
                "TRIBEL_PACKAGED": "1",
                "PYTHONDONTWRITEBYTECODE": "1",
            },
            cwd=app,
            capture_output=True,
            timeout=30,
        )
        assert result.returncode == 0, (result.returncode, result.stderr[-180:])
        return json.loads(result.stdout)

    assert isolated_cli(*admit, receipt) == dict(frozen=True, companies=2, traffic=False)
    assert not receiver.available()
    open_args = ("return-thaw", *recovery, "--receipt", receipt)
    change_access(True, update)
    with pytest.raises(ValueError):
        invoke(*open_args)
    change_access(False, update)
    with monkeypatch.context() as p:
        p.setattr(maintenance, "sync", lost)
        with pytest.raises(InterruptedError):
            invoke(*open_args)
    assert not (target / "FREEZE").exists() and not receiver.available()
    assert isolated_cli(*open_args) == dict(frozen=False, companies=2, traffic=False)
    returned = target / "returned.json"
    issued = returned.stat().st_ino
    assert isolated_cli(*open_args) == dict(frozen=False, companies=2, traffic=False)
    assert returned.stat().st_ino == issued and receiver.available()
    archive_data.durable(target / "FREEZE", b"maintenance\n")
    with pytest.raises(ValueError):
        invoke(*open_args)
    assert not receiver.available()
    (target / "FREEZE").unlink()
    assert receiver.available()
    with pytest.raises(ValueError):
        invoke(*admit, receipt)
    with pytest.raises(FileNotFoundError):
        reversal.selection(receiver)
    with receiver.control() as db:
        assert not db.execute("SELECT 1 FROM sessions").fetchone()
        assert not db.execute(
            "SELECT 1 FROM channels WHERE state IN ('requested','active')"
        ).fetchone()
        assert not db.execute("SELECT 1 FROM heartbeat").fetchone()
    for key, count in ((s.a, 1), (s.b, 0)):
        with receiver.company(key) as db:
            assert db.execute(
                "SELECT COUNT(*) FROM agenda_records WHERE kind='visits'"
            ).fetchone() == (count,)
            assert db.execute("SELECT COUNT(*) FROM whatsapp_entries").fetchone() == (1,)
            assert not db.execute(
                "SELECT 1 FROM whatsapp_threads WHERE last_inbound IS NOT NULL"
            ).fetchone()
    web = Web(receiver)
    web.request("channel", s.token, status=401)
    # Captured anti-abuse windows survive the return. Model the cooldown in this lab.
    with receiver.control() as db:
        assert db.execute("UPDATE rate_windows SET expires_at=now()-interval '1 second'").rowcount
    session = web.enter(web.login("equipe1@loja.test"), s.a)
    assert web.request("channel", session)["state"] == "verified"
    assert not s.line.sent


def test_hidden_postgres_vacuum_does_not_hide_a_real_extra_connection(tmp_path, cold):
    """A fresh local cluster actually runs a worker while the application role observes it."""
    import time

    import psycopg

    root = tmp_path / "isolated-vacuum"
    fresh(root)
    with (root / "db" / "postgresql.conf").open("a") as local:
        local.write(
            "\nautovacuum_naptime=1\nautovacuum_vacuum_cost_delay=20\nautovacuum_vacuum_cost_limit=1\n"
        )
    cold(root)
    assert root == cluster.ROOT and Path(cluster.LOCAL["host"]).is_absolute()

    def setup(db):
        db.execute("""CREATE TABLE sample(i int, label text) WITH (
            autovacuum_vacuum_threshold=1,autovacuum_vacuum_scale_factor=0,
            autovacuum_vacuum_insert_threshold=-1)""")
        db.execute("INSERT INTO sample SELECT n,repeat('x',200) FROM generate_series(1,30000) a(n)")

    dsn = cluster.provision_db(tmp_path / "reader", "control", setup)
    with psycopg.connect(dsn, autocommit=True) as reader, cluster.owner() as inspector:
        inspector.execute("SET default_transaction_read_only=on")
        reader.execute("DELETE FROM sample")
        reader.execute("SELECT pg_stat_force_next_flush()")
        until = time.monotonic() + 25
        while time.monotonic() < until:
            row = inspector.execute(
                """SELECT a.pid FROM pg_stat_activity a
               JOIN pg_stat_progress_vacuum v USING(pid)
               WHERE a.datname=%s AND a.backend_type='autovacuum worker'""",
                (reader.info.dbname,),
            ).fetchone()
            if row:
                break
            time.sleep(0.05)
        else:
            pytest.fail("O agrupamento descartável não executou a manutenção programada")
        assert reader.execute(
            "SELECT backend_type,usesysid FROM pg_stat_activity WHERE pid=%s", row
        ).fetchone() == (None, None)
        archive_data.idle(reader)
        archive_data.idle(reader, inspector=inspector)
        with cluster.owner(reader.info.dbname):
            for via in (None, inspector):
                with pytest.raises(ValueError):
                    archive_data.idle(reader, inspector=via)
        for via in (None, inspector):
            archive_data.idle(reader, wait=True, inspector=via)
