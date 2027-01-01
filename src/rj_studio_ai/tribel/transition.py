"""Independent decisions for the cold cut. Never thaw an origin, switch DNS or send."""

import hashlib
import os
import re
from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import uuid4

from nacl.signing import SigningKey, VerifyKey
from psycopg.rows import dict_row
from pydantic import Field, TypeAdapter

from rj_studio_ai.livia_pg.identity import Form, Key

from . import archive_data, legacy_source, migration, observe, provision, source_files
from .archive_data import check
from .authority import canonical
from .storage import CONTROL, private

Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
STATES = {"staged": {"preview", "reverted"}, "preview": {"reverted", "released"}}


class HistoricalRequest(Form):
    installation: Digest
    tenant: Key
    command: Key
    operation: Literal["preview", "released", "reverted"]
    prior: Literal["staged", "preview"]
    ticket: Digest
    state: Digest
    operator: Digest
    issued: int = Field(gt=0)
    files: Digest
    baseline: Digest | None


class Request(HistoricalRequest):
    report: Digest


class Observation(Form):
    command: Key
    ticket: Digest
    revision: str = Field(pattern=r"^[a-f0-9]{40}$")
    anchor: Digest
    files: Digest
    observed: int = Field(gt=0)

    def seal(self):
        return hashlib.sha256(canonical([self.revision, self.anchor]).encode()).hexdigest()


class HistoricalConsent(Form):
    request: HistoricalRequest
    source: Observation | None
    retired: bool
    evidence: Digest
    signature: str = Field(pattern=r"^[a-f0-9]{128}$")


class Consent(HistoricalConsent):
    request: Request


def status_file(path):
    """A previous-format decision is evidence for status only, never a valid instruction."""
    return TypeAdapter(Consent | HistoricalConsent).validate_json(private(path))


def pin(store, public):
    """One-time trust anchor during cold initialization. Never a runtime argument."""
    migration.frozen(store)
    check(re.fullmatch(r"[0-9a-f]{64}", public))
    with provision.operator(store.root):
        check(not os.path.lexists(store.root / "upgrade.json"))
        archive_data.durable(store.root / "transition.pub", public.encode())


def material(packet, digest, source, retired):
    check(re.fullmatch(r"[0-9a-f]{64}", digest))
    check(type(retired) is bool and retired == (packet.operation == "released"))
    if source is not None:
        check(type(source) is Observation and packet.operation in {"preview", "released"})
        check(
            source.command == packet.command
            and source.ticket == packet.ticket
            and source.files == packet.files
        )
        check(0 <= source.observed - packet.issued <= 600)
    if retired:
        check(source is not None and source.seal() == packet.baseline)
    data = [packet.model_dump(), digest, source.model_dump() if source else None, retired]
    return b"Tribel V7 / witnessed transfer\n" + canonical(data).encode()


def sign(seed, packet, *, instance, tenant, operation, evidence, source=None, retired=False):
    """Offline workstation. Check the exact installation and action against the operator's file."""
    key = SigningKey(seed)
    check(type(packet) is Request and key.verify_key.encode().hex() == packet.operator)
    check(
        packet.installation == instance
        and packet.tenant == tenant
        and packet.operation == operation
    )
    check(operation in STATES[packet.prior])
    check(packet.report == evidence)
    signature = key.sign(material(packet, evidence, source, retired)).signature
    return Consent(
        request=packet, source=source, retired=retired, evidence=evidence, signature=signature.hex()
    )


def custody(store, db, staged, tenant):
    from . import pilot_exception

    permit = pilot_exception.verify(store, db, tenant, releasing=True)
    if permit:
        return {"no_recovery_accepted": permit.model_dump()}

    # A local capture, an extracted tenant or a recovery predating the import
    # cannot qualify as the proof of recovery of this destination.
    with db.cursor(row_factory=dict_row) as cur:
        verified = {
            item["component"]: item
            for item in observe.snapshot(cur, store, attestation=True)
            if item["component"] in {"restore", "backup"}
        }
    check(set(verified) == {"restore", "backup"})
    now = datetime.now(UTC)
    for item in verified.values():
        m = item["metrics"]
        check(item["health"] == "ok" and staged <= item["observed_at"] <= now)
        check(m.get("companies") == 1 and re.fullmatch(r"[0-9a-f]{64}", m.get("snapshot", "")))
        check(m["coverage"] == [store.digest("custody.company", tenant)])
        check(staged <= datetime.fromisoformat(m["started"]) <= item["observed_at"])
    return {k: v["metrics"] for k, v in verified.items()}


