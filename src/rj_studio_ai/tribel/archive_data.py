"""Data-only, per-database stream. SQL and DDL always come from the installed revision."""

import hashlib
import os
import re
import stat
from pathlib import Path

from psycopg import sql
from psycopg.rows import tuple_row

from .storage import CONTROL, directory, stamp


def check(ok):
    if not ok:
        raise ValueError("Cópia incompatível ou incompleta. Mantenha a quarentena.")


def outside(path, *protected, receiver=False):
    """Refuse staging or private output inside a live home even if --root was omitted."""
    check(path.is_absolute() and path == path.resolve())
    for base in protected:
        other = base.resolve()
        check(not path.is_relative_to(other) and not other.is_relative_to(path))
    # A returning receiver already contains its own markers. Its caller verifies
    # its signed receipt, the PG cluster and the complete receiver inventory.
    for parent in path.parents if receiver else (path, *path.parents):
        check(
            not any(
                os.path.lexists(parent / name)
                for name in (
                    ".git",
                    "db-control",
                    "db-company",
                    "provision.lock",
                    "initialized",
                )
            )
        )
        check(not all(os.path.lexists(parent / name) for name in ("access", "profile", "channels")))
        check(
            not (
                (parent / "companies").is_dir()
                and any(os.path.lexists(parent / name) for name in ("QUARANTINE", "FREEZE", "key"))
            )
        )


def idle(db, *, wait=False, inspector=None):
    """Exclude only verified PostgreSQL maintenance. Never ignore a client at commit."""
    import time

    with (inspector if inspector is not None else db).cursor(row_factory=tuple_row) as cursor:
        for attempt in range(6 if wait else 1):
            if attempt:
                time.sleep(0.05)
            cursor.execute("SELECT pg_stat_clear_snapshot()")
            # An application role sees NULL for another role's backend type.
            # A maintenance worker without a user also needs positive evidence.
            if not cursor.execute(
                """SELECT 1 FROM pg_catalog.pg_stat_activity a
                   WHERE a.datname=%s AND a.pid<>%s
                   AND a.backend_type IS DISTINCT FROM 'autovacuum worker'
                   AND NOT (a.backend_type IS NULL AND a.usesysid IS NULL AND (
                       EXISTS (SELECT FROM pg_catalog.pg_stat_progress_vacuum v
                               WHERE v.pid=a.pid AND v.datid=a.datid)
                    OR EXISTS (SELECT FROM pg_catalog.pg_stat_progress_analyze v
                               WHERE v.pid=a.pid AND v.datid=a.datid)))
                   LIMIT 1""",
                (db.info.dbname, db.info.backend_pid),
            ).fetchone():
                return
    check(False)


def regular(path):
    info = path.lstat()
    check(
        stat.S_ISREG(info.st_mode)
        and info.st_nlink == 1
        and not info.st_mode & 0o077
        and info.st_uid == os.getuid()
    )
    return info.st_size


def write(path, data):
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def publish(staged, path):
    """Exclusive same-directory rename. Never replace an existing marker or symlink."""
    import ctypes
    import sys

    check(staged.parent == path.parent and path.is_absolute())
    library = ctypes.CDLL(None, use_errno=True)
    old, new = os.fsencode(staged), os.fsencode(path)
    check(b"\x00" not in old and b"\x00" not in new)
    num, name, flag = ctypes.c_int, ctypes.c_char_p, ctypes.c_uint
    if sys.platform == "linux":
        move = library.renameat2
        move.argtypes = [num, name, num, name, flag]
        # AT_FDCWD, RENAME_NOREPLACE
        rc = move(-100, old, -100, new, 1)
    elif sys.platform == "darwin":
        move = library.renamex_np
        move.argtypes = [name, name, flag]
        rc = move(old, new, 4)  # RENAME_EXCL
    else:
        raise OSError("Ambiente sem publicação atômica de marcadores.")
    if rc != 0:
        code = ctypes.get_errno()
        raise OSError(code, os.strerror(code))


def durable(path, data):
    """A crash can leave an unreferenced temporary, never a partial final file."""
    from tempfile import mkstemp

    directory(path.parent)
    fd, tmp = mkstemp(dir=path.parent, prefix=".tribel-")
    staged = Path(tmp)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        publish(staged, path)
        folder = os.open(path.parent, os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY)
        try:
            os.fsync(folder)
        finally:
            os.close(folder)
    finally:
        staged.unlink(missing_ok=True)


def identifier(name):
    check(re.fullmatch("[a-z_][a-z_0-9]{0,62}", name))
    return sql.Identifier("public", name)


def schema(c):
    # No large objects, external tables or UNLOGGED data are
    # supported. Refuse additions instead of making an incomplete backup.
    check(
        not c.execute("""SELECT 1 FROM pg_class WHERE relnamespace='public'::regnamespace
              AND (relkind IN ('f','p','m') OR relpersistence<>'p')
              UNION ALL SELECT 1 FROM pg_largeobject_metadata LIMIT 1""").fetchone()
    )
    version = c.execute("""SELECT current_setting('server_version_num')::int/10000,
                  current_setting('server_encoding')""").fetchone()
    check(version == (17, "UTF8"))
    extensions = c.execute(
        "SELECT extname,extversion FROM pg_extension ORDER BY extname"
    ).fetchall()
    fields = {}
    for name, column, t, generated in c.execute("""SELECT c.relname,a.attname,
                 format_type(a.atttypid,a.atttypmod),a.attgenerated FROM pg_class c
             JOIN pg_attribute a ON a.attrelid=c.oid AND a.attnum>0 AND NOT a.attisdropped
             WHERE c.relnamespace='public'::regnamespace AND c.relkind='r'
             ORDER BY c.relname,a.attnum"""):
        identifier(name)
        # PostgreSQL reconstructs stored columns, e.g. the memory search vector.
        fields.setdefault(name, []).append([column, t, bool(generated)])
    sequences = [
        s
        for (s,) in c.execute("""SELECT relname FROM pg_class
        WHERE relnamespace='public'::regnamespace AND relkind='S' ORDER BY relname""")
    ]
    return dict(
        version=list(version),
        extensions=[list(x) for x in extensions],
        tables=fields,
        sequences=sequences,
    )


