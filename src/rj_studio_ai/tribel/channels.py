"""One primary number per business. A signed delivery test is never a sending permit."""

import json
import re
import secrets
from datetime import timedelta
from typing import Literal
from uuid import uuid4

from fastapi import HTTPException, Request
from pydantic import Field, SecretStr, model_validator

from rj_studio_ai.livia_pg.identity import Form
from rj_studio_ai.providers.ycloud import YCloudAPI, phone

from . import business, inbox, lab, observe
from .auth import throttle
from .contracts import Revision, invalid, stale
from .storage import event


class Registration(Form):
    number: str = Field(repr=False)
    verifier: str = Field(repr=False)
    waba: str = Field(pattern=r"^[0-9]{5,30}$", repr=False)
    api: SecretStr
    secret: SecretStr
    revision: Revision | None = None

    @model_validator(mode="after")
    def check(self):
        if phone(self.number) == phone(self.verifier):
            raise ValueError("Use outro telefone para a conferência.")
        for s in (self.api, self.secret):
            if not re.fullmatch(r"[\x21-\x7e]{16,500}", s.get_secret_value()):
                raise ValueError("Confira as credenciais.")
        if self.api == self.secret:
            raise ValueError("Use chaves diferentes.")
        return self

    def private(self):
        return json.dumps(
            dict(
                number=self.number,
                verifier=self.verifier,
                waba=self.waba,
                api=self.api.get_secret_value(),
                secret=self.secret.get_secret_value(),
            ),
            sort_keys=True,
            separators=(",", ":"),
        )


class Action(Form):
    action: Literal["request", "pause", "disconnect"]
    revision: Revision


def secret(store, row):
    return Registration(
        **json.loads(store.unseal("ycloud:" + row["tenant"] + ":" + row["id"], row["credentials"]))
    )


def audit(db, actor, line, action):
    db.execute(
        """INSERT INTO channel_audit(actor,tenant,action,channel,revision)
                  VALUES (%s,%s,%s,%s,%s)""",
        (actor, line["tenant"], action, line["id"], line["revision"]),
    )
    event(
        db,
        actor,
        "channel." + action,
        tenant=line["tenant"],
        target=line["id"],
        revision=line["revision"],
    )


def current(db, tenant, *, editing=False):
    query = "SELECT * FROM channels WHERE tenant=%s AND position=1 AND state<>'retired'"
    return db.execute(query + (" FOR UPDATE" if editing else ""), (tenant,)).fetchone()


def show(settings, row):
    result = dict(
        enabled=bool(settings.verify_accounts and settings.hook_origin), provider="YCloud"
    )
    if not row:
        return dict(result, state="empty")
    return dict(
        result,
        revision=row["revision"],
        state=row["state"],
        suffix=row["suffix"],
        url=(settings.hook_origin + "/v7/whatsapp/" + row["route"])
        if settings.hook_origin
        else None,
        confirmed=row["verified_at"],
        requested=row["requested_at"],
        activated=row["activated_at"] if row["state"] == "active" else None,
        expires=row["expires_at"],
        challengeUntil=row["challenge_until"],
    )


