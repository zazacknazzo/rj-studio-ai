"""Cold transfer from a sealed, paused, single-company installation. No traffic."""

import os
from contextlib import contextmanager
from uuid import uuid4

from psycopg import sql
from psycopg.types.json import Jsonb

from rj_studio_ai.knowledge_versions import canonical
from rj_studio_ai.livia_pg import cluster, driver, ycloud

from . import archive, heritage, legacy_source, provision
from . import archive_data as data
from .archive_data import check, identifier
from .storage import CONTROL, directory, identity_guard, private, stamp

# No simulator, debugger trace, authority or legacy schema is installed. The
# immutable source includes the trace and old resumption evidence for audit.
SOURCE_ONLY = {"livia_schema", "livia_channel", "livia_channel_traces", "operator_returns"}
PROFILE = {"publications", "editorial"}
SEEDED = PROFILE | {"agenda_control"}


def frozen(store):
    directory(store.root)
    check(
        store.root.resolve() == store.root
        and private(store.root / "FREEZE") == b"maintenance\n"
        and not os.path.lexists(store.root / "QUARANTINE")
    )


@contextmanager
def target(store, key, snap):
    """Privileged transaction limited to a verified, idle V7 destination."""
    frozen(store)
    check(not os.path.lexists(store.root / "upgrade.json"))
    store.verify(key)
    folder, kind = store.location(key)
    name, _ = cluster.credentials(folder, kind)
    check(name not in {db.info.dbname for db in (snap.profile, snap.linked, snap.access)})
    with cluster.owner(name) as db, db.transaction():
        data.settings(db)
        db.execute("SET LOCAL lock_timeout='5s'")
        check(
            db.execute("""SELECT pg_try_advisory_xact_lock(405261)
                  AND NOT EXISTS(SELECT FROM pg_stat_activity WHERE datname=current_database()
                  AND pid<>pg_backend_pid() AND backend_type='client backend')""").fetchone()
            == (True,)
        )
        check(
            db.execute(
                "SELECT version,digest,installation,tenant FROM tribel_schema ORDER BY version"
            ).fetchall()
            == [(n, d, store.instance, key) for n, d in stamp(kind)]
        )
        if kind != CONTROL:
            check(driver.current_schema(db) and identity_guard(db))
        yield db
        frozen(store)
        snap.guard()


def source_id(store, snap):
    balance = [snap.month, snap.cap, snap.used, snap.estimated]
    return store.digest(
        "v2-origin:" + snap.key,
        canonical([snap.seals, snap.members, sorted(snap.stops), balance, archive.schema_id()]),
    )


def inventory(store, db, key):
    """Include DDL, operation history and the sequence high-water marks."""
    digest, _ = ycloud.seal(db, ycloud.seal_query(db))
    layout = data.schema(db.cursor())
    seq = data.sequence_values(db.cursor(), layout["sequences"])
    return store.digest("v7-staged:" + key, canonical([digest, seq]))


def transfer(src, dst, table, fields):
    columns = sql.SQL(",").join(sql.Identifier(k) for k, _, generated in fields if not generated)
    copy = sql.SQL("COPY {} ({}) FROM STDIN WITH (FORMAT text,ENCODING 'UTF8')").format(
        identifier(table), columns
    )
    with dst.copy(copy) as writer:
        record = data.export_table(src, table, fields, target=writer)
    check(record["rows"] == dst.rowcount)
    return record


