"""Meter the first access before a tenant exists, apart from channel spending."""

import json
import sqlite3
import time
from contextlib import closing
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
from fastapi import HTTPException
from pydantic import SecretStr

from .guide import Guide, ask
from .guide_model import structured
from .storage import private

MODEL_KEY = Path("/run/tribel/model")
ROOT = Path("/var/lib/tribel-guide")
CENT = 10_000_000  # nano-USD
# https://developers.openai.com/api/docs/models/gpt-5.4-mini
INPUT, OUTPUT = 750, 4500
MAX_INPUT = 20000  # request <= 16k UTF-8 bytes + schema and framing allowance


def month():
    return datetime.now(ZoneInfo("America/Sao_Paulo")).strftime("%Y-%m")


def complete(key, body, timeout):
    with httpx.Client(trust_env=False, timeout=timeout, follow_redirects=False) as client:
        result = client.post(
            "https://api.openai.com/v1/chat/completions",
            content=body,
            headers={
                "Authorization": "Bearer " + key.get_secret_value(),
                "Content-Type": "application/json",
            },
        )
        result.raise_for_status()
        return result.json()


class LiveGuide(Guide):
    def __init__(self, limits):
        key = private(MODEL_KEY).decode("ascii").strip()
        if not 16 <= len(key) <= 1024 or not all("!" <= c <= "~" for c in key):
            raise ValueError("Confira a chave de primeiro acesso.")
        self.key = SecretStr(key)
        super().__init__(ROOT, None)
        self.limits = limits
        with closing(sqlite3.connect(self.path)) as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS calls(
                    id INTEGER PRIMARY KEY, period TEXT NOT NULL, actor TEXT NOT NULL,
                    company TEXT, amount INTEGER NOT NULL, pending_until INTEGER NOT NULL,
                    settled INTEGER NOT NULL DEFAULT 0
                );
                CREATE INDEX IF NOT EXISTS calls_actor ON calls(actor);
                CREATE INDEX IF NOT EXISTS calls_period ON calls(period);
            """)

    def save(self, db, actor, data):
        if "company" in data:
            db.execute(
                "UPDATE calls SET company=? WHERE actor=? AND company IS NULL",
                (data["company"], actor),
            )
        super().save(db, actor, data)

    def stats(self):
        period = month()
        with closing(sqlite3.connect(self.path)) as db:
            values = db.execute(
                """SELECT company, count(*), sum(amount), sum(1-settled)
                   FROM calls WHERE period=? GROUP BY company""",
                (period,),
            ).fetchall()
        return dict(
            period=period,
            monthly=self.limits.monthly_cents,
            account=self.limits.account_cents,
            usage=[dict(tenant=k, calls=n, nano_usd=a, pending=p) for k, n, a, p in values],
        )

    def reserve(self, actor, revision, maximum):
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("BEGIN IMMEDIATE")
            period, now = month(), int(time.time())
            draft = self.read(actor, db)
            if (
                draft["revision"] != revision
                or draft.get("company")
                or db.execute(
                    "SELECT 1 FROM calls WHERE actor=? AND pending_until>?", (actor, now)
                ).fetchone()
            ):
                raise HTTPException(409, "Aguarde e retome a conversa.")
            total, own = db.execute(
                """SELECT
                    coalesce((SELECT sum(amount) FROM calls WHERE period=?),0),
                    coalesce((SELECT sum(amount) FROM calls WHERE actor=?),0)""",
                (period, actor),
            ).fetchone()
            if own + maximum > self.limits.account_cents * CENT:
                raise HTTPException(
                    402, "Sua ficha está salva. Fale com a Tribel para continuar o primeiro acesso."
                )
            if total + maximum > self.limits.monthly_cents * CENT:
                raise HTTPException(
                    402, "O limite mensal do primeiro acesso foi atingido. Sua ficha está salva."
                )
            row = db.execute(
                "INSERT INTO calls(period,actor,amount,pending_until) VALUES (?,?,?,?)",
                (period, actor, maximum, now + 60),
            )
            db.commit()
            return row.lastrowid

    def request(self, actor, revision, body, deadline):
        params = json.loads(body)
        limit = params["max_completion_tokens"]
        if params["model"] != "gpt-5.4-mini" or len(body) > 16000 or limit not in (1600, 3200):
            raise HTTPException(503, "Confira o modelo de primeiro acesso.")
        remaining = deadline - time.monotonic()
        if remaining < 1:
            raise HTTPException(504, "A resposta demorou. Sua ficha foi preservada.")
        maximum = MAX_INPUT * INPUT + limit * OUTPUT
        call = self.reserve(actor, revision, maximum)
        amount, settled = maximum, False
        try:
            result = complete(self.key, body, min(remaining, 16))
            usage = result["usage"]
            incoming, outgoing = usage["prompt_tokens"], usage["completion_tokens"]
            if (
                type(incoming) is not int
                or type(outgoing) is not int
                or incoming <= 0
                or outgoing < 0
                or usage["total_tokens"] != incoming + outgoing
            ):
                raise ValueError
            amount = incoming * INPUT + outgoing * OUTPUT
            if incoming > MAX_INPUT or outgoing > limit:
                amount = max(amount, self.limits.monthly_cents * CENT)
                raise ValueError
            settled = True
            choice = result["choices"][0]
            text = choice["message"]["content"]
            if choice["finish_reason"] != "stop" or not isinstance(text, str):
                raise ValueError
            return text
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError):
            raise HTTPException(
                502, "Não consegui responder agora. Sua ficha está salva."
            ) from None
        finally:
            # On ambiguous delivery charge the full reservation, even across restarts.
            with closing(sqlite3.connect(self.path)) as db:
                db.execute(
                    "UPDATE calls SET amount=?,settled=?,pending_until=0 WHERE id=?",
                    (amount, settled, call),
                )
                db.commit()

    def respond(self, actor, draft, message):
        deadline = time.monotonic() + 25
        model = structured(lambda body: self.request(actor, draft["revision"], body, deadline))
        return ask(model, draft, message)