def register(directory, token, form, transport):
    from .heritage import line_id

    opts = directory.settings
    store = directory.store
    if not opts.verify_accounts or not opts.hook_origin:
        raise HTTPException(409, "Validação de linhas pendente de configuração pela Tribel.")
    with directory.access(token) as (db, m):
        m.require("inbox", owner=True)
        prior = db.execute(
            "SELECT line FROM origin_imports WHERE tenant=%s", (m.tenant,)
        ).fetchone()
        if prior and prior["line"] != line_id(store, m.tenant, form.number, form.waba):
            raise HTTPException(409, "Use o número e a conta empresarial conferidos na migração.")
        throttle(db, store, (("verify:" + m.tenant, 8, 3600),))
        row = current(db, m.tenant)
        if row and row["state"] != "awaiting":
            raise HTTPException(409, "Desconecte a linha anterior após conciliar o atendimento.")
        if (row or {}).get("revision") != form.revision:
            stale()
    try:
        YCloudAPI(form.api.get_secret_value(), client=transport).account(form.number, form.waba)
    except Exception:
        raise HTTPException(422, "Confira número, WABA, chave e coexistência na YCloud.") from None
    with directory.access(token) as (db, m):
        m.require("inbox", owner=True)
        db.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,725))", (m.tenant,))
        old = current(db, m.tenant, editing=True)
        if (old or {}).get("revision") != form.revision or (old and old["state"] != "awaiting"):
            stale()
        fingerprint = store.digest("ycloud-number", form.number)
        if db.execute(
            """SELECT 1 FROM channels WHERE phone_key=%s
                AND state NOT IN ('retired','awaiting')""",
            (fingerprint,),
        ).fetchone():
            raise HTTPException(409, "O número precisa de revisão antes da vinculação.")
        if old:
            retire(db, old, m.actor)
        channel = uuid4().hex
        challenge = "LIVIA " + secrets.token_hex(6).upper()
        line = db.execute(
            """INSERT INTO channels(id,tenant,position,state,route,phone_key,
                 suffix,credentials,challenge,challenge_until,revision)
             VALUES (%s,%s,1,'awaiting',%s,%s,%s,%s,%s,now()+interval '15 min',
                   coalesce((SELECT max(revision)+1 FROM channels WHERE tenant=%s),1))
             RETURNING *""",
            (
                channel,
                m.tenant,
                secrets.token_hex(32),
                fingerprint,
                form.number[-4:],
                store.seal("ycloud:" + m.tenant + ":" + channel, form.private()),
                store.digest("link-check:" + channel, challenge),
                m.tenant,
            ),
        ).fetchone()
        audit(db, m.actor, line, "registered")
        return dict(show(opts, line), challenge=challenge)


def retire(db, row, actor):
    updated = db.execute(
        """UPDATE channels SET state='retired',credentials=''::bytea,
          revision=revision+1,challenge=NULL,wake_at=NULL WHERE id=%s RETURNING *""",
        (row["id"],),
    ).fetchone()
    audit(db, actor, updated, "retired")


def policy(store, m, row, settings, boot):
    material = [
        store.instance,
        m.tenant,
        m.policy,
        m.revision,
        settings["revision"],
        row["id"],
        row["phone_key"],
        row["route"],
        m.cap,
        boot,
    ]
    return store.digest("operation-policy", json.dumps(material, separators=(",", ":")))


def interrupted(company, key):
    return company.execute(
        """SELECT 1 FROM whatsapp_jobs WHERE channel=%s AND
              state IN ('working','prepared','submitting','unknown')
        UNION ALL SELECT 1 FROM whatsapp_attempts a
           JOIN whatsapp_jobs j ON j.id=a.job
           WHERE j.channel=%s AND a.settled_at IS NULL LIMIT 1""",
        (key, key),
    ).fetchone()


def retain(store, db, line):
    # Even a database outage must not prevent immediate revocation in the directory.
    try:
        with store.company(line["tenant"], write=True) as company:
            inbox.hold_queue(company, line, "channel.closed")
        return True
    except Exception:
        observe.signal(db, "database.unavailable", tenant=line["tenant"])
        return False


