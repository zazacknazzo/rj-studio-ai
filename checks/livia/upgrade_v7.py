"""Real schema transition from a pinned V7 tree. Cold PG17 and a private synthetic Restic repo."""

import hashlib
import json
import os
import secrets
import shutil
import subprocess
import sys
import tarfile
from functools import partial
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from nacl.signing import SigningKey
from restore_company_v7 import fresh
from restore_company_v7 import lab as lab
from restore_company_v7 import pytestmark as restore_only
from test_pg_pilot_restore import cold as cold
from tribel_lab import Web

from rj_studio_ai.tribel import (
    archive,
    archive_data,
    command,
    handover,
    maintenance,
    observe,
    provision,
    transition,
)
from rj_studio_ai.tribel.storage import CONTROL, Storage, private, stamp

PRIOR = {
    15: "9c5724cfc6015369b5f4ec19bf54d74ede545788",
    19: "457d03e6a8f3a9bcc6a3b32da8d891f2dd606c64",
}
CURRENT_COMPANY = 20
pytestmark = [
    restore_only,
    pytest.mark.skipif(os.getenv("TRIBEL_LAB_UPGRADE") != "1", reason="release lab only"),
]


def repaired_rows(db, prior, *, old):
    """Validate the existing stop from 015 or the newly discovered request in 019."""
    [(thread,)] = db.execute("SELECT to_jsonb(t) FROM whatsapp_threads t").fetchall()
    [(review,)] = db.execute("SELECT to_jsonb(r) FROM whatsapp_reviews r").fetchall()
    stops = db.execute("SELECT to_jsonb(s) FROM whatsapp_stops s").fetchall()
    assert review["thread"] == thread["id"]
    if prior == 19 and old:
        assert not stops
        assert [
            r[0]
            for r in db.execute("SELECT body FROM whatsapp_entries WHERE actor='peer' ORDER BY id")
        ][-2:] == ["Não quero mais", "receber mensagens."]
        stopped_at = None
    else:
        [(stop,)] = stops
        assert stop["participant"] == thread["participant"] and not stop["witnessed"]
        stopped_at = stop["stopped_at"]
        assert stopped_at and (old or stopped_at == thread["stopped_at"])
    assert db.execute("SELECT count(*) FROM whatsapp_receipts").fetchone() == (1,)
    if old:
        assert thread["mode"] == "human" and thread["stopped_at"] is None and thread["pending"]
        assert not review["closed_at"] and not review["closed_by"]
        thread.update(
            mode="stopped",
            reason="stop",
            revision=thread["revision"] + 1,
            stopped_at=stopped_at,
            pending=None,
        )
        review.update(closed_by="contact.stop")
    else:
        assert db.execute("""SELECT t.updated_at >= t.stopped_at AND r.closed_at >= t.updated_at
                  AND r.closed_at <= clock_timestamp() FROM whatsapp_threads t
                  JOIN whatsapp_reviews r ON t.id = r.thread""").fetchone() == (True,)
    # Both wall-clock values are compared byte-for-byte across retries below.
    del thread["updated_at"], review["closed_at"]
    if prior == 19:
        del thread["stopped_at"]
    return thread, review