def copy_company(store, db, snap, token, line):
    with snap.linked.cursor() as src, snap.profile.cursor() as profile, db.cursor() as dst:
        linked, publication, layout = [data.schema(c) for c in (src, profile, dst)]
        check(set(linked["tables"]) - set(layout["tables"]) == SOURCE_ONLY - {"livia_schema"})
        check(
            not PROFILE.intersection(linked["tables"]) and publication["tables"].keys() >= PROFILE
        )
        check(set(linked["sequences"]) <= set(layout["sequences"]))
        rels = {t: src for t in linked["tables"] if t not in SOURCE_ONLY}
        rels.update({t: profile for t in PROFILE})
        metadata = {}
        for t, reader in rels.items():
            old = linked if reader is src else publication
            check(old["tables"][t] == layout["tables"][t])
            if t not in SEEDED:
                check(
                    not dst.execute(
                        sql.SQL("SELECT 1 FROM {} LIMIT 1").format(identifier(t))
                    ).fetchone()
                )
        # Only the freshly provisioned company can enter this function. Restore
        # FK cycles exactly once and validate *all* foreign keys before commit.
        dst.execute("SET LOCAL session_replication_role=replica")
        for t in sorted(SEEDED):
            dst.execute(sql.SQL("DELETE FROM {}").format(identifier(t)))
        for t, reader in rels.items():
            metadata[t] = transfer(reader, dst, t, layout["tables"][t])
        dst.execute("SET LOCAL session_replication_role=origin")
        seq = data.sequence_values(src, linked["sequences"])
        for name, (value, called) in seq.items():
            dst.execute("SELECT setval(%s::regclass,%s,%s)", ("public." + name, value, called))
        check(seq == data.sequence_values(dst, linked["sequences"]))
        for t, record in metadata.items():
            check(record == data.export_table(dst, t, layout["tables"][t]))
        channel = uuid4().hex
        heritage.history(db, store, snap, channel)
        data.check_links(dst)
        check(driver.current_schema(db) and identity_guard(db))
        counts = dict(
            db.execute("SELECT kind, count(*) FROM agenda_records GROUP BY kind").fetchall()
        )
        for name in (
            "conversations",
            "messages",
            "crm_contacts",
            "crm_leads",
            "memory_events",
            "care_tasks",
            "agenda_receipts",
            "publications",
        ):
            counts[name] = metadata[name]["rows"]
        counts.update(
            accounts=len(snap.members),
            active=sum(m["enabled"] for m in snap.members.values()),
            revocations=len(snap.stops),
            tables=len(metadata),
            kept_at_origin=sum(
                snap.counts[t] for t in SOURCE_ONLY if t not in ("livia_schema", "livia_channel")
            ),
        )
        proof = dict(
            month=snap.month,
            counts=counts,
            copy=store.digest(
                "v7-copied:" + snap.key, canonical([metadata, seq, token, line, channel])
            ),
        )
        db.execute(
            """INSERT INTO origin_proof(source,line,channel,evidence)
                       VALUES(%s,%s,%s,%s)""",
            (token, line, channel, Jsonb(proof)),
        )
        return counts


def population(control, snap):
    ids = {}
    for email, member in snap.members.items():
        ids[email] = uuid4().hex
        control.execute(
            "INSERT INTO principals(id,email,google_sub) VALUES (%s,%s,%s)",
            (ids[email], email, member["subject"]),
        )
    (owner,) = [ids[a] for a, m in snap.members.items() if m["role"] == "owner"]
    control.execute(
        """INSERT INTO tenants(id,name,creator,vertical,plan,state,onboarding_key)
           VALUES(%s,%s,%s,'beleza','sandbox','quarantine',%s)""",
        (snap.key, snap.name, owner, uuid4().hex),
    )
    for email, member in snap.members.items():
        control.execute(
            """INSERT INTO memberships(tenant,principal,role,enabled)
                      VALUES(%s,%s,%s,%s)""",
            (snap.key, ids[email], member["role"], member["enabled"]),
        )


def contract(store, control, snap):
    key = snap.key
    # Authentication can prove the same email later. No change in roles,
    # subjects, enabled accounts, plan, modules or underlying policies is implicit.
    row = control.execute(
        """SELECT t.id,t.name,t.creator,t.vertical,t.plan,t.next_plan,
         v.revision,v.enabled,v.modules,v.guidance,v.safeguards,p.revision,p.enabled,
         p.cap_microbrl,p.modules,t.onboarding_key FROM tenants t
         JOIN verticals v ON v.code=t.vertical JOIN plans p ON p.code=t.plan WHERE t.id=%s""",
        (key,),
    ).fetchone()
    people = control.execute(
        """SELECT m.principal,p.email,p.enabled,p.google_sub,m.role,
                 m.enabled,m.revision FROM memberships m JOIN principals p ON p.id=m.principal
                 WHERE m.tenant=%s ORDER BY p.email""",
        (key,),
    ).fetchall()
    original = []
    for person in people:
        prior = snap.members.get(person[1])
        check(prior and (prior["subject"] is None or person[3] == prior["subject"]))
        # The first independently verified Google sign-in can bind an email
        # that had no subject yet. Transition approval covers this separately.
        original.append((*person[:3], prior["subject"], *person[4:]))
    return store.digest("v7-contract:" + key, canonical([row, original]))


