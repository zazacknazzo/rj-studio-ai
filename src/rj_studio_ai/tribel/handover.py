"""Fetch with Restic in one process. Verify and restore on a networkless machine."""

import hashlib
import os
import stat
from contextlib import contextmanager
from datetime import UTC, datetime
from time import monotonic

from rj_studio_ai.livia_pg import cluster
from rj_studio_ai.livia_pg.identity import Form, Key

from . import archive, quarantine
from .archive_data import check, durable, outside
from .storage import directory
from .transition import Digest
from .vault import reference


class Selection(Form):
    installation: Digest
    snapshot: Digest
    tenant: Key | None = None


def fetch(vault, choice, escrow, exchange):
    """Never run in the working installation. The private exchange holds decoded data."""
    start = datetime.now(UTC)
    outside(exchange)
    check(
        exchange.is_absolute() and exchange.resolve() == exchange and not os.path.lexists(exchange)
    )
    directory(exchange.parent)
    vault.separate(exchange, escrow)
    key, instance = archive.custody(escrow)
    check(instance == choice.installation)
    exchange.mkdir(mode=0o700)
    folder = vault.download(exchange, archive.tag(instance), choice.snapshot, tenant=choice.tenant)
    check(folder == exchange / "restored")
    index, plan = archive.inspect(folder, key, choice.tenant)
    check(index["instance"] == instance)
    evidence = dict(
        choice=choice.model_dump(),
        requested=start.isoformat(),
        index=hashlib.sha256((folder / "index.json").read_bytes()).hexdigest(),
        external=vault.external,
        repository=archive.repository_seal(key, vault, exchange),
    )
    durable(exchange / "ready.json", archive.signed(key, "exchange", evidence))
    return dict(databases=len(plan), partial=choice.tenant is not None, prepared=True)


def verify(exchange, choice, escrow):
    outside(exchange)
    check(exchange.is_absolute() and exchange.resolve() == exchange)
    directory(exchange)
    check({p.name for p in exchange.iterdir()} == {"restored", "ready.json"})
    check(not escrow.resolve().is_relative_to(exchange))
    key, instance = archive.custody(escrow)
    check(instance == choice.installation)
    evidence = archive.verify(key, "exchange", exchange / "ready.json")
    check(evidence["choice"] == choice.model_dump())
    folder = exchange / "restored"
    index, plan = archive.inspect(folder, key, choice.tenant)
    check(hashlib.sha256((folder / "index.json").read_bytes()).hexdigest() == evidence["index"])
    check(index["instance"] == instance and type(evidence["external"]) is bool)
    elapsed = (datetime.now(UTC) - datetime.fromisoformat(evidence["requested"])).total_seconds()
    check(elapsed >= 0)
    return (
        folder,
        key,
        index,
        plan,
        dict(
            snapshot=choice.snapshot,
            partial=choice.tenant is not None,
            repository=reference(evidence["repository"]),
            external=evidence["external"],
        ),
        elapsed,
    )


@contextmanager
def socket_only(folder, port):
    check(folder.is_absolute() and folder.resolve() == folder and 1 <= port <= 65535)
    directory(folder)
    point = folder / f".s.PGSQL.{port}"
    check(stat.S_ISSOCK(point.lstat().st_mode))
    before = cluster.LOCAL
    cluster.LOCAL = dict(host=str(folder), port=port, connect_timeout=4, sslmode="disable")
    try:
        yield
    finally:
        cluster.LOCAL = before


def recover(choice, escrow, exchange, target, *, socket, port):
    check(not target.resolve().is_relative_to(exchange.resolve()))
    folder, key, index, plan, source, elapsed = verify(exchange, choice, escrow)
    with socket_only(socket, port):
        tick = monotonic() - elapsed
        quarantine.destination(target)
        return quarantine.rebuild_cluster(target, folder, key, index, plan, source, tick)