def companies(store, directory, prior):
    """Compare every exported tenant table and sequence before any user signs back in."""
    directory.mkdir(mode=0o700)
    with store.control(snapshot=True) as db:
        ids = [row["id"] for row in db.execute("SELECT id FROM tenants ORDER BY id")]
    assert len(ids) == 2
    proof = {}
    for tenant in ids:
        with store.company(tenant) as db:
            data = archive_data.capture(db, tenant, directory / tenant)
            # An upgrade must append the exact expected installation stamps.
            # Compare the COPY bytes of the ledger separately and the bytes
            # of every other table and sequence without any normalization.
            ledger = (
                (directory / tenant / "tribel_schema.copy").read_bytes().splitlines(keepends=True)
            )
            expected = [
                f"{n}\t{digest}\t{store.instance}\t{tenant}\n".encode()
                for n, digest in stamp("company")
            ]
            old = bool(os.getenv("TRIBEL_PRIOR_RUN"))
            assert len(expected) == (prior if old else CURRENT_COMPANY)
            assert sorted(ledger) == sorted(expected)
            del data["tables"]["tribel_schema"]
            if not old:
                # The only added column on non-empty tables is the 020 boundary.
                # Every old entry must keep all bytes plus one SQL NULL.
                rows = (
                    (directory / tenant / "whatsapp_entries.copy")
                    .read_bytes()
                    .splitlines(keepends=True)
                )
                assert rows and all(r.endswith(b"\t\\N\n") for r in rows)
                content = b"".join(r[:-4] + b"\n" for r in rows)
                data["tables"]["whatsapp_entries"] = dict(
                    rows=len(rows), bytes=len(content), digest=hashlib.sha256(content).hexdigest()
                )
            if tenant == ids[0]:
                thread, review = repaired_rows(db, prior, old=old)
                data["tables"].update(whatsapp_threads=thread, whatsapp_reviews=review)
                if prior == 19:
                    # Checked separately in repaired_rows and byte-for-byte on retry.
                    del data["tables"]["whatsapp_stops"]
            proof[tenant] = hashlib.sha256(
                archive.canonical([data["tables"], data["sequences"], data["revision"][:prior]])
            ).hexdigest()
    return proof


def historical_control(s, prior):
    """Populate the old tables without opening a live channel."""
    from psycopg.rows import dict_row
    from tribel_lab import offer, subscribe

    from rj_studio_ai.livia_pg import cluster
    from rj_studio_ai.tribel import heritage, inbox

    admin = s.web.admin()
    s.web.request("tribel/plan", admin, offer())
    subscribe(s.web, admin, s.a)
    if prior == 19:
        s.line.emit(s.b, "Não quero mais")
        s.line.emit(s.b, "receber mensagens.")
    s.line.emit(s.b, kind="message.updated", changes={"status": "read"})
    with s.store.company(s.b, write=True) as db:
        (thread,) = db.execute("SELECT id FROM whatsapp_threads").fetchone()
        if prior == 19:
            # Set both clocks on the stored 019 fixture. Suspending the test
            # host between the two HTTP posts must not change the scenario.
            assert (
                db.execute(
                    """UPDATE whatsapp_entries SET happened_at=now(),seen_at=now()
                   WHERE thread=%s AND actor='peer' AND body IN (%s,%s)""",
                    (thread, "Não quero mais", "receber mensagens."),
                ).rowcount
                == 2
            )
        inbox.intervene(db, thread, "operator")
        db.execute("""UPDATE whatsapp_threads SET pending='{"type":"draft"}'::jsonb""")
        if prior == 15:
            db.execute("""INSERT INTO whatsapp_stops(participant)
                        SELECT participant FROM whatsapp_threads""")
        assert db.execute("SELECT count(*) FROM whatsapp_stops").fetchone() == (int(prior == 15),)
    with s.store.control(snapshot=True) as db:
        assert not db.execute(
            "SELECT has_table_privilege('origin_imports','INSERT') AS can"
        ).fetchone()["can"]
    name = cluster.credentials(*s.store.location(CONTROL))[0]
    with cluster.owner(name) as owner, owner.cursor(row_factory=dict_row) as db:
        row = db.execute("SELECT id FROM channels WHERE tenant=%s", (s.a,)).fetchone()
        details = s.line.keys[s.a]
        binding = heritage.line_id(s.store, s.a, details["number"], details["waba"])
        # A historical import already released by the old application. These
        # synthetic references are fixtures only, never instructions to authorize.
        db.execute(
            """INSERT INTO origin_imports
             (tenant,origin,proof,edition,snapshot,contract,line,cap,period,used,estimated,counts)
             VALUES (%s,%s,%s,%s,%s,%s,%s,100000,
                date_trunc('month',now() AT TIME ZONE 'America/Sao_Paulo')::date,7500,5200,'{}')""",
            (s.a, uuid4().hex, *[secrets.token_hex(32) for _ in range(4)], binding),
        )
        for state in ("preview", "released"):
            db.execute(
                """INSERT INTO transition_events(tenant,operation,state,proof)
                          VALUES (%s,%s,%s,%s)""",
                (s.a, uuid4().hex, state, secrets.token_hex(32)),
            )
        db.execute(
            """INSERT INTO revocations(tenant,channel,epoch,handled_at,last_attempt)
                  VALUES (%s,%s,%s,now(),now())""",
            (s.a, row["id"], uuid4().hex),
        )


