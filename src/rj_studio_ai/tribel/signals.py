"""Low-cardinality health exchange. This file is the only input to the independent mailer."""

import os
import tempfile
from typing import Annotated, Literal

from pydantic import Field

from rj_studio_ai.livia_pg.identity import Form

from . import maintenance
from .archive_data import check
from .storage import directory, private
from .transition import Digest

Group = Literal[
    "system",
    "monitor",
    "calendar",
    "registration",
    "custody",
    "channels",
    "conversation",
    "models",
    "capacity",
    "notifications",
    "other",
]
Count = Annotated[int, Field(ge=1, le=1000000)]
CATEGORIES = {
    "observer": "system",
    "edge": "system",
    "database": "calendar",
    "provision": "registration",
    "restore": "custody",
    "backup": "custody",
    "custody": "custody",
    "worker": "channels",
    "channel": "channels",
    "authority": "channels",
    "delivery": "conversation",
    "effect": "conversation",
    "queue": "conversation",
    "service": "conversation",
    "model": "models",
    "tariff": "models",
    "storage": "capacity",
    "alert": "notifications",
}


class Pulse(Form):
    installation: Digest
    at: int = Field(gt=0)
    critical: dict[Group, Count]
    warning: dict[Group, Count]

    def summary(self):
        return dict(critical=sum(self.critical.values()), warning=sum(self.warning.values()))


class Status(Form):
    installation: Digest
    at: int = Field(gt=0)
    healthy: bool
    last_accepted: int | None = Field(default=None, gt=0)
    test_accepted: int | None = Field(default=None, gt=0)


def publish(folder, name, report):
    """One cooperating writer per private directory. Readers see old or complete."""
    directory(folder)
    check(folder.is_absolute() and folder.resolve() == folder)
    check((name, type(report)) in {("pulse.json", Pulse), ("status.json", Status)})
    replace(folder / name, report.model_dump_json().encode("ascii"))


def replace(path, raw):
    """Keep the existing complete state until the next one is on disk."""
    directory(path.parent)
    check(0 < len(raw) <= 65536)
    if os.path.lexists(path):
        private(path)
    fd, name = tempfile.mkstemp(prefix=".tmp-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        os.replace(name, path)
        maintenance.sync(path.parent)
    finally:
        if os.path.lexists(name):
            os.unlink(name)


def raw(folder, model):
    directory(folder)
    check(folder.is_absolute() and folder.resolve() == folder)
    name = {Pulse: "pulse.json", Status: "status.json"}[model]
    return private(folder / name)


def read(folder, model, instance, now):
    return decode(raw(folder, model), model, instance, now)


def decode(packet, model, instance, now):
    result = model.model_validate_json(packet)
    check(result.installation == instance and 0 <= now - result.at <= 150)
    if model == Status:
        check(all(not t or t <= result.at for t in (result.last_accepted, result.test_accepted)))
    return result


def report(db, instance, now):
    by_level = {"critical": {}, "warning": {}}
    for row in db.execute("""SELECT level,split_part(code,'.',1) AS prefix,count(*) AS n
                  FROM incidents WHERE resolved_at IS NULL GROUP BY level,prefix"""):
        key = CATEGORIES.get(row["prefix"], "other")
        levels = by_level[row["level"]]
        levels[key] = levels.get(key, 0) + row["n"]
    return Pulse(installation=instance, at=now, **by_level)
