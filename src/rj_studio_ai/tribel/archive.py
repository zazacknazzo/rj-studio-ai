"""Online capture with independent, signed database manifests. No message authority."""

import fcntl
import hashlib
import hmac
import json
import os
import re
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from nacl.secret import Aead
from psycopg.types.json import Jsonb

from rj_studio_ai.livia_pg import driver

from . import archive_data as content
from . import observe, provision
from .archive_data import check, regular, write
from .storage import CONTROL, derive, directory, private, stamp
from .vault import reference

FORMAT = 2


def canonical(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def signature(key, prefix, data):
    return hmac.digest(key, prefix.encode() + b"\0" + canonical(data), "sha256").hex()


def signed(key, prefix, data):
    return canonical(dict(payload=data, signature=signature(key, prefix, data)))


def verify(key, prefix, path):
    check(0 < regular(path) <= 4 * 1024 * 1024)
    document = json.loads(path.read_bytes())
    data = document["payload"]
    check(hmac.compare_digest(document["signature"], signature(key, prefix, data)))
    return data


def tag(instance):
    return "tribel-v7-" + reference(instance)[:24]


def custody(path):
    key = private(path)
    check(len(key) == Aead.KEY_SIZE)
    return key, hmac.digest(key, b"instance\0v7", "sha256").hex()


def coverage(store, keys):
    return sorted(store.digest("custody.company", key) for key in keys if key != CONTROL)


def attested(key, component, metrics):
    check(component in {"backup", "restore"})
    return dict(metrics, auth=signature(key, component, metrics))


def verified_health(store, row):
    """Authenticate the exact capture or the original complete restoration receipt."""
    if store is None:
        return False
    try:
        key, instance = custody(store.root / "key")
        data = dict(row["metrics"])
        component = row["component"]
        token = data.pop("auth")
        check(component in {"backup", "restore"})
        check(hmac.compare_digest(signature(key, component, data), token))
        check(data["instance"] == store.instance == instance and data["format"] == FORMAT)
        check(data["schema"] == schema_id() and data["external"] is True)
        reference(data["repository"])
        reference(data["snapshot"])
        fingerprint = data["coverage"]
        check(
            type(fingerprint) is list
            and len(fingerprint) == data["companies"]
            and len(fingerprint) <= 10000
        )
        check(all(reference(v) for v in fingerprint) and fingerprint == sorted(set(fingerprint)))
        start = datetime.fromisoformat(data["started"])
        at = row["observed_at"]
        check(start <= at <= datetime.now(UTC))
        if component == "restore":
            check(data["quarantined"] is True and data["partial"] is False)
            check(
                at == datetime.fromisoformat(data["verified_at"]) and 0 <= data["seconds"] <= 7200
            )
        else:
            check(at == start and 0 <= data["seconds"] <= 900)
        return True
    except (KeyError, TypeError, ValueError, OSError, OverflowError):
        return False


def snapshot(store, folder):
    start = datetime.now(UTC)
    private_key, instance = custody(store.root / "key")
    check(instance == store.instance)
    seals = {}

    def save(conn, key):
        sub = folder / key
        sub.mkdir(mode=0o700)
        data = content.capture(conn, key, sub / "data")
        raw = canonical(data)
        write(sub / "metadata.json", raw)
        seals[key] = hashlib.sha256(raw).hexdigest()

    with provision.operator(store.root):
        with store.control(snapshot=True) as db:
            entries = db.execute("SELECT id,state FROM tenants ORDER BY id").fetchall()
            # A pending job may already have created a database before the
            # administrative commit. Never omit such a directory silently.
            keys = {r["id"] for r in entries if r["state"] != "pending"}
            check(keys == {p.name for p in (store.root / "companies").iterdir()})
            save(db, CONTROL)
        for key in sorted(keys):
            with store.company(key) as business:
                save(business, key)
        check(store.available())
        check(custody(store.root / "key")[1] == instance)
        end = datetime.now(UTC)
        check(start <= end)
        data = dict(
            format=FORMAT,
            schema=schema_id(),
            instance=instance,
            started=start.isoformat(),
            finished=end.isoformat(),
            databases=seals,
        )
        write(folder / "index.json", signed(private_key, "archive", data))
    return data


class Busy(BlockingIOError):
    """No upload or external effect has been attempted."""


def backup(store, vault, spool):
    # Keep a second backup from taking over the proof while an older upload
    # is still outstanding. Do not block tenant creation during network I/O.
    with os.fdopen(os.open(store.root / "key", os.O_NOFOLLOW | os.O_RDONLY), "rb") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Busy from None
        return capture_and_save(store, vault, spool)


def capture_and_save(store, vault, spool):
    try:
        directory(spool)
        content.outside(spool, store.root)
        vault.separate(spool, store.root)
        with TemporaryDirectory(dir=spool) as staging:
            folder = Path(staging)
            try:
                index = snapshot(store, folder)
            except provision.Busy:
                raise Busy from None
            stats = vault.save(folder, tag(store.instance))
            repository = repository_id(store, vault, folder)
        started = datetime.fromisoformat(index["started"])
        seconds = (datetime.now(UTC) - started).total_seconds()
        check(seconds >= 0)
        summary = dict(
            **stats,
            instance=store.instance,
            format=FORMAT,
            companies=len(index["databases"]) - 1,
            coverage=coverage(store, index["databases"]),
            seconds=round(seconds, 3),
            started=index["started"],
            external=vault.external,
            schema=schema_id(),
            repository=repository,
        )
        with store.control() as db:
            # Never report a local-only copy as external protection. Base age on
            # the oldest transaction, not the moment the upload finished.
            db.execute(
                """INSERT INTO heartbeat AS h(component,health,metrics,observed_at)
                VALUES('backup',%s,%s,%s) ON CONFLICT(component) DO UPDATE SET
                health=excluded.health,metrics=excluded.metrics,observed_at=excluded.observed_at
                WHERE h.observed_at<=excluded.observed_at""",
                (
                    "ok" if vault.external and seconds <= 900 else "degraded",
                    Jsonb(attested(custody(store.root / "key")[0], "backup", summary)),
                    started,
                ),
            )
            observe.signal(db, "backup.failed", issue=False)
            observe.signal(db, "backup.busy", issue=False)
        return summary
    except Busy:
        raise
    except Exception:
        with store.control() as db:
            db.execute("UPDATE heartbeat SET health='degraded' WHERE component='backup'")
            observe.signal(db, "backup.failed")
        raise


def inspect(folder, key, tenant=None):
    directory(folder)
    index = verify(key, "archive", folder / "index.json")
    check(index["format"] == FORMAT and index["schema"] == schema_id())
    check(index["instance"] == hmac.digest(key, b"instance\0v7", "sha256").hex())
    check(
        datetime.fromisoformat(index["started"])
        <= datetime.fromisoformat(index["finished"])
        <= datetime.now(UTC) + timedelta(minutes=1)
    )
    data = index["databases"]
    check(CONTROL in data and len(data) <= 10001)
    check(all(k == CONTROL or re.fullmatch("[a-f0-9]{32}", k) for k in data))
    chosen = [tenant] if tenant is not None else sorted(data)
    check(
        set(chosen) <= set(data)
        and {p.name for p in folder.iterdir()} == set(chosen) | {"index.json"}
    )
    plan = {}
    for k in chosen:
        directory(folder / k)
        meta = folder / k / "metadata.json"
        check(0 < regular(meta) <= 4 * 1024 * 1024)
        raw = meta.read_bytes()
        check(hashlib.sha256(raw).hexdigest() == data[k])
        meta_record = plan[k] = json.loads(raw)
        kind = CONTROL if k == CONTROL else "company"
        check(meta_record["revision"] == [list(r) for r in stamp(kind)])
        check(set(p.name for p in (folder / k).iterdir()) == {"metadata.json", "data"})
        content.verify_files(folder / k / "data", meta_record)
    return index, plan


@contextmanager
def download(vault, snapshot_id, escrow, spool, *, tenant=None):
    directory(spool)
    content.outside(spool, escrow)
    vault.separate(spool, escrow)
    key, instance = custody(escrow)
    reference(snapshot_id)
    with TemporaryDirectory(dir=spool) as staging:
        folder = vault.download(Path(staging), tag(instance), snapshot_id, tenant=tenant)
        index, plan = inspect(folder, key, tenant)
        yield folder, key, index, plan


def record_drill(store, vault, receipt, spool):
    """Import a signed result, never treat a single extracted tenant as a full drill."""
    directory(spool)
    content.outside(spool, store.root, receipt)
    vault.separate(spool, store.root, receipt)
    material, instance = custody(store.root / "key")
    data = verify(material, "restore", receipt)
    check(data["instance"] == instance == store.instance and data["quarantined"] is True)
    check(data["format"] == FORMAT and data["partial"] is False)
    check(data["schema"] == schema_id() and data["external"] is vault.external)
    verified = datetime.fromisoformat(data["verified_at"])
    start = datetime.fromisoformat(data["started"])
    check(start <= verified <= datetime.now(UTC) and 0 <= data["seconds"] <= 7200)
    with TemporaryDirectory(dir=spool) as temp:
        check(data["repository"] == repository_id(store, vault, Path(temp)))
        vault.resolve(tag(instance), data["snapshot"], Path(temp))
    external = vault.external
    measured = dict(
        verified_at=data["verified_at"],
        started=data["started"],
        snapshot=data["snapshot"],
        companies=data["companies"],
        seconds=data["seconds"],
        external=external,
        repository=data["repository"],
        schema=data["schema"],
    )
    with store.control() as db:
        db.execute(
            """INSERT INTO heartbeat AS h(component,health,metrics,observed_at)
                 VALUES('restore',%s,%s,%s) ON CONFLICT(component) DO UPDATE SET
                 health=excluded.health,metrics=excluded.metrics,observed_at=excluded.observed_at
                 WHERE h.observed_at<excluded.observed_at""",
            (
                "ok" if external else "degraded",
                Jsonb(attested(material, "restore", data)),
                verified,
            ),
        )
    return measured


def schema_id():
    core = [r[:2] for r in driver.revisions()]
    return hashlib.sha256(canonical([stamp(CONTROL), stamp("company"), core])).hexdigest()


def repository_id(store, vault, cwd):
    return repository_seal(private(store.root / "key"), vault, cwd)


def repository_seal(key, vault, cwd):
    data = json.loads(vault._run("cat", "config", cwd=cwd, timeout=120))
    return derive(key, "repository", vault.repository + "\0" + reference(data["id"]))
