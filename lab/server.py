"""Local, single writer laboratory. Never instantiate a channel adapter."""

import json
import os
import sqlite3
import threading
import time
from contextlib import closing
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal
from uuid import uuid4

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field
from rates import LUNA, PRICES, Model, estimate_microusd
from voice import PROFILES, ConversationalContext, conversational_voice

from rj_studio_ai.generation import GenerationFailure
from rj_studio_ai.livia_local.pipeline import Command, Pump, execute, institution
from rj_studio_ai.livia_local.state import LocalStore, Profile
from rj_studio_ai.livia_pg.studio import Document
from rj_studio_ai.providers.openai import OpenAIReplyGenerator
from rj_studio_ai.providers.openai_contract import response_request
from rj_studio_ai.waha_monthly_budget import PRICE_CHECKED_AT, PRICE_VALID_UNTIL, microbrl

ROOT = Path(__file__).resolve().parents[2] / "private"
HOST = "127.0.0.1:58761"
lock = threading.Lock()
app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)
STYLE = """Adapte o tom ao da cliente e responda ao que ela quis dizer, inclusive em mensagens
curtas. Seja acolhedora e direta, sem apresentação espontânea, bordões, jargão ou emojis.
Aproveite o que já sabe. Só pergunte se a resposta mudar a orientação. Diante de uma
objeção, entenda o motivo e ofereça uma alternativa pertinente se houver evidência.
Respeite o orçamento e a autonomia da cliente. Não negocie condições não publicadas.
Se ela recusar ou encerrar, aceite sem nova oferta ou pergunta. Não simule ações."""


DISCOVERY = """Quando a cliente apenas expressar vontade de fazer uma transformação
personalizada, desperte a curiosidade dela pelo resultado. Não antecipe preço nem agenda.
Abra espaço para ela contar o que imagina com uma pergunta breve sobre o visual ou
o histórico do cabelo. Em mudanças de cor, convide de forma leve e opcional a mandar
uma foto atual e uma referência do efeito desejado, sem prometer análise nem exigir fotos.
Acompanhe o que ela já contou, sem repetir o convite. Se pedir preço, responda direto
com os fatos disponíveis. Se pedir para marcar, avance para as preferências sem confirmar vaga."""
WHATSAPP = """Escreva como quem atende no WhatsApp do salão. Leia a última mensagem em voz
alta mentalmente e responda no mesmo ritmo. Com cliente informal, use o português que
você falaria, com pra, tá, a gente quando caírem bem. Sem imitar erros ou forçar intimidade.
Puxe um detalhe concreto do que ela contou. Evite a sequência elogio, explicação e pergunta.
Um comentário curto pode bastar. Se perguntar, faça uma pergunta de cada vez, sem menu
de opções. Use palavras do dia a dia do salão, sem falar em efeito desejado ou modelo escolhido.
Quando ela só contar que quer mudar o cabelo, tenha curiosidade pelo cabelo dela.
Pra uma mudança de cor, descubra primeiro se ela já fez ou como tá o cabelo hoje.
Se a conversa pedir, convide a mandar uma foto ou algo que salvou de inspiração.
Não cobre imagem nem prometa análise. Deixe ela responder, sem puxar preço ou agenda.
Se pedir preço, dê o valor com os qualificadores e explique o que muda em linguagem simples.
Se quiser marcar, aproveite as preferências que já deu. Diante de objeção responda ao motivo
sem pressionar. Se ela desistir, aceite e encerre. Não invente ofertas nem simule ações."""
ATTENTION = """Acompanhe a emoção, sem imitar a escrita. Quando houver insegurança,
frustração ou vergonha, mesmo com risada, não ria junto. Mostre que ouviu levando
a preocupação em conta na próxima pergunta ou comentário, sem recontar o que ela disse.
Ao cotar, comece pelo valor e explique a variação com suas palavras, como numa conversa,
sem recitar uma ficha técnica. Mantenha todas as condições importantes."""
STYLES = {
    "V1": STYLE,
    "V2": STYLE + "\n" + DISCOVERY,
    "V3": WHATSAPP,
    "V3.1": WHATSAPP + "\n" + ATTENTION,
}