def control_proof(store, *, upgraded):
    """Compare stable control data. Check the new column separately."""
    from psycopg import sql

    tables = (
        "tenants",
        "memberships",
        "channels",
        "revocations",
        "origin_imports",
        "transition_events",
        "platform_receipts",
        "invoices",
        "commercial_history",
    )
    with store.control(snapshot=True) as db:
        assert not db.execute(
            "SELECT has_table_privilege('origin_imports','INSERT') AS can"
        ).fetchone()["can"]
        if upgraded:
            assert (
                db.execute(
                    "SELECT count(*) AS n FROM transition_events WHERE origin_seal IS NULL"
                ).fetchone()["n"]
                == 2
            )
        else:
            assert not db.execute("""SELECT FROM information_schema.columns
                WHERE table_schema='public' AND table_name='transition_events'
                AND column_name='origin_seal'""").fetchone()
        assert [
            r["state"] for r in db.execute("SELECT state FROM transition_events ORDER BY id")
        ] == ["preview", "released"]
        assert db.execute("SELECT used,estimated FROM origin_imports").fetchone() == dict(
            used=7500, estimated=5200
        )
        assert (
            db.execute("SELECT count(*) AS n FROM memberships WHERE enabled").fetchone()["n"] == 4
        )
        result = {}
        for table in tables:
            rows = db.execute(
                sql.SQL("""SELECT (to_jsonb(r)-'origin_seal')::text AS record
               FROM {} AS r ORDER BY record""").format(sql.Identifier(table))
            ).fetchall()
            assert rows, table
            result[table] = hashlib.sha256(archive.canonical(rows)).hexdigest()
        seq = db.execute("SELECT last_value,is_called FROM transition_events_id_seq").fetchone()
        assert seq == dict(last_value=2, is_called=True)
        return result


def earlier(s, destination, prior):
    """Run inside the old application. The external flag alone is a fixture."""
    from rj_studio_ai.livia_pg import cluster

    base = s.tmp_path
    store = s.store
    original = cluster.ROOT
    assert original == base / "source" and Path(cluster.LOCAL["host"]).is_dir()
    assert len(maintenance.editions()[CONTROL]) == (11 if prior == 15 else 12)
    assert archive.schema_id() != destination
    assert maintenance.freeze(store)["companies"] == 2
    transition.pin(store, SigningKey.generate().verify_key.encode().hex())
    maintenance.thaw(store)
    # Use first logins after the upgrade without issuing a second OTP to
    # the owners who just created their accounts in the previous release.
    for i, key in enumerate((s.a, s.b), 1):
        s.web.request(
            "team", s.line.users[key], dict(email=f"gerencia{i}@loja.test", role="manager")
        )
    historical_control(s, prior)
    vault = SimpleNamespace(
        external=True,
        **{
            k: getattr(s.vault, k)
            for k in ("repository", "_run", "save", "download", "separate", "resolve")
        },
    )
    initial = archive.backup(store, vault, s.spool)
    selection = handover.Selection(installation=store.instance, snapshot=initial["snapshot"])
    transfer = base / "selected"
    assert handover.fetch(vault, selection, s.escrow, transfer)["prepared"]
    fresh(base / "quarantine")
    s.cold(base / "quarantine")
    target = base / "checked"
    assert handover.recover(
        selection,
        s.escrow,
        transfer,
        target,
        socket=Path(cluster.LOCAL["host"]).resolve(),
        port=cluster.LOCAL["port"],
    )["quarantined"]
    s.cold(original)
    assert archive.record_drill(store, vault, target / "proof.json", s.spool)["companies"] == 2
    s.web.request(
        "contacts",
        s.token,
        dict(op="customer", key=uuid4().hex, name="Após a conferência", phone="11000000002"),
    )
    proof = companies(store, base / "original", prior)
    control = control_proof(store, upgraded=prior == 19)
    assert not any(maintenance.drain(store).values())
    assert (
        maintenance.freeze(store, target=destination, vault=vault, spool=s.spool)["companies"] == 2
    )
    ticket = archive.verify(private(store.root / "key"), "maintenance", store.root / "upgrade.json")
    assert ticket["snapshot"] != selection.snapshot
    command.export(
        base / "verified.json",
        dict(
            installation=store.instance,
            source=archive.schema_id(),
            companies=proof,
            control=control,
            first=s.a,
            second=s.b,
        ),
    )


