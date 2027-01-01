"""Rebuild the exact pre-upgrade capture. No return from a hot or released system."""

import hashlib
import os
import re
from contextlib import contextmanager
from datetime import UTC, datetime

from nacl.signing import SigningKey, VerifyKey
from psycopg import sql
from psycopg.rows import dict_row
from pydantic import Field

from rj_studio_ai.livia_pg import cluster
from rj_studio_ai.livia_pg.identity import Form

from . import (
    archive,
    archive_data,
    handover,
    maintenance,
    migration,
    privileges,
    provision,
    quarantine,
)
from .archive_data import check, durable
from .storage import CONTROL, Storage, directory, private
from .transition import Digest


class Review(Form):
    installation: Digest
    snapshot: Digest
    source: Digest
    failed: Digest
    ticket: Digest
    receiver: Digest
    operator: Digest
    companies: int = Field(ge=0, le=10000)


class Authority(Form):
    checkup: Review
    evidence: Digest
    at: int = Field(gt=0)
    signature: str = Field(pattern="^[a-f0-9]{128}$")


def canonical(review, evidence, at):
    return b"Tribel V7 / cold return\n" + archive.canonical([review.model_dump(), evidence, at])


def approve(seed, review, expected, evidence):
    check(review == expected)
    key = SigningKey(seed)
    check(key.verify_key.encode().hex() == review.operator)
    at = int(datetime.now(UTC).timestamp())
    proof = hashlib.sha256(evidence).hexdigest()
    return Authority(
        checkup=review,
        evidence=proof,
        at=at,
        signature=key.sign(canonical(review, proof, at)).signature.hex(),
    )


def verify(consent):
    check(type(consent) is Authority)
    VerifyKey(bytes.fromhex(consent.checkup.operator)).verify(
        canonical(consent.checkup, consent.evidence, consent.at), bytes.fromhex(consent.signature)
    )


def read_ticket(key, order):
    data = archive.verify(key, "maintenance", order)
    check(data["source"] != data["target"] and re.fullmatch(r"[0-9a-f]{64}", data["operator"]))
    check(data["companies"] == sorted(set(data["companies"])))
    selected = handover.Selection(installation=data["instance"], snapshot=data["snapshot"])
    return data, selected


def attached(store):
    key = private(store.root / "key")
    ticket, choice = read_ticket(key, store.root / "upgrade.json")
    check(ticket["instance"] == store.instance and ticket["barrier"] == maintenance.barrier(store))
    check(ticket["operator"] == private(store.root / "transition.pub").decode("ascii"))
    return ticket, choice


def selection(store):
    with maintenance.lease(store, exclusive=True):
        return attached(store)[1]


def reference(ticket, receiver):
    return Review(
        installation=ticket["instance"],
        snapshot=ticket["snapshot"],
        source=ticket["source"],
        failed=ticket["target"],
        ticket=hashlib.sha256(archive.canonical(ticket)).hexdigest(),
        receiver=receiver,
        operator=ticket["operator"],
        companies=len(ticket["companies"]),
    )


def retire(store, consent):
    """Only one receiving cluster may win. Re-export that exact receipt after a lost reply."""
    verify(consent)
    with maintenance.lease(store, exclusive=True), provision.operator(store.root):
        path = store.root / "retired.json"
        key = private(store.root / "key")
        if os.path.lexists(path):
            accepted = archive.verify(key, "retirement", path)
            check(accepted == consent.model_dump())
            return private(path)
        ticket, _ = attached(store)
        check(consent.checkup == reference(ticket, consent.checkup.receiver))
        check(0 <= int(datetime.now(UTC).timestamp()) - consent.at <= 600)
        durable(path, archive.signed(key, "retirement", consent.model_dump()))
        check(not store.available())
        return private(path)


def cold_state(db, key):
    """Preserve subscriptions, calendars and reviews. Never preserve a live session."""
    if key == CONTROL:
        maintenance.quiet(db)
        check(not db.execute("SELECT 1 FROM pending_imports LIMIT 1").fetchone())
        db.execute("DELETE FROM sessions")
        db.execute("DELETE FROM challenges")
        db.execute("DELETE FROM dispatch_boot")
        db.execute("DELETE FROM heartbeat")
        db.execute("""UPDATE channels SET revision=revision+1,
                 state=CASE WHEN state='awaiting' THEN 'retired' ELSE state END,
                 credentials=CASE WHEN state='awaiting' THEN ''::bytea ELSE credentials END,
                 challenge=NULL,challenge_until=NULL,wake_at=NULL,worker=NULL,expires_at=now()""")
        db.execute("INSERT INTO admin_events(actor,event) VALUES('restore','maintenance.return')")
    else:
        maintenance.quiet_company(db)
        db.execute("UPDATE whatsapp_threads SET last_inbound=NULL")
        quarantine.contain(db, key)