class Copy(Profile):
    name = "RJ Studio"

    def __init__(self, version):
        data = json.loads((ROOT / "pub.json").read_text())
        doc = Document.model_validate(data["document"])
        if version in PROFILES:
            doc = doc.model_copy(
                update={"personality": conversational_voice(doc.personality, version)}
            )
        elif version in STYLES:
            doc = doc.model_copy(
                update={
                    "personality": doc.personality.model_copy(
                        update={"strategy": STYLES[version], "emojis": "nenhum"}
                    )
                }
            )
        self.document = doc.compile(data["at"])
        self.version = data["version"]

    def snapshot(self):
        return dict(super().snapshot(), business=self.name, id=self.version)


def connect():
    db = sqlite3.connect(ROOT / "lab.sqlite", isolation_level=None)
    db.row_factory = sqlite3.Row
    db.executescript("""
 create table if not exists chats(id text primary key,name text,version text,parent text);
 create table if not exists chat_models(
     chat text primary key references chats(id),model text not null);
 create table if not exists turns(id text primary key,chat text,version text,body text,
 cost integer default 0,calls integer default 0,metric text,trace text,ms integer,
 vote integer default 0,ideal text default '',answer text,issue text);
 """)
    return db


def budget(db):
    used = db.execute("select coalesce(sum(cost),0) from turns").fetchone()[0]
    path = ROOT / "ceiling"
    cap = int(path.read_text()) if path.exists() else 0
    valid = PRICE_CHECKED_AT <= time.time() * 1000 < PRICE_VALID_UNTIL
    return dict(used=used, cap=cap, valid=valid)


class Meter(OpenAIReplyGenerator):
    supported_models = tuple(PRICES)

    def __init__(self, db, tid, key, model=LUNA, **kw):
        super().__init__(api_key=key, model=model, **kw)
        self.db, self.tid, self.trace = db, tid, {}

    def generate(self, message, *, context, remaining_budget):
        wire = response_request(
            message,
            context,
            model=self.model,
            reasoning_effort=self.reasoning_effort,
            max_output_tokens=self.max_output_tokens,
            optimize_native=True,
        )
        bound = len(json.dumps(wire, ensure_ascii=False).encode()) + 1024
        reserve = PRICES[self.model].reserve(bound, self.max_output_tokens)
        self.trace.update(
            model=self.model,
            pricing="standard-30m-20261221",
            history=len(context.history),
            facts=[f.id for f in context.knowledge],
            recent=[f.id for f in context.recent_knowledge],
            incomplete=context.history_may_be_incomplete,
            wire_bytes=bound - 1024,
            developer_bytes=len(wire["input"][0]["content"][0]["text"].encode()),
            style_bytes=len(context.personality_instructions.encode()),
        )
        self.db.execute("BEGIN IMMEDIATE")
        b = budget(self.db)
        if (
            not b["valid"]
            or bound > 128000
            or b["used"] + reserve > b["cap"]
            or not self.db.execute(
                "update turns set calls=1,cost=? where id=? and calls=0", (reserve, self.tid)
            ).rowcount
        ):
            self.db.rollback()
            raise HTTPException(
                409,
                f"Saldo abaixo da reserva de R$ {reserve / 1e6:.3f}. Nenhuma chamada realizada.",
            )
        self.db.commit()
        metric = None
        try:
            result = super().generate(message, context=context, remaining_budget=remaining_budget)
            metric = result.metric
            self.trace["proposal"] = result.decision.model_dump(mode="json")
            return result
        except GenerationFailure as e:
            metric = e.metric
            raise
        finally:
            if metric:
                try:
                    usd = estimate_microusd(metric, self.model, bound, self.max_output_tokens)
                    self.trace["estimated_cost_microusd"] = usd
                    cost = microbrl(usd)
                except ValueError:
                    cost = reserve
                    if metric.error_code == "provider_authentication":
                        cost = 0
                        self.trace["settled"] = True
                else:
                    self.trace["settled"] = True
                self.db.execute(
                    "update turns set cost=?,metric=?,calls=? where id=?",
                    (
                        cost,
                        json.dumps(asdict(metric)),
                        int(metric.error_code != "provider_authentication"),
                        self.tid,
                    ),
                )

    def finalized(self, mid, context, decision, reason):
        self.trace.update(
            guard=getattr(decision, "guard_code", None),
            handoff=reason,
            final=decision.reply_text if decision else None,
        )