def operate(directory, token, form):
    store = directory.store
    with directory.access(token) as (db, m):
        m.require("inbox" if form.action == "request" else None, owner=True)
        line = current(db, m.tenant, editing=True)
        if not line or line["revision"] != form.revision:
            stale()
        if (
            form.action != "pause"
            and db.execute(
                """SELECT 1 FROM model_costs WHERE tenant=%s AND
               channel=%s AND settled IS NULL LIMIT 1""",
                (m.tenant, line["id"]),
            ).fetchone()
        ):
            raise HTTPException(409, "Confira o consumo pendente do canal.")
        if form.action == "pause":
            if line["state"] not in ("active", "requested"):
                stale()
            updated = db.execute(
                """UPDATE channels SET state='paused',wake_at=NULL,
                    revision=revision+1 WHERE id=%s RETURNING *""",
                (line["id"],),
            ).fetchone()
            retain(store, db, line)
        elif form.action == "disconnect":
            from . import heritage

            if line["state"] in ("active", "requested"):
                invalid("Pause o canal primeiro.")
            with store.company(m.tenant, write=True) as company:
                if interrupted(company, line["id"]):
                    raise HTTPException(409, "Concilie os atendimentos pendentes primeiro.")
                if line.get("verified_at"):
                    heritage.remember(store, company, line, secret(store, line))
                inbox.hold_queue(company, line, "channel.closed")
            retire(db, line, m.actor)
            return show(directory.settings, None)
        else:
            if store.draining():
                raise HTTPException(
                    409, "Aguarde a conclusão da manutenção para solicitar a ativação."
                )
            if (
                m.state != "active"
                or m.cap <= 0
                or line["state"] not in ("verified", "paused")
                or not line["verified_at"]
            ):
                raise HTTPException(409, "Confira a assinatura, o limite e a verificação da linha.")
            runner = db.execute("""SELECT id FROM dispatch_boot WHERE
                  seen_at>now()-interval '60 seconds' FOR KEY SHARE""").fetchone()
            if not runner:
                raise HTTPException(409, "O serviço de atendimento ainda não está pronto.")
            with store.company(m.tenant, write=True) as company:
                cfg = business.current(company)
                if not business.checked(cfg, m):
                    raise HTTPException(409, "Valide uma simulação com a configuração atual.")
                if interrupted(company, line["id"]):
                    raise HTTPException(409, "Concilie o atendimento anterior primeiro.")
                inbox.hold_queue(company, line, "channel.closed")
            updated = db.execute(
                """UPDATE channels SET state='requested',epoch=%s,worker=%s,
                 policy=%s,config_revision=%s,tenant_revision=%s,cap=%s,
                 requested_at=clock_timestamp(),activated_at=NULL,expires_at=NULL,
                 last_scan=NULL,last_verified=NULL,
                 authority_revision=NULL,sends=NULL,calls=NULL,
                 revision=revision+1 WHERE id=%s RETURNING *""",
                (
                    uuid4().hex,
                    runner["id"],
                    policy(store, m, line, cfg, runner["id"]),
                    cfg["revision"],
                    m.revision,
                    m.cap,
                    line["id"],
                ),
            ).fetchone()
        audit(db, m.actor, updated, form.action)
        return show(directory.settings, updated)


def confirm(db, store, line, message):
    if (
        message.customer_address != secret(store, line).verifier
        or not secrets.compare_digest(
            store.digest("link-check:" + line["id"], message.body.strip()), line["challenge"]
        )
        or not line["created_at"] - timedelta(seconds=2)
        <= message.metadata.message_occurred_at
        <= line["challenge_until"]
    ):
        return
    db.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,727))", (line["phone_key"],))
    if db.execute(
        """SELECT 1 FROM channels WHERE phone_key=%s
                  AND state NOT IN ('awaiting','retired')""",
        (line["phone_key"],),
    ).fetchone():
        return
    row = db.execute(
        """UPDATE channels SET state='verified',challenge=NULL,
                  challenge_until=NULL,verified_at=now(),revision=revision+1
             WHERE id=%s AND state='awaiting' AND challenge_until>=clock_timestamp()
               AND revision=%s RETURNING *""",
        (line["id"], line["revision"]),
    ).fetchone()
    if row:
        audit(db, "hook", row, "verified")


def install(app, directory, token, transport=None):
    origin = directory.settings.origin
    rehearsal = origin.endswith(".test") or origin.startswith("http://127.0.0.1:")
    if (transport is not None and not rehearsal) or (
        directory.settings.verify_accounts and rehearsal and transport is None
    ):
        raise ValueError("Transporte de ensaio incompatível.")

    transport = lab.accounts(transport)

    @app.get("/api/channel/state")
    def channel_state(req: Request):
        with directory.access(token(req)) as (db, member):
            member.require("inbox")
            row = db.execute(
                """SELECT CASE WHEN state='active' AND (expires_at IS NULL OR expires_at<=now())
                    THEN 'expired' ELSE state END AS state FROM channels
                    WHERE tenant=%s AND position=1 AND state<>'retired'""",
                (member.tenant,),
            ).fetchone()
            return {"state": row["state"] if row else "empty"}

    @app.get("/api/channel")
    def status(req: Request):
        with directory.access(token(req)) as (db, m):
            m.require(owner=True)
            result = show(directory.settings, current(db, m.tenant))
            result["budget"] = m.state == "active" and m.cap > 0
            if "inbox" not in m.modules:
                result.update(enabled=False, url=None)
            return result

    @app.post("/api/channel/register")
    def setup(req: Request, form: Registration):
        return register(directory, token(req), form, transport)

    @app.post("/api/channel/control")
    def switch(req: Request, form: Action):
        return operate(directory, token(req), form)