def cluster_state(owner):
    names = {
        row[0]
        for row in owner.execute("""SELECT datname FROM pg_database
                  WHERE NOT datistemplate AND datname<>'postgres'""")
    }
    flags = dict(
        owner.execute("""SELECT rolname,rolcanlogin FROM pg_roles
                          WHERE rolname<>'postgres' AND left(rolname,3)<>'pg_'""").fetchall()
    )
    check(set(flags) == names and len(set(flags.values())) == 1)
    check(
        not owner.execute(
            """SELECT 1 FROM pg_roles r WHERE rolname=ANY(%s)
         AND (rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication OR rolbypassrls
           OR EXISTS (SELECT 1 FROM pg_auth_members WHERE member=r.oid))
         LIMIT 1""",
            (sorted(names),),
        ).fetchone()
    )
    privileges.databases(owner, names)
    return names, all(flags.values())


def catalogue(store, owner):
    check(
        owner.execute("SELECT inet_server_addr(),current_setting('listen_addresses')").fetchone()
        == (None, "")
    )
    system = owner.execute("SELECT system_identifier FROM pg_control_system()").fetchone()[0]
    members = sorted(p.name for p in (store.root / "companies").iterdir())
    names, enabled = cluster_state(owner)
    accounts = {}
    digests = {}
    for part in [CONTROL, *members]:
        store.verify(part)
        name, password = cluster.credentials(*store.location(part))
        check(name in names and name not in accounts)
        accounts[name] = password
        with cluster.owner(name) as db:
            archive_data.idle(db, wait=True)
            with db.transaction():
                db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
                archive_data.settings(db)
                privileges.verify(db, store.location(part)[1])
                if part == CONTROL:
                    with db.cursor(row_factory=dict_row) as c:
                        check(
                            [r["id"] for r in c.execute("SELECT id FROM tenants ORDER BY id")]
                            == members
                        )
                digests[part] = [
                    name,
                    store.marker(part).decode("ascii"),
                    migration.inventory(store, db, part),
                ]
                archive_data.idle(db)
    check(set(accounts) == names)
    stamp = store.digest("rollback.receiver", archive.canonical([str(system), digests]).decode())
    return stamp, accounts, enabled


def prepare(ticket_file, escrow, exchange, target, *, socket, port):
    """Restore into an empty, isolated cluster. No key or login is installed here."""
    key, instance = archive.custody(escrow)
    ticket, choice = read_ticket(key, ticket_file)
    check(archive.schema_id() == ticket["source"] and ticket["instance"] == instance)
    check(not target.resolve().is_relative_to(exchange.resolve()))
    folder, _, _, plan, source, _ = handover.verify(exchange, choice, escrow)
    check(source["external"] is True and source["repository"] == ticket["repository"])
    check(not source["partial"] and set(plan) == {CONTROL, *ticket["companies"]})
    with handover.socket_only(socket, port):
        quarantine.destination(target)
        with cluster.owner() as owner:
            check(owner.execute("SELECT pg_try_advisory_lock(261725)").fetchone()[0])
            quarantine.inventory(owner, set())
            target.mkdir(mode=0o700)
            durable(target / "FREEZE", b"maintenance\n")
            durable(target / "QUARANTINE", b"reconciliation required\n")
            durable(target / "transition.pub", ticket["operator"].encode("ascii"))
            (target / "companies").mkdir(mode=0o700)
            store = Storage(target, quarantine_key=key)
            with provision.operator(target):
                for part, meta in sorted(plan.items(), key=lambda item: item[0] == CONTROL):
                    quarantine.rebuild(
                        store, part, folder / part / "data", meta, owner, containment=cold_state
                    )
                fingerprint, _, enabled = catalogue(store, owner)
                check(not enabled)
                document = reference(ticket, fingerprint)
                durable(target / "review.json", archive.canonical(document.model_dump()))
                durable(
                    target / "signature.json",
                    archive.signed(key, "rollback", document.model_dump()),
                )
                return dict(companies=document.companies, quarantined=True)