def backup(src, dest):
    with closing(sqlite3.connect(src)) as a, closing(sqlite3.connect(dest)) as b:
        a.backup(b)


def choose_model(db, cid, model):
    if model not in PRICES:
        raise ValueError("model")
    db.execute(
        "insert into chat_models(chat,model) values(?,?) "
        "on conflict(chat) do update set model=excluded.model",
        (cid, model),
    )


def create(db, name, version, parent=None, model=LUNA):
    cid = uuid4().hex
    db.execute("insert into chats values(?,?,?,?)", (cid, name, version, parent))
    choose_model(db, cid, model)
    return cid


def state(db, cid):
    chats = [
        dict(row)
        for row in db.execute(
            "select c.*, coalesce(m.model,?) as model from chats c "
            "left join chat_models m on m.chat=c.id order by c.rowid desc",
            (LUNA,),
        )
    ]
    if not chats:
        return state(db, create(db, "Marina", "Baseline"))
    cid = cid or chats[0]["id"]
    chat = next((c for c in chats if c["id"] == cid), None)
    if not chat:
        raise HTTPException(404)
    turns = [dict(r) for r in db.execute("select * from turns where chat=? order by rowid", (cid,))]
    for t in turns:
        for k in ("metric", "trace"):
            t[k] = json.loads(t[k] or "{}")
    # Only the first new answer in a replay shares its parent's starting point.
    first = next((t for t in turns if t["version"] != "Contexto"), None)
    if chat["parent"] and first and first["answer"]:
        original = db.execute(
            "select version,answer,json_extract(metric,'$.model') as model from turns "
            "where id=? and body=? and answer is not null",
            (chat["parent"], first["body"]),
        ).fetchone()
        if original:
            first["original"] = dict(original)
    return dict(chats=chats, turns=turns, cid=cid, ready=(ROOT / "key").exists(), **budget(db))


class Action(BaseModel):
    op: Literal["state", "new", "send", "retry", "rate", "version", "model"] = "state"
    model: Model = LUNA
    cid: str = Field(default="", pattern="^([a-f0-9]{32})?$")
    version: Literal["Baseline", "V1", "V2", "V3", "V3.1", "V4", "V4.1", "V4.2"] = "Baseline"
    body: str = Field(default="", max_length=1000)
    tid: str = Field(default="", pattern="^([a-f0-9]{32})?$")
    vote: Literal[-1, 0, 1] = 0


def send(db, cid, version, body, key, **kw):
    b = budget(db)
    if not key or b["used"] >= b["cap"] or not b["valid"]:
        raise HTTPException(403, "Envio bloqueado. Verifique autorização, saldo, validade e chave.")
    if not body:
        raise HTTPException(422, "Escreva uma mensagem.")
    folder = ROOT / cid
    store = LocalStore(folder)
    store.profile = Copy(version)
    store.running = True
    if store.has_work() or any(c["control"] != "auto" for c in store.view()["chats"]):
        raise HTTPException(409, "Conversa interrompida. Reinicie ou repita o turno.")
    tid = uuid4().hex
    path = folder / "synthetic.sqlite"
    before = folder / (tid + ".sqlite")
    backup(path, before)
    db.execute("insert into turns(id,chat,version,body) values(?,?,?,?)", (tid, cid, version, body))
    meter = Meter(db, tid, key, **kw)
    pump = Pump(store)
    responder = pump.processing.responder
    if version in PROFILES:
        responder._context_builder = ConversationalContext(store)
    responder._processing_total_seconds = 25.0
    responder._generator = meter
    responder._on_finalized = meter.finalized
    responder._transient_failure_reply = (
        "Tive uma instabilidade para responder. Pode me mandar sua mensagem de novo em instantes?"
    )
    token = institution.set(store.profile.name)
    start = time.monotonic()
    try:
        execute(
            store,
            Command(action="customer", operation=tid, text=body, admission=store.admission()),
            datetime.now(UTC),
        )
        time.sleep(1.23)
        pump.processing.run_once()
        pump.delivery.run_once()
        chat = store.view()["chats"][0]
        answer = chat["messages"][-1]
        db.execute(
            "update turns set ms=?,answer=?,trace=?,issue=? where id=?",
            (
                round((time.monotonic() - start) * 1000),
                answer["text"] if answer["author"] == "Lívia" else None,
                json.dumps(meter.trace),
                (chat["issue"] or {}).get("reason"),
                tid,
            ),
        )
    except HTTPException:
        backup(before, path)
        before.unlink()
        db.execute("delete from turns where id=? and calls=0", (tid,))
        raise
    finally:
        institution.reset(token)