def ticket(store, snap, token, line, counts, snapshot, terms):
    edition = archive.schema_id()
    payload = [
        store.instance,
        snap.key,
        token,
        line,
        counts,
        snapshot,
        terms,
        snap.cap,
        snap.month,
        snap.used,
        snap.estimated,
        edition,
    ]
    return dict(
        tenant=snap.key,
        origin=token,
        line=line,
        edition=edition,
        snapshot=snapshot,
        contract=terms,
        cap=snap.cap,
        used=snap.used,
        estimated=snap.estimated,
        month=snap.month,
        counts=counts,
        proof=store.digest("v7-ticket", canonical(payload)),
    )


def prove(control, report):
    row = control.execute(
        """SELECT tenant,origin,line,edition,snapshot,contract,cap,used,
        estimated,to_char(period,'YYYY-MM'),counts,proof FROM origin_imports WHERE tenant=%s""",
        (report["tenant"],),
    ).fetchone()
    check(row == tuple(report.values()))


def operator_record(control, key, operation):
    control.execute(
        """INSERT INTO admin_events(actor,event,tenant)
             VALUES('migration',%s,%s)""",
        ("migration." + operation, key),
    )


def register(control, report):
    control.execute(
        """INSERT INTO origin_imports
        (tenant,origin,line,edition,snapshot,contract,cap,used,estimated,period,counts,proof)
        VALUES (%(tenant)s,%(origin)s,%(line)s,%(edition)s,%(snapshot)s,%(contract)s,
           %(cap)s,%(used)s,%(estimated)s,%(period)s,%(counts)s,%(proof)s)""",
        dict(report, period=report["month"] + "-01", counts=Jsonb(report["counts"])),
    )
    operator_record(control, report["tenant"], "staged")


def staged(store, control, snap, *, allow_create):
    key = snap.key
    line = heritage.line_id(store, key, snap.phone, snap.waba)
    folder, _ = store.location(key)
    first = not os.path.lexists(folder)
    fresh = control.execute("SELECT 1 FROM origin_imports LIMIT 1").fetchone() is None
    if fresh:
        check(
            allow_create
            and not control.execute("""SELECT 1 FROM tenants
                      UNION ALL SELECT 1 FROM principals UNION ALL SELECT 1 FROM challenges
                      UNION ALL SELECT 1 FROM sessions LIMIT 1""").fetchone()
        )
    if first:
        check(fresh)
        (owner,) = [a for a, m in snap.members.items() if m["role"] == "owner"]
        provision.prepare(store, key, owner, initial=True)
    with target(store, key, snap) as db:
        path = folder / "staged"
        if first:
            token = source_id(store, snap)
            counts = copy_company(store, db, snap, token, line)
        else:
            row = db.execute("SELECT source,line,evidence FROM origin_proof").fetchone()
            check(row)
            snap = snap.captured(row[2].get("month"))
            token = source_id(store, snap)
            check(row[:2] == (token, line))
            counts = row[2]["counts"]
        snapshot = inventory(store, db, key)
        if first:
            # Durable before the separate company transaction commits. Without
            # both proofs a retry must refuse, never truncate an existing table.
            data.durable(path, snapshot.encode())
        check(private(path) == snapshot.encode())
    if fresh:
        population(control, snap)
    terms = contract(store, control, snap)
    report = ticket(store, snap, token, line, counts, snapshot, terms)
    if fresh:
        register(control, report)
    prove(control, report)
    return report


def stage(store, origin):
    frozen(store)
    with (
        provision.operator(store.root),
        legacy_source.open_source(origin) as snap,
        target(store, CONTROL, snap) as control,
    ):
        result = staged(store, control, snap, allow_create=True)
        check(
            control.execute("SELECT id,state FROM tenants").fetchall() == [(snap.key, "quarantine")]
        )
        check(not control.execute("SELECT 1 FROM transition_events LIMIT 1").fetchone())
        return result
