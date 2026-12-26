"""Synthetic cutover exercise only. No external service, file reader, or customer data."""

from collections import Counter
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import dataclass
from uuid import uuid4


@dataclass(frozen=True)
class Entry:
    day: str
    customer: str | None
    # Staff ID, service ID, start, end and cents. A block has one span and no service.
    stages: tuple
    status: str
    note: str

    def command(self):
        if self.status == "blocked":
            ((staff, _, start, end, _),) = self.stages
            return dict(
                op="block", day=self.day, staff=staff, start=start, end=end, reason=self.note
            )
        return dict(
            op="visit",
            day=self.day,
            customer=self.customer,
            status=self.status,
            note=self.note,
            items=[dict(staff=s, service=k, start=a) for s, k, a, _, _ in self.stages],
        )


def extract(snapshot, keys):
    """Read back the application, including unexpected, cancelled and post-cutover entries."""
    records = {}
    for row in snapshot["visits"]:
        ref = keys.get(row["id"], "new-" + row["id"])
        stages = tuple(
            (i["staff"], i["service"], i["start"], i["end"], i["cents"]) for i in row["items"]
        )
        records[ref] = Entry(row["day"], row["customer"], stages, row["status"], row["note"])
    for row in snapshot["blocks"]:
        ref = keys.get(row["id"], "new-" + row["id"])
        span = (row["staff"], None, row["start"], row["end"], 0)
        records[ref] = Entry(row["day"], None, (span,), "blocked", row["reason"])
    if len(records) != len(snapshot["visits"]) + len(snapshot["blocks"]):
        raise ValueError("Identificadores de destino em conflito")
    return records


def index(rows):
    result = {}
    for ref, row in rows:
        if ref in result or row in result.values():
            raise ValueError("Possível duplicata. Conferir a origem.")
        result[ref] = row
    return result


def by_staff(rows):
    totals = Counter()
    for row in rows.values():
        for staff, _, begin, end, _ in row.stages:
            totals[staff, row.status] += end - begin
    return totals


class Trial:
    """One isolated TestClient is the only writer. The source is a reviewed fictional list."""

    def __init__(self, client, store):
        if not store.manual_only or store.running or store.interactive:
            raise ValueError("A transição só pode usar uma cópia manual sem adaptador.")
        self.c = client
        self.store = store
        self.keys = {}
        self.source = {}
        self.authority = "source"
        self.store.own_agenda = False

    def change(self, rows):
        if self.authority != "source":
            raise PermissionError("Origem fechada.")
        self.source = index(rows)

    @contextmanager
    def stage(self):
        # Maintenance window. No web server, other session or customer-facing writer.
        if self.authority != "source" and self.authority != "paused":
            raise PermissionError("Preparação indisponível após a virada.")
        previous = self.authority
        self.authority = "import"
        self.store.own_agenda = True
        try:
            yield
        finally:
            self.store.own_agenda = False
            self.authority = previous

    def write(self, key, **command):
        response = self.c.post("/api/agenda", json=dict(key=key, **command))
        response.raise_for_status()
        return response.json()["result"]["id"]

    def load(self, manifest):
        with self.stage():
            if manifest.keys() - self.source.keys():
                raise ValueError("Registro ausente. Não inferir cancelamento.")
            for ref, original in (self.source | manifest).items():
                dest = self.write(f"rehearsal53/{ref}/1", **original.command())
                if self.keys.setdefault(dest, ref) != ref:
                    raise ValueError("Vínculo ambíguo.")
                current = self.source[ref]
                if current == original:
                    continue
                correction = (
                    dict(op="status", status="cancelled")
                    if current.status == "cancelled"
                    else current.command()
                )
                self.write(f"rehearsal53/{ref}/2", id=dest, version=1, **correction)

    def snapshot(self):
        response = self.c.get("/api/agenda")
        response.raise_for_status()
        return extract(response.json(), self.keys)

    def freeze(self):
        self.store.own_agenda = False
        self.authority = "paused"

    def release(self, side):
        if self.authority != "paused" or side not in {"source", "internal"}:
            raise PermissionError("Congele as duas agendas primeiro.")
        actual = self.snapshot()
        if not actual or by_staff(self.source) != by_staff(actual) or actual != self.source:
            raise ValueError("Diferenças pendentes.")
        self.authority = side
        self.store.own_agenda = side == "internal"

    def return_changes(self, reviewed):
        if self.authority != "paused" or reviewed != self.snapshot():
            raise PermissionError("Conferência desatualizada ou escrita aberta.")
        if self.source.keys() - reviewed.keys():
            raise ValueError("Registro ausente. Conferir antes da volta.")
        delta = {ref: v for ref, v in reviewed.items() if self.source.get(ref) != v}
        self.source = index((self.source | deepcopy(delta)).items())
        return len(delta)