@contextmanager
def receiving(escrow, target, receipt, socket, port, *, release=False):
    """Lock and check the same offline cluster, including on every retry."""
    check(target.is_absolute() and target.resolve() == target)
    directory(target)
    key, instance = archive.custody(escrow)
    signed = archive.verify(key, "retirement", receipt)
    decision = Authority.model_validate(signed)
    verify(decision)
    evidence = decision.checkup
    check(evidence.installation == instance and evidence.source == archive.schema_id())
    check(evidence.operator == private(target / "transition.pub").decode("ascii"))
    check(evidence.model_dump() == archive.verify(key, "rollback", target / "signature.json"))
    marker = target / "return.json"
    barrier = target / "FREEZE"
    isolated = os.path.lexists(target / "QUARANTINE")
    completed = target / "returned.json"
    done = os.path.lexists(completed)
    if done:
        check(
            release
            and not isolated
            and not os.path.lexists(marker)
            and not os.path.lexists(barrier)
        )
        marker = completed
    if not isolated:
        check(private(target / "key") == key and os.path.lexists(marker))
    store = Storage(target, quarantine_key=key if isolated else None)
    with (
        handover.socket_only(socket, port),
        maintenance.lease(store, exclusive=True),
        provision.operator(target),
        cluster.owner() as owner,
    ):
        check(
            all(not os.path.lexists(target / f) for f in ("retired.json", "upgrade.json", "DRAIN"))
        )
        check(isolated == os.path.lexists(target / "QUARANTINE"))
        check(done == os.path.lexists(completed))
        if done:
            check(store.available())
        check(not release or not isolated)
        if os.path.lexists(barrier):
            check(private(barrier) == b"maintenance\n")
        else:
            # A release interrupted between the two markers can finish.
            check(release and os.path.lexists(marker))
        check(owner.execute("SELECT pg_try_advisory_lock(261725)").fetchone()[0])
        fingerprint, roles, enabled = catalogue(store, owner)
        check(fingerprint == evidence.receiver and len(roles) == evidence.companies + 1)
        if not os.path.lexists(marker):
            check(isolated and not enabled and not release)
            durable(marker, private(receipt))
        check(archive.verify(key, "retirement", marker) == signed)
        check(isolated or enabled)
        yield store, owner, roles, enabled, key


def admit(escrow, target, receipt, *, socket, port):
    """Install only after retirement. A lost final reply is safe to repeat before release."""
    with receiving(escrow, target, receipt, socket, port) as (store, owner, roles, enabled, key):
        # If interrupted after COMMIT the same verified decision may complete.
        if not enabled:
            with owner.transaction():
                for name, password in roles.items():
                    owner.execute(
                        sql.SQL("ALTER ROLE {} LOGIN PASSWORD {}").format(
                            sql.Identifier(name), sql.Literal(password)
                        )
                    )
        check(cluster_state(owner) == (set(roles), True))
        secret = target / "key"
        if os.path.lexists(secret):
            check(private(secret) == key)
        else:
            durable(secret, key)
        check(private(target / "FREEZE") == b"maintenance\n")
        quarantine_file = target / "QUARANTINE"
        if os.path.lexists(quarantine_file):
            quarantine_file.unlink()
        maintenance.sync(target)
        return dict(frozen=True, companies=len(roles) - 1, traffic=False)


def release(escrow, target, receipt, *, socket, port):
    """Confirm the receipt, permission set, content and login as a fresh process."""
    with receiving(escrow, target, receipt, socket, port, release=True) as (
        store,
        _,
        roles,
        enabled,
        _,
    ):
        done = os.path.lexists(target / "returned.json")
        check(enabled and store.available() == done)
        members = maintenance.inventory(store)
        check(len(members) + 1 == len(roles))
        if done:
            # A lost acknowledgement must not clear a future maintenance barrier.
            maintenance.sync(target)
            return dict(frozen=False, companies=len(members), traffic=False)
        barrier = target / "FREEZE"
        if os.path.lexists(barrier):
            barrier.unlink()
        maintenance.sync(target)
        check(not store.available())
        archive_data.publish(target / "return.json", target / "returned.json")
        maintenance.sync(target)
        check(store.available())
        return dict(frozen=False, companies=len(members), traffic=False)
