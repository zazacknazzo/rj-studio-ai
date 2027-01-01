"""Separate signed acceptance of missing recovery for one witnessed legacy import."""

import hashlib
from typing import Literal

from nacl.signing import SigningKey, VerifyKey
from psycopg.rows import dict_row
from pydantic import Field

from rj_studio_ai.livia_pg.identity import Form, Key

from .archive_data import check
from .authority import canonical
from .storage import private

LIMIT = 30_000_000
# Only this deployment has a second, independent offline risk key.
PILOT = "646285dfad01f6b147fdeac13a7af05fe73faef131f00a3c4b4dfdf6a153905c"


class Acceptance(Form):
    installation: str = Field(pattern=r"^[0-9a-f]{64}$")
    tenant: Key
    ticket: str = Field(pattern=r"^[0-9a-f]{64}$")
    line: str = Field(pattern=r"^[0-9a-f]{64}$")
    baseline: str = Field(pattern=r"^[0-9a-f]{64}$")
    scope: Literal["free-pilot-and-first-line-without-recovery"]
    issued: int = Field(gt=0)
    until: int = Field(gt=0)

    def message(self):
        return (
            b"Tribel V7 / explicit pilot recovery risk v1\n" + canonical(self.model_dump()).encode()
        )


class Permit(Form):
    issuer: str = Field(pattern=r"^[0-9a-f]{64}$")
    acceptance: Acceptance
    signature: str = Field(pattern=r"^[a-f0-9]{128}$")


def issue(seed, acceptance):
    """Offline only. This is not a receipt, a channel grant or a cut decision."""
    return Permit(
        issuer=SigningKey(seed).verify_key.encode().hex(),
        acceptance=acceptance,
        signature=SigningKey(seed).sign(acceptance.message()).signature.hex(),
    )


def verify(store, db, tenant, *, releasing):
    path = store.root / "pilot-risk.json"
    try:
        path.lstat()
    except FileNotFoundError:
        return None
    permit = Permit.model_validate_json(private(path))
    a = permit.acceptance
    if a.tenant != tenant:
        return None
    check(a.installation == store.instance)
    public = bytes.fromhex(permit.issuer)
    check(hashlib.sha256(public).hexdigest() == PILOT)
    key = VerifyKey(public)
    key.verify(a.message(), bytes.fromhex(permit.signature))
    with db.cursor(row_factory=dict_row) as cur:
        row = cur.execute(
            """SELECT i.proof,i.line,i.cap,p.origin_seal,
            EXTRACT(EPOCH FROM p.at)::bigint AS viewed,
            floor(extract(epoch FROM clock_timestamp()))::bigint AS clock,
            r.origin_seal AS released FROM origin_imports i
            JOIN transition_events p ON p.tenant=i.tenant AND p.state='preview'
            LEFT JOIN transition_events r ON r.tenant=i.tenant AND r.state='released'
            WHERE i.tenant=%s AND NOT EXISTS (
              SELECT FROM transition_events WHERE tenant=i.tenant AND state='reverted')""",
            (tenant,),
        ).fetchone()
    check(row and row["proof"] == a.ticket and row["line"] == a.line and 0 < row["cap"] <= LIMIT)
    check(row["origin_seal"] == a.baseline)
    if not releasing:
        check(row["released"] == a.baseline)
    check(row["viewed"] - 1 <= a.issued <= row["clock"])
    check(a.issued < a.until <= a.issued + 31 * 86400)
    if row["clock"] >= a.until:
        return None
    if releasing:
        check(row["clock"] - a.issued <= 3600)
    return permit


def activate_free(db, tenant):
    """Only inside the signed release transaction. Never priced, sold or renewed."""
    from .policy import MODULES

    db.execute(
        """INSERT INTO plans(code,name,monthly_cents,cap_microbrl,modules,enabled)
        VALUES('piloto-rj','Piloto gratuito',NULL,%s,%s,true)""",
        (LIMIT, sorted(MODULES)),
    )
    row = db.execute(
        """UPDATE tenants SET state='active',plan='piloto-rj'
        WHERE id=%s AND state='trial' AND plan='sandbox' AND billing_anchor IS NULL
        AND next_plan IS NULL AND EXISTS(SELECT FROM transition_events
            WHERE tenant=%s AND state='released' AND origin_seal IS NOT NULL)
        RETURNING revision""",
        (tenant, tenant),
    ).fetchone()
    check(row)
    db.execute(
        """INSERT INTO commercial_history(actor,tenant,state,plan,revision,action)
         VALUES ('migration',%s,'active','piloto-rj',%s,'free_pilot')""",
        (tenant, row[0]),
    )