def condition(store, db, snap, operation, origin):
    from .command import encoded

    result = migration.staged(store, db, snap, allow_create=False)
    history = db.execute(
        """SELECT state,operation,proof,origin_seal FROM transition_events
                       WHERE tenant=%s ORDER BY id""",
        (snap.key,),
    ).fetchall()
    previous = history[-1][0] if history else "staged"
    check(operation in STATES.get(previous, ()))
    row = db.execute(
        """SELECT t.state,t.creator,t.revision,t.effective_revision,
        i.staged_at,p.verified_at FROM tenants t JOIN origin_imports i ON t.id=i.tenant
        JOIN principals p ON p.id=t.creator WHERE t.id=%s""",
        (snap.key,),
    ).fetchone()
    check(row and row[0] == ("trial" if previous == "preview" else "quarantine"))
    check(row[2:4] == ((2, 2) if previous == "preview" else (1, 1)))
    check(
        not db.execute(
            """SELECT 1 FROM tenants WHERE id<>%s
        UNION ALL SELECT 1 FROM channels UNION ALL SELECT 1 FROM invoices
        UNION ALL SELECT 1 FROM model_reservations LIMIT 1""",
            (snap.key,),
        ).fetchone()
    )
    subjects = db.execute(
        """SELECT p.id,p.google_sub,(p.verified_at IS NOT NULL)
        FROM memberships m JOIN principals p ON p.id=m.principal
        WHERE m.tenant=%s ORDER BY p.id""",
        (snap.key,),
    ).fetchall()
    proof = {}
    baseline = history[-1][3] if history else None
    if operation == "released":
        check(baseline is not None)
        check(
            row[5]
            and db.execute(
                """SELECT 1 FROM admin_events WHERE tenant=%s
               AND actor=%s AND event='migration.viewed' AND at>=%s""",
                (snap.key, row[1], row[4]),
            ).fetchone()
        )
        proof = custody(store, db, row[4], snap.key)
    return dict(
        installation=store.instance,
        tenant=snap.key,
        operation=operation,
        prior=previous,
        ticket=result["proof"],
        report=hashlib.sha256(encoded(result)).hexdigest(),
        files=source_files.package(
            origin.access,
            origin.profile,
            origin.channels,
            store.instance,
            physical=snap.seals.get("physical"),
        ),
        baseline=baseline,
        operator=private(store.root / "transition.pub").decode(),
        state=store.digest("v7-transfer", canonical([history, subjects, proof])),
    )


def seconds(db):
    return db.execute("SELECT floor(extract(epoch FROM clock_timestamp()))::bigint").fetchone()[0]


def request(store, origin, operation):
    with (
        provision.operator(store.root),
        legacy_source.open_source(origin) as snap,
        migration.target(store, CONTROL, snap) as db,
    ):
        context = condition(store, db, snap, operation, origin)
        return Request(**context, command=uuid4().hex, issued=seconds(db))


def verify_decision(store, decision, *, status=False):
    historical = type(decision) is HistoricalConsent and type(decision.request) is HistoricalRequest
    check(
        (type(decision) is Consent and type(decision.request) is Request) or status and historical
    )
    form = decision.request
    pinned = private(store.root / "transition.pub").decode()
    check(pinned == form.operator and form.installation == store.instance)
    signature = bytes.fromhex(decision.signature)
    VerifyKey(bytes.fromhex(pinned)).verify(
        material(form, decision.evidence, decision.source, decision.retired), signature
    )
    if not historical:
        check(form.report == decision.evidence)
    return pinned, signature


def receipt(store, decision):
    """Check a signed command after an uncertain CLI result. Never repeat an operation."""
    from .maintenance import inspect

    _, signature = verify_decision(store, decision, status=True)
    form = decision.request
    with inspect(store, CONTROL) as db:
        row = db.execute(
            """SELECT tenant,state,proof, id=(SELECT max(id)
                   FROM transition_events WHERE tenant=%s) AS latest
                   FROM transition_events WHERE operation=%s""",
            (form.tenant, form.command),
        ).fetchone()
        if row:
            check(
                row["tenant"] == form.tenant
                and row["state"] == form.operation
                and row["proof"] == hashlib.sha256(signature).hexdigest()
            )
        result = dict(
            applied=bool(row), latest=bool(row and row["latest"]), operation=form.operation
        )
        if type(decision) is HistoricalConsent:
            result["previous_format"] = True
        return result


def apply(store, origin, decision):
    pinned, signature = verify_decision(store, decision)
    form = decision.request
    with (
        provision.operator(store.root),
        legacy_source.open_source(origin) as snap,
        migration.target(store, CONTROL, snap) as db,
    ):
        state = condition(store, db, snap, form.operation, origin)
        check(form.model_dump(exclude={"command", "issued"}) == state)
        check(0 <= seconds(db) - form.issued <= 600)
        if decision.source:
            check(decision.source.observed <= seconds(db))
        check(private(store.root / "transition.pub").decode() == pinned)
        # Reauthenticate everyone after viewing. Do not copy or prolong a challenge.
        db.execute("DELETE FROM sessions")
        db.execute("DELETE FROM challenges")
        db.execute(
            """INSERT INTO transition_events(tenant,operation,state,proof,origin_seal)
             VALUES (%s,%s,%s,%s,%s)""",
            (
                snap.key,
                form.command,
                form.operation,
                hashlib.sha256(signature).hexdigest(),
                decision.source.seal() if decision.source else None,
            ),
        )
        next_state = "quarantine" if form.operation == "reverted" else "trial"
        db.execute(
            """UPDATE tenants SET revision=revision+1,
             effective_revision=effective_revision+1,state=%s,
             provisioned_at=CASE WHEN %s THEN now() END WHERE id=%s""",
            (next_state, form.operation == "released", snap.key),
        )
        migration.operator_record(db, snap.key, form.operation)
        if form.operation == "released":
            at = db.execute(
                "SELECT staged_at FROM origin_imports WHERE tenant=%s", (snap.key,)
            ).fetchone()[0]
            proof = custody(store, db, at, snap.key)
            if "no_recovery_accepted" in proof:
                from . import pilot_exception

                pilot_exception.activate_free(db, snap.key)
                next_state = "active"
        check(0 <= seconds(db) - form.issued <= 600)
        return dict(operation=form.operation, state=next_state, traffic=False)