def settings(c):
    c.execute("""SET LOCAL timezone='UTC'; SET LOCAL datestyle='ISO, YMD';
                SET LOCAL intervalstyle='postgres'; SET LOCAL bytea_output='hex';
                SET LOCAL extra_float_digits=3; SET LOCAL statement_timeout='5min';
                SET LOCAL search_path=public; SET LOCAL standard_conforming_strings=on""")


def sequence_values(c, names):
    return {
        name: list(
            c.execute(
                sql.SQL("SELECT last_value,is_called FROM {}").format(identifier(name))
            ).fetchone()
        )
        for name in names
    }


def export_table(c, name, fields, path=None, *, target=None):
    # Sort by the full row to include tables without keys. The digest covers
    # the exact COPY representation including NULL and embedded line breaks.
    columns = sql.SQL(",").join(sql.Identifier("x", col) for col, _, gen in fields if not gen)
    query = sql.SQL("""COPY (SELECT {} FROM {} x ORDER BY to_jsonb(x)::text COLLATE "C")
                    TO STDOUT WITH (FORMAT text,ENCODING 'UTF8')""").format(
        columns, identifier(name)
    )
    digest = hashlib.sha256()
    length = 0
    stream = None
    try:
        if path is not None:
            stream = os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb")
        with c.copy(query) as source:
            for block in source:
                length += len(block)
                digest.update(block)
                if stream is not None:
                    stream.write(block)
                if target is not None:
                    target.write(block)
        return dict(bytes=length, digest=digest.hexdigest(), rows=c.rowcount)
    finally:
        if stream is not None:
            stream.close()


def capture(db, key, dest: Path):
    dest.mkdir(mode=0o700)
    with db.cursor(row_factory=tuple_row) as c:
        settings(c)
        check(c.execute("SHOW transaction_isolation").fetchone() == ("repeatable read",))
        check(c.execute("SHOW transaction_read_only").fetchone() == ("on",))
        layout = schema(c)
        kind = CONTROL if key == CONTROL else "company"
        tables = {
            name: export_table(c, name, layout["tables"][name], dest / (name + ".copy"))
            for name in layout["tables"]
        }
        # Sequences are not MVCC data. Read them after all rows, never before.
        return dict(
            revision=[list(r) for r in stamp(kind)],
            layout=layout,
            tables=tables,
            sequences=sequence_values(c, layout["sequences"]),
        )


def verify_files(folder: Path, meta):
    directory(folder)
    expected = {k + ".copy" for k in meta["tables"]}
    check(set(p.name for p in folder.iterdir()) == expected)
    for name, record in meta["tables"].items():
        identifier(name)
        p = folder / (name + ".copy")
        check(regular(p) == record["bytes"])
        with p.open("rb") as f:
            check(hashlib.file_digest(f, "sha256").hexdigest() == record["digest"])


def check_links(c):
    # Recheck all foreign keys with fresh validation against the trusted
    # schema, after the bulk import of cycles with user triggers disabled.
    references = c.execute("""SELECT relname,pg_get_constraintdef(k.oid),convalidated
        FROM pg_constraint k JOIN pg_class t ON k.conrelid=t.oid
        WHERE k.contype='f' AND t.relnamespace='public'::regnamespace""").fetchall()
    for table, definition, valid in references:
        check(valid)
        c.execute(
            sql.SQL("ALTER TABLE {} ADD CONSTRAINT restored_check {}").format(
                identifier(table), sql.SQL(definition)
            )
        )
        c.execute(
            sql.SQL("ALTER TABLE {} DROP CONSTRAINT restored_check").format(identifier(table))
        )


def load(c, folder, meta):
    # Only for the brand-new, non-operational target created by quarantine.
    settings(c)
    layout = schema(c)
    check(layout == meta["layout"] and set(meta["tables"]) == set(layout["tables"]))
    check(set(layout["sequences"]) == set(meta["sequences"]))
    verify_files(folder, meta)
    c.execute(sql.SQL("TRUNCATE {}").format(sql.SQL(",").join(map(identifier, layout["tables"]))))
    c.execute("SET LOCAL session_replication_role=replica")
    for name in layout["tables"]:
        query = sql.SQL("COPY {} FROM STDIN WITH (FORMAT text,ENCODING 'UTF8')").format(
            identifier(name)
        )
        with (folder / (name + ".copy")).open("rb") as f, c.copy(query) as target:
            while block := f.read(1024 * 1024):
                target.write(block)
    c.execute("SET LOCAL session_replication_role=origin")
    check_links(c)
    for name, (value, called) in meta["sequences"].items():
        c.execute("SELECT setval(%s::regclass,%s,%s)", ("public." + name, value, called))
    check(sequence_values(c, layout["sequences"]) == meta["sequences"])
    for name in layout["tables"]:
        check(export_table(c, name, layout["tables"][name]) == meta["tables"][name])