def produce(base, revision, version):
    """Extract only tracked files out of the exact local commit. No remote or checkout."""
    prior = base / "prior"
    prior.mkdir(mode=0o700)
    root = Path(__file__).resolve().parents[2]
    tree = base / "prior.tar"
    with tree.open("xb") as out:
        subprocess.run(
            [
                "git",
                "--no-replace-objects",
                "archive",
                "--format=tar",
                PRIOR[version],
                "src",
                "tests",
                "preview",
                "knowledge",
                "checks/livia",
                "pyproject.toml",
            ],
            cwd=root,
            check=True,
            stdout=out,
            timeout=60,
        )
    with tarfile.open(tree) as data:
        assert data.pax_headers.get("comment") == PRIOR[version]
        data.extractall(prior, filter="data")
    fixture = prior / "checks" / "livia" / "upgrade_from_pinned.py"
    assert not fixture.exists()
    shutil.copyfile(__file__, fixture)
    env = {
        k: os.environ[k]
        for k in (
            "PATH",
            "HOME",
            "LIVIA_PG_TEST",
            "LIVIA_RESTORE_TEST",
            "LIVIA_COMPOSE",
            "TRIBEL_LAB_UPGRADE",
        )
    }
    env.update(
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONPATH="src:tests:checks/livia",
        TRIBEL_LAB_NEW_SCHEMA=revision,
        TRIBEL_PRIOR_RUN=str(version),
    )
    earlier_home = base / "old-run"
    assert not earlier_home.exists()
    subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-o",
            "addopts=",
            "-o",
            "tmp_path_retention_policy=all",
            "-q",
            "--tb=short",
            "--basetemp",
            str(earlier_home),
            str(fixture),
        ],
        env=env,
        cwd=prior,
        check=True,
        timeout=240,
    )
    (only,) = list(x for x in earlier_home.glob("*/verified.json") if not x.parent.is_symlink())
    assert only.resolve().parent.parent == earlier_home
    return only.parent


def reconnect(store, company):
    from tribel_lab import Line, google_fixture, switch

    from rj_studio_ai.tribel import channels

    line, issue = google_fixture(store, Line)
    call = line.web.request
    owner = issue(200, email="equipe1@loja.test", hd="loja.test")["token"]
    user = line.web.enter(owner, company)
    with store.control(snapshot=True) as db:
        prior = channels.secret(store, channels.current(db, company))
    switch(line, user, "disconnect")
    details = line.keys[company] = dict(
        number=prior.number,
        waba=prior.waba,
        verifier=prior.verifier,
        api=secrets.token_hex(18),
        secret=secrets.token_hex(18),
    )
    call("channel/register", user, dict(details, number="+15550009765"), 409)
    call("channel/register", user, dict(details, waba="800003"), 409)
    current = line.lines[company] = call("channel/register", user, details)
    line.emit(company, text=current["challenge"], peer=details["verifier"])
    assert call("channel", user)["state"] == "verified"
    (before,) = call("inbox", user)
    line.emit(company, text="Mensagem após a atualização")
    (after,) = call("inbox", user)
    assert before["id"] == after["id"] and before["revision"] < after["revision"]
    assert after["preview"] == "Mensagem após a atualização"
    assert not line.sent