@app.middleware("http")
async def local(req: Request, next_call):
    if req.headers.get("host") != HOST or (
        req.method != "GET"
        and (
            req.headers.get("origin") != "http://" + HOST
            or req.headers.get("content-type") != "application/json"
        )
    ):
        return Response(status_code=403)
    res = await next_call(req)
    res.headers.update(
        {
            "Cache-Control": "no-store",
            "Content-Security-Policy": "default-src 'self'; img-src data:; "
            "script-src 'unsafe-inline'; "
            "style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'",
        }
    )
    return res


@app.get("/")
def page():
    return FileResponse(Path(__file__).with_name("index.html"))


@app.post("/key")
async def configure(req: Request):
    data = await req.json()
    if (
        not isinstance(data, str)
        or not data.startswith("sk-")
        or not data.isascii()
        or not data.isprintable()
        or len(data) > 512
    ):
        raise HTTPException(400, "Confira a chave.")
    try:
        async with httpx.AsyncClient(trust_env=False, timeout=8) as client:
            r = await client.get(
                f"https://api.openai.com/v1/models/{LUNA}",
                headers={"Authorization": "Bearer " + data},
            )
    except httpx.HTTPError:
        raise HTTPException(502, "Não foi possível verificar a chave.") from None
    if r.status_code != 200:
        raise HTTPException(
            400, f"OpenAI HTTP {r.status_code}. Confira a chave e o acesso ao modelo."
        )
    tmp = ROOT / uuid4().hex
    tmp.touch(mode=0o600)
    tmp.write_text(data)
    tmp.replace(ROOT / "key")
    return {"ok": True}


@app.post("/api")
def api(a: Action):
    with lock, closing(connect()) as db:
        cid = a.cid
        body = a.body.strip()
        if a.op == "new":
            cid = create(db, body[:40] or "Cliente", a.version, model=a.model)
        elif a.op != "state":
            s = state(db, cid)
            chat = next(c for c in s["chats"] if c["id"] == cid)
            if a.op == "rate":
                db.execute(
                    "update turns set vote=?,ideal=? where id=? and chat=?",
                    (a.vote, body, a.tid, cid),
                )
            elif a.op == "model":
                choose_model(db, cid, a.model)
            elif a.op == "version":
                db.execute("update chats set version=? where id=?", (a.version, cid))
            elif a.op == "retry":
                t = next((t for t in s["turns"] if t["id"] == a.tid), None)
                if not t:
                    raise HTTPException(404)
                new = create(db, chat["name"], a.version, a.tid, model=a.model)
                (ROOT / new).mkdir()
                backup(ROOT / cid / (a.tid + ".sqlite"), ROOT / new / "synthetic.sqlite")
                for old in s["turns"]:
                    if old == t:
                        break
                    db.execute(
                        "insert into turns(id,chat,version,body,answer) values(?,?,?,?,?)",
                        (uuid4().hex, new, "Contexto", old["body"], old["answer"]),
                    )
                cid = new
            else:
                if a.tid != (s["turns"][-1]["id"] if s["turns"] else ""):
                    raise HTTPException(409, "Atualize a conversa.")
                if a.model != chat["model"] or a.version != chat["version"]:
                    raise HTTPException(409, "O modelo ou a versão mudou. Atualize a conversa.")
                keyfile = ROOT / "key"
                key = keyfile.read_text() if keyfile.exists() else ""
                send(db, cid, chat["version"], body, key, model=chat["model"])
        return state(db, cid)


if __name__ == "__main__":
    import uvicorn

    os.umask(0o077)
    uvicorn.run(app, host="127.0.0.1", port=58761, access_log=False)