def exercise(c, store, hair, nail, day, customer):
    """The following values stand in for a human-reviewed record, not an export schema."""
    from dataclasses import replace

    import pytest

    trial = Trial(c, store)
    combo = Entry(
        day,
        customer,
        ((hair, "cut", 480, 525, 9500), (nail, "nail", 525, 555, 4000)),
        "booked",
        "Sinal informado na origem de R$ 25,00",
    )
    cut = Entry(day, customer, ((hair, "cut", 600, 645, 9500),), "booked", "Sem sinal")
    block = Entry(day, None, ((nail, None, 900, 945, 0),), "blocked", "Intervalo")
    rows = [("composta", combo), ("simples", cut), ("pausa", block)]
    for duplicate in [("simples", combo), ("outra", cut)]:
        with pytest.raises(ValueError, match="duplicata"):
            trial.change([*rows, duplicate])
    trial.change(rows)
    baseline = trial.source.copy()
    trial.load(baseline)
    assert trial.snapshot() == baseline
    # Reconstruct the mapping from the original commands and their durable receipts.
    trial.keys.clear()
    trial.load(baseline)
    assert trial.snapshot() == baseline
    assert c.post("/api/agenda", json=dict(key=uuid4().hex, **cut.command())).status_code == 409
    with pytest.raises(PermissionError):
        trial.release("internal")
    # The source still accepts edits while the staged book stays closed.
    moved = replace(combo, stages=((hair, "cut", 795, 840, 9500), (nail, "nail", 840, 870, 4000)))
    cancelled = replace(cut, status="cancelled")
    added = replace(cut, stages=((nail, "nail", 975, 1005, 4000),))
    revisions = [("composta", moved), ("simples", cancelled), ("pausa", block), ("recente", added)]
    trial.change(revisions[1:])
    with pytest.raises(ValueError, match="ausente"):
        trial.load(baseline)
    assert trial.snapshot() == baseline and not store.own_agenda
    trial.change(revisions)
    trial.freeze()
    with pytest.raises(ValueError, match="Diferenças"):
        trial.release("internal")
    trial.load(baseline)
    trial.load(baseline)
    reviewed = trial.snapshot()
    assert reviewed == dict(revisions)
    with store._connect() as db:
        assert db.execute(
            "SELECT count(*) FROM agenda_receipts WHERE operation LIKE ?", ("rehearsal53/%",)
        ).fetchone() == (6,)
    for mismatch in [
        replace(moved, note="Sem sinal"),
        replace(moved, stages=(moved.stages[0], (nail, "nail", 840, 860, 4000))),
    ]:
        trial.source["composta"] = mismatch
        with pytest.raises(ValueError, match="Diferenças"):
            trial.release("internal")
    trial.source["composta"] = moved
    trial.release("internal")
    with pytest.raises(PermissionError):
        trial.change(rows)
    with pytest.raises(PermissionError), trial.stage():
        pytest.fail("A origem foi reaberta indevidamente.")
    # Ordinary appointment creation, rescheduling and staff block after the switch.
    new = replace(cut, stages=((hair, "cut", 630, 675, 9500),), note="Sinal informado de R$ 10,00")
    trial.write(uuid4().hex, **new.command())
    booking = next(k for k, v in trial.keys.items() if v == "composta")
    trial.write(uuid4().hex, id=booking, version=2, **combo.command())
    pause = replace(block, stages=((hair, None, 990, 1020, 0),))
    trial.write(uuid4().hex, **pause.command())
    trial.freeze()
    with pytest.raises(PermissionError):
        trial.return_changes(reviewed)
    with pytest.raises(ValueError, match="Diferenças"):
        trial.release("source")
    rollback = trial.snapshot()
    assert rollback["composta"] == combo and rollback["simples"] == cancelled
    assert new in rollback.values() and pause in rollback.values()
    assert trial.return_changes(rollback) == 3
    assert trial.return_changes(rollback) == 0
    trial.release("source")
    assert trial.source == rollback
    assert c.post("/api/agenda", json=dict(key=uuid4().hex, **new.command())).status_code == 409
    totals = by_staff(trial.source)
    assert totals == {
        (hair, "booked"): 90,
        (hair, "cancelled"): 45,
        (hair, "blocked"): 30,
        (nail, "booked"): 60,
        (nail, "blocked"): 45,
    }
    return len(rollback)