@pytest.mark.parametrize(
    "prior",
    [int(os.environ["TRIBEL_PRIOR_RUN"])] if os.getenv("TRIBEL_PRIOR_RUN") else sorted(PRIOR),
)
def test_from_earlier_release(tmp_path, cold, request, monkeypatch, prior):
    from rj_studio_ai.livia_pg import cluster

    assert not os.getenv("TRIBEL_PACKAGED")
    if os.getenv("TRIBEL_PRIOR_RUN"):
        from rj_studio_ai.tribel import directory

        assert Path(__file__).resolve().parents[2].name == "prior"
        # Allocate exactly two ordinary UUIDs in descending order so the DB
        # that needs repair always commits before the second interruption.
        pair = iter(sorted([uuid4(), uuid4()], reverse=True))
        with monkeypatch.context() as p:
            p.setattr(directory, "uuid4", lambda: next(pair))
            before = request.getfixturevalue("lab")
        assert before.b < before.a
        earlier(before, os.environ["TRIBEL_LAB_NEW_SCHEMA"], prior)
        return
    target = archive.schema_id()
    cold()
    base = produce(tmp_path, target, prior)
    summary = json.loads(private(base / "verified.json"))
    source = base / "source"
    assert not (source / "db" / "postmaster.pid").exists()
    cold(source)
    assert source == cluster.ROOT and Path(cluster.LOCAL["host"]).is_dir()
    store = Storage(base / "platform")
    assert store.instance == summary["installation"] and not store.available()
    assert target != summary["source"]

    def invoke(task):
        args = command.parser().parse_args(["--root", str(store.root), task])
        return command.execute(args)

    with pytest.raises(ValueError):
        invoke("thaw")
    real = provision.prepare

    def interrupt(stopping_before, subject, member, **kw):
        if member == stopping_before:
            raise OSError("Simulated stop between databases")
        return real(subject, member, **kw)

    def inspect_company(key, expected):
        name = cluster.credentials(*store.location(key))[0]
        with cluster.owner(name) as db:
            assert db.execute("SELECT max(version) FROM tribel_schema").fetchone() == (expected,)
            if key == summary["second"]:
                repaired_rows(db, prior, old=expected == prior)
                return db.execute("""SELECT to_jsonb(t), to_jsonb(r), to_jsonb(s)
                    FROM whatsapp_threads t JOIN whatsapp_reviews r ON r.thread=t.id
                    LEFT JOIN whatsapp_stops s ON s.participant=t.participant""").fetchall()

    for i, stopping_before in enumerate((summary["second"], summary["first"])):
        with monkeypatch.context() as p:
            p.setattr(provision, "prepare", partial(interrupt, stopping_before))
            with pytest.raises(OSError, match="Simulated stop"):
                invoke("upgrade")
        assert not store.available()
        cold()
        cold(source)
        midway = inspect_company(summary["second"], prior if i == 0 else CURRENT_COMPANY)
        inspect_company(summary["first"], prior)
        with pytest.raises(ValueError):
            invoke("thaw")
        assert not store.available()
    assert invoke("upgrade") == dict(frozen=True, companies=2, schema=target)
    assert invoke("upgrade") == dict(frozen=True, companies=2, schema=target)
    assert inspect_company(summary["second"], CURRENT_COMPANY) == midway
    inspect_company(summary["first"], CURRENT_COMPANY)
    assert invoke("thaw") == dict(frozen=False, companies=2, schema=target)
    with pytest.raises((ValueError, FileNotFoundError)):
        invoke("upgrade")
    assert companies(store, tmp_path / "after", prior) == summary["companies"]
    assert control_proof(store, upgraded=True) == summary["control"]
    with store.control(snapshot=True) as db:
        evidence = [
            r["health"]
            for r in observe.snapshot(db, store)
            if r["component"] in ("restore", "backup")
        ]
        assert len(evidence) == 2 and "ok" not in evidence
    web = Web(store)
    for index, key in enumerate(("first", "second"), 1):
        user = web.enter(web.login(f"gerencia{index}@loja.test"), summary[key])
        result = web.request("inbox/search", user, {"mode": "waiting"})
        assert not result["items"] and result["queue"]["waiting"] == 0
        (thread,) = web.request("inbox", user)
        assert thread["preview"] == (
            "receber mensagens."
            if prior == 19 and index == 2
            else "PalavraAmostraPrivada" + ("A" if index == 1 else "B")
        )
        if index == 1:
            assert len(web.request("agenda", user)["visits"]) == 1
        else:
            assert thread["mode"] == "stopped"
    reconnect(store, summary["first"])
    fresh_key, third = web.signup(email="terceira@loja.test", name="Nova")
    assert fresh_key not in summary["companies"] and not web.request("inbox", third)
    print(
        "UPGRADE",
        prior,
        "to",
        CURRENT_COMPANY,
        "control",
        len(maintenance.editions()[CONTROL]),
        "2 interruptions, 1 repaired stop, 2 businesses, 9 control tables,",
        "1 new business. External flag simulated.",
    )
