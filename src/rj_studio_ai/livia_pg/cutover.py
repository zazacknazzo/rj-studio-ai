"""Offline S3 cutover into quarantined databases. No worker or transport imports."""

import argparse
import fcntl
import json
import os
import re
import sqlite3
from contextlib import ExitStack, closing
from hashlib import sha256
from pathlib import Path

from psycopg import sql

from rj_studio_ai.knowledge_versions import canonical
from rj_studio_ai.livia_local.companies import CHANNELS, private_file
from rj_studio_ai.livia_local.company_store import CONTACTS, Settings, configuration

from .cluster import credentials, owner, provision_db
from .driver import migrate


def inspect_source(stack, source, key):
    path = source / key / "synthetic.sqlite"
    witness = source / ("witness-" + key)
    private_file(path)
    private_file(witness)
    db = stack.enter_context(closing(sqlite3.connect(path, timeout=0)))
    db.execute("BEGIN IMMEDIATE")
    if (
        db.execute("PRAGMA application_id").fetchone()[0] != int.from_bytes(b"LVS3", "big")
        or db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]
        or db.execute("PRAGMA foreign_key_check").fetchall()
        or db.execute("SELECT channel,nonce FROM local_company").fetchall()
        != [(CHANNELS[key], witness.read_text())]
        or not re.fullmatch("[0-9a-f]{32}", witness.read_text())
        or db.execute("SELECT 1 FROM conversations WHERE provider<>'synthetic'").fetchone()
    ):
        raise ValueError("Origem inválida ou obsoleta")
    tables = {}
    for (name,) in db.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
    ):
        if not re.fullmatch("[a-z_]+", name):
            raise ValueError()
        c = db.execute(f'SELECT * FROM "{name}"')
        tables[name] = ([col[0] for col in c.description], c.fetchall())
    if tables["alembic_version"][1] != [("0028_ycloud_audio",)]:
        raise ValueError("Origem fora da revisão S3")
    for table, (cols, rows) in tables.items():
        for values in rows:
            row = dict(zip(cols, values, strict=True))
            if (
                (table != "generation_metrics" and row.get("provider", "synthetic") != "synthetic")
                or row.get("channel_id", CHANNELS[key]) != CHANNELS[key]
                or row.get("provider_channel_id", CHANNELS[key]) != CHANNELS[key]
                or row.get("customer_address", CONTACTS[0]) not in CONTACTS
                or (table == "outbound_deliveries" and row["recipient_address"] not in CONTACTS)
                or (
                    table == "messages"
                    and row["direction"] == "inbound"
                    and row["recipient_address"] != CHANNELS[key]
                )
            ):
                raise ValueError("Registro de outro escopo")
    return tables


def verify(db, tables):
    for name, (cols, rows) in tables.items():
        cursor = db.execute(sql.SQL("SELECT * FROM {}").format(sql.Identifier(name)))
        if cols != [col.name for col in cursor.description] or sorted(rows, key=repr) != sorted(
            cursor.fetchall(), key=repr
        ):
            raise ValueError("Divergência em " + name)


def copy(db, tables, settings):
    names = {
        row[0] for row in db.execute("SELECT tablename FROM pg_tables WHERE schemaname='public'")
    }
    if names - {"livia_schema", "livia_import"} != tables.keys():
        raise ValueError("Revisão de origem incompatível")
    db.execute(
        "CREATE TABLE IF NOT EXISTS livia_import (digest text PRIMARY KEY, settings jsonb NOT NULL)"
    )
    digest = sha256(
        canonical([settings, {k: sorted(v[1], key=repr) for k, v in tables.items()}]).encode()
    ).hexdigest()
    imported = db.execute("SELECT digest,settings FROM livia_import").fetchall()
    if imported:
        if imported != [(digest, settings)]:
            raise ValueError("Corte já realizado com outra origem")
        verify(db, tables)
        return
    db.execute("SET CONSTRAINTS ALL DEFERRED")
    for name in tables:
        ident = sql.Identifier(name)
        if db.execute(sql.SQL("SELECT 1 FROM {} LIMIT 1").format(ident)).fetchone():
            raise ValueError("Destino não vazio")
        # Preserve historical insert effects exactly once. FK checks remain enabled.
        db.execute(sql.SQL("ALTER TABLE {} DISABLE TRIGGER USER").format(ident))
    for name, (_cols, rows) in tables.items():
        if rows:
            with db.cursor().copy(
                sql.SQL("COPY {} FROM STDIN").format(sql.Identifier(name))
            ) as stream:
                for row in rows:
                    stream.write_row(row)
    db.execute("SET CONSTRAINTS ALL IMMEDIATE")
    for name in tables:
        db.execute(sql.SQL("ALTER TABLE {} ENABLE TRIGGER USER").format(sql.Identifier(name)))
    for name, col in db.execute(
        "SELECT table_name,column_name FROM information_schema.columns "
        "WHERE table_schema='public' AND is_identity='YES'"
    ).fetchall():
        db.execute(
            sql.SQL(
                "SELECT setval(pg_get_serial_sequence(%s,%s),COALESCE(MAX({}),0)+1,false) FROM {}"
            ).format(sql.Identifier(col), sql.Identifier(name)),
            (name, col),
        )
    verify(db, tables)
    db.execute("INSERT INTO livia_import VALUES (%s,%s)", (digest, canonical(settings)))


def cutover(source, target, *, apply=False, settings=None):
    if source.resolve() == target.resolve():
        raise ValueError()
    config = settings if settings is not None else configuration()
    with ExitStack() as stack:
        lease = stack.enter_context((source / "operator.lock").open("a"))
        fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        images = {key: inspect_source(stack, source, key) for key in CHANNELS}
        for key, tables in images.items():
            profile = Settings.model_validate(config[key]).model_dump()
            if apply:

                def install(db, tables=tables, profile=profile):
                    migrate(db)
                    copy(db, tables, profile)

                provision_db(target, key, install)
        return {
            key: {name: len(rows) for name, (_, rows) in tables.items()}
            for key, tables in images.items()
        }


def compare(target, key):
    name, _ = credentials(target, key)
    with owner(name) as db:
        tables = {}
        for (table,) in db.execute(
            "SELECT tablename FROM pg_tables WHERE schemaname='public' "
            "AND tablename NOT IN ('livia_schema','livia_import')"
        ):
            tables[table] = sorted(
                db.execute(sql.SQL("SELECT * FROM {}").format(sql.Identifier(table))).fetchall(),
                key=repr,
            )
        settings = db.execute("SELECT settings,digest FROM livia_import").fetchone()
        return sha256(canonical([settings[0], tables]).encode()).hexdigest() == settings[1]


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--settings", type=Path)
    args = parser.parse_args()
    print(
        json.dumps(
            cutover(
                args.source,
                args.target,
                apply=args.apply,
                settings=json.loads(args.settings.read_text()) if args.settings else None,
            )
        )
    )
