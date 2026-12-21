"""Local, single writer laboratory. Never instantiate a channel adapter."""

import json
import os
import re
import secrets
import sqlite3
import threading
import time
from contextlib import closing
from dataclasses import asdict, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Literal
from uuid import uuid4

import delta52
import dialogue52
import historical
import interests
import offers52
import price_pairs
import rj_profile
import salon52
import strategy51
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field
from rates import LUNA, PRICES, Model, estimate_microusd
from turn_context import recall, render, summary
from veto import risk, trim_invitation
from voice import PROFILES, ConversationalContext, conversational_voice

from rj_studio_ai.conversational_surface import normalized
from rj_studio_ai.generation import GenerationFailure
from rj_studio_ai.livia_local.pipeline import Command, Pump, execute, institution
from rj_studio_ai.livia_local.state import LocalStore, Profile
from rj_studio_ai.livia_persona import LiviaPersona
from rj_studio_ai.livia_pg.studio import Document
from rj_studio_ai.providers.openai import OpenAIReplyGenerator
from rj_studio_ai.providers.waha import is_waha_opt_out
from rj_studio_ai.waha_monthly_budget import PRICE_CHECKED_AT, PRICE_VALID_UNTIL, microbrl

ROOT = Path(__file__).resolve().parents[2] / "private"
HOST = "127.0.0.1:58769"
MISSION_CAP = 3_000_000
PACKAGE_CAP = 1_500_000
INTERACTIVE_FLOOR = 5_000_000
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


def resources():
    # Never open an independent ceiling alongside an existing laboratory.
    return ROOT / "shared" if (ROOT / "shared").is_symlink() else ROOT


class Copy(Profile):
    name = "RJ Studio"

    def __init__(self, version):
        data = (
            salon52.publication()
            if resources() != ROOT
            else json.loads((ROOT / "pub.json").read_text())
        )
        doc = Document.model_validate(data["document"])
        if version == "V5.1":
            doc = doc.model_copy(update={"personality": strategy51.short_profile(doc.personality)})
        elif version == "V5":
            doc = doc.model_copy(update={"personality": rj_profile.profile(doc.personality)})
        elif version in PROFILES:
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
    db = sqlite3.connect(ROOT / "lab.sqlite", isolation_level=None, uri=True)
    db.row_factory = sqlite3.Row
    if resources() != ROOT:
        db.execute(
            "attach database ? as ledger",
            ((resources() / "lab.sqlite").resolve().as_uri() + "?mode=rw",),
        )
    db.executescript("""
 create table if not exists annotations(tid text primary key, vote integer, edit text,
    reason text, approved integer default 0);
 create table if not exists pair_revisions(pid text primary key, revision text);
 create table if not exists package_runs(tid text primary key,scenario text,arm text,
    unique(scenario,arm));
 create table if not exists hidden(chat text primary key);
 create table if not exists stops(chat text primary key);
 create table if not exists comparisons(pid text primary key, cid text, tid text, body text,
    history text,
    answers text, unique(cid,tid,body));
 create table if not exists ballots(pid text, reviewer text, flip integer,
    winner text, scores text, primary key(pid,reviewer));
 create table if not exists origins(tid text primary key, at real,
 revision integer,profile text);

 create table if not exists chats(id text primary key,name text,version text,parent text);
 create table if not exists chat_models(
     chat text primary key references chats(id),model text not null);
 create table if not exists turns(id text primary key,chat text,version text,body text,
 cost integer default 0,calls integer default 0,metric text,trace text,ms integer,
 vote integer default 0,ideal text default '',answer text,issue text);
 """)
    if "profile" not in {r[1] for r in db.execute("pragma table_info(origins)")}:
        db.execute("alter table origins add column profile text")
    return db


def budget(db):
    source = "ledger.turns" if resources() != ROOT else "main.turns"
    used = db.execute("select coalesce(sum(cost),0) from " + source).fetchone()[0]
    path = resources() / "ceiling"
    cap = int(path.read_text()) if path.exists() else 0
    valid = PRICE_CHECKED_AT <= time.time() * 1000 < PRICE_VALID_UNTIL
    mission = (
        db.execute(
            "select coalesce(sum(cost),0) from " + source + " where version='lab36'"
        ).fetchone()[0]
        if resources() != ROOT
        else used
    )
    return dict(
        used=used,
        cap=cap,
        valid=valid,
        mission=mission,
        available=min(cap - used, MISSION_CAP - mission),
    )


class Meter(OpenAIReplyGenerator):
    supported_models = tuple(PRICES)

    def __init__(self, db, tid, key, model=LUNA, **kw):
        self.offline = kw.get("client_factory") is not None
        super().__init__(api_key=key, model=model, **kw)
        self.db, self.tid, self.trace = db, tid, {}

    def _native_proposal(self, proposal):
        if self.trace.get("arm") == "D" and isinstance(proposal, dict):
            self.changes = delta52.supported(proposal.pop("mudancas", []), self.current)
        if self.trace.get("arm") in ("E", "V5.2") and isinstance(proposal, dict):
            self.offers = proposal.pop("referencias" if self.trace["arm"] == "V5.2" else "precos")
            if self.trace["arm"] == "V5.2" and proposal.get("reply_text", "") is None:
                # Normalize the wire-only null to a non-empty native decision.
                # assemble() must still resolve and validate every selected row.
                self.trace["quote_only"] = True
                proposal["reply_text"] = "."
        return super()._native_proposal(proposal)

    def _submit(self, wire, context, remaining_budget, message):
        # The same non-negotiable handoff applies even on provider failure.
        # Avoid sending data to the provider when the core will discard all prose.
        if "revision" in self.trace and (
            required := LiviaPersona().required_handoff_reason(message.body)
        ):
            self.trace["handoff"] = required
            self.trace["skipped"] = "required_handoff"
            raise GenerationFailure("required_handoff")
        if arm := self.trace.get("arm"):
            try:
                wire = dialogue52.compose(wire, context, arm)
            except ValueError as error:
                self.trace["skipped"] = "unreviewed_publication"
                raise GenerationFailure("invalid_profile") from error
            if arm == "D":
                self.current = message.body
                wire = delta52.extend(wire, self.trace["prior"])
        elif self.trace.get("plan"):
            wire = strategy51.compose(
                wire, context, message.body, reverse=self.trace.get("reverse", False)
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
            developer_bytes=sum(len(x["text"].encode()) for x in wire["input"][0]["content"]),
            style_bytes=len(context.personality_instructions.encode()),
        )
        if getattr(self, "capture_wire", False):
            self.trace["wire"] = wire
        if resources() == ROOT and not getattr(self, "offline", False):
            raise HTTPException(403, "Sem contador experimental compartilhado.")
        self.db.execute("BEGIN IMMEDIATE")
        b = budget(self.db)
        if getattr(self, "package", False):
            spent = self.db.execute(
                "select coalesce(sum(cost),0) from turns "
                "join package_runs on turns.id=package_runs.tid"
            ).fetchone()[0]
            if spent + reserve > PACKAGE_CAP or b["cap"] - b["used"] - reserve < INTERACTIVE_FLOOR:
                self.db.rollback()
                raise HTTPException(409, "Teto do pacote ou reserva interativa atingida.")
        if (
            not b["valid"]
            or bound > 128000
            or reserve > b["available"]
            or (resources() != ROOT and self.model != LUNA)
            or not self.db.execute(
                "update turns set calls=1,cost=? where id=? and calls=0", (reserve, self.tid)
            ).rowcount
        ):
            self.db.rollback()
            raise HTTPException(
                409,
                f"Saldo abaixo da reserva de R$ {reserve / 1e6:.3f}. Nenhuma chamada realizada.",
            )
        if resources() != ROOT:
            # Anonymous accounting only. Existing chats and turns are never modified.
            self.db.execute(
                "insert into ledger.turns(id,version,cost,calls) values(?, 'lab36', ?,1)",
                (self.tid, reserve),
            )
        self.db.commit()
        metric = None
        try:
            result = super()._submit(wire, context, remaining_budget, message)
            metric = result.metric
            self.trace["proposal"] = result.decision.model_dump(mode="json")
            if arm in ("E", "V5.2"):
                self.trace["offers"] = self.offers
                try:
                    decision = offers52.assemble(
                        result.decision,
                        self.offers,
                        context,
                        message.body,
                        revised=arm == "V5.2",
                        audit=self.trace,
                    )
                except ValueError as error:
                    self.trace["veto"] = str(error)
                    raise GenerationFailure("profile_veto", metric) from error
                result = replace(result, decision=decision)
            if "revision" in self.trace:
                kept = trim_invitation(result.decision.reply_text, self.trace["summary"])
                if kept != result.decision.reply_text:
                    self.trace["removed_repeat"] = True
                    self.trace["removed_invitation"] = True
                    result = replace(
                        result, decision=result.decision.model_copy(update={"reply_text": kept})
                    )
            if self.trace.get("plan"):
                reply = price_pairs.suppress_denied_echo(result.decision.reply_text, message.body)
                if reply != result.decision.reply_text:
                    self.trace["denied_echo_removed"] = True
                    result = replace(
                        result, decision=result.decision.model_copy(update={"reply_text": reply})
                    )
            notes = self.trace.get("summary", {})
            if (self.trace.get("plan") or arm) and (
                price_pairs.mismatch(result.decision.reply_text, context)
                or (
                    arm in {"B", "C", "D"}
                    and dialogue52.wrong_service(result.decision.reply_text, context)
                )
            ):
                self.trace["veto"] = "wrong_table_option"
                raise GenerationFailure("profile_veto", metric)
            if self.trace.get("plan"):
                notes = {k.removesuffix("?"): v for k, v in notes.items()}
            if "revision" in self.trace and (
                issue := risk(
                    result.decision.reply_text,
                    context,
                    notes,
                    contextual=bool(self.trace.get("plan") or arm),
                )
            ):
                self.trace["veto"] = issue
                raise GenerationFailure("profile_veto", metric)
            return result
        except GenerationFailure as e:
            metric = metric or e.metric
            raise
        finally:
            if metric:
                try:
                    usd = estimate_microusd(metric, self.model, bound, self.max_output_tokens)
                    self.trace["estimated_cost_microusd"] = usd
                    cost = microbrl(usd)
                except ValueError:
                    cost = reserve

                else:
                    self.trace["settled"] = True
                self.db.execute("BEGIN IMMEDIATE")
                if resources() != ROOT:
                    self.db.execute(
                        "update ledger.turns set cost=?,calls=? where id=? "
                        "and version='lab36' and chat is null",
                        (cost, 1, self.tid),
                    )
                self.db.execute(
                    "update turns set cost=?,metric=?,calls=? where id=?",
                    (
                        cost,
                        json.dumps(asdict(metric)),
                        1,
                        self.tid,
                    ),
                )

                self.db.commit()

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
            "left join chat_models m on m.chat=c.id where c.id not in (select chat from hidden) "
            "order by c.rowid desc",
            (LUNA,),
        )
    ]
    if not chats:
        return state(db, create(db, "Cliente", "V5.2"))
    cid = cid or chats[0]["id"]
    chat = next((c for c in chats if c["id"] == cid), None)
    if not chat:
        raise HTTPException(404)
    turns = [dict(r) for r in db.execute("select * from turns where chat=? order by rowid", (cid,))]
    for t in turns:
        for k in ("metric", "trace"):
            t[k] = json.loads(t[k] or "{}")
    for t in turns:
        for private in ("proposal", "sources", "plan", "final", "wire"):
            t["trace"].pop(private, None)
    reviews = []
    notes = {}
    for row in db.execute("""select t.id tid,t.chat cid,t.body,t.answer,t.version,t.cost,t.ms,
        json_extract(t.metric,'$.model') model, a.vote,a.edit,a.reason,a.approved
        from annotations a join turns t on a.tid=t.id order by a.rowid desc"""):
        data = dict(row)
        note = {k: data.pop(k) for k in ("vote", "edit", "reason", "approved")}
        note["approved"] = bool(note["approved"])
        notes[row["tid"]] = note
        reviews.append(dict(data, feedback=note))
    for t in turns:
        t["feedback"] = notes.get(t["id"])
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
    return dict(
        chats=chats,
        reviews=reviews,
        stopped=stopped(db, cid),
        turns=turns,
        cid=cid,
        ready=(resources() / "key").exists(),
        revision=dialogue52.REVISION,
        mission_cap=MISSION_CAP,
        **budget(db),
    )


class Action(BaseModel):
    op: Literal[
        "state",
        "new",
        "send",
        "retry",
        "rate",
        "version",
        "model",
        "feedback",
        "approve",
        "erase",
        "pair",
        "pairs",
        "judge",
    ] = "state"
    model: Model = LUNA
    cid: str = Field(default="", pattern="^([a-f0-9]{32})?$")
    version: Literal[
        "Baseline", "V1", "V2", "V3", "V3.1", "V4", "V4.1", "V4.2", "V5", "V5.1", "V5.2"
    ] = "V5.2"
    body: str = Field(default="", max_length=1000)
    tid: str = Field(default="", pattern="^([a-f0-9]{32})?$")
    vote: Literal[-1, 0, 1] = 0

    edit: str = Field(default="", max_length=1500)
    reason: str = Field(default="", max_length=1500)
    approved: bool = False
    pid: str = Field(default="", pattern="^([a-f0-9]{32})?$")
    reviewer: Literal["proprietario", "fundadora"] = "proprietario"
    winner: Literal["A", "B", "empate"] | None = None
    scores: list[list[int]] | None = None


def stopped(db, cid):
    return (
        bool(db.execute("select 1 from stops where chat=?", (cid,)).fetchone())
        or (ROOT / cid / "PAUSA").exists()
    )


def optout(body):
    return bool(
        re.search(
            r"\b(?:nao respond[ae] (?:agora|mais)|nao quero mais receber mensagens?)\b",
            normalized(body),
        )
    ) or any(
        is_waha_opt_out(x)
        or re.fullmatch(
            r"(?:pause|pausa|pare|stop|não me chame mais|não responda mais)"
            r"(?:[, ]+por favor)?[.!? ]*",
            x.strip(),
            re.I,
        )
        for x in body.splitlines()
    )


def send(db, cid, version, body, key, **kw):
    if stopped(db, cid):
        raise HTTPException(409, "Cenário interrompido.")
    if version in {"V5", "V5.1"} | dialogue52.ARMS and body.strip() in {
        "❤️",
        "❤",
        "👍",
        "🙏",
        "👌",
        "💛",
    }:
        last = db.execute(
            "select body from turns where chat=? order by rowid desc limit 1", (cid,)
        ).fetchone()
        if last and re.fullmatch(
            r"(?:nao,? )?(?:obrigad[ao](?: mesmo)?|valeu|vou pensar)[.! ]*", normalized(last[0])
        ):
            # Terminal reaction, no promise of permanent opt-out.
            tid = uuid4().hex
            backup(ROOT / cid / "synthetic.sqlite", ROOT / cid / (tid + ".sqlite"))
            db.execute(
                "insert into turns(id,chat,version,body,trace) values(?,?,?,?,?)",
                (tid, cid, version, body, json.dumps({"skipped": "reaction"})),
            )
            return
    if optout(body):
        db.execute("insert into stops values(?)", (cid,))
        db.execute(
            "insert into turns(id,chat,version,body,issue) values(?,?,?,?,'pause')",
            (uuid4().hex, cid, version, body),
        )
        return

    b = budget(db)
    if not key or b["available"] <= 0 or not b["valid"]:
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
    db.execute(
        "insert into origins values(?,?,?,?)", (tid, time.time(), store.profile.version, version)
    )
    capture = kw.pop("capture_wire", False)
    meter = Meter(db, tid, key, **kw)
    meter.capture_wire = capture
    pump = Pump(store)
    responder = pump.processing.responder
    if version in dialogue52.ARMS:
        now = time.time()
        # Preserve only suppression signals for the output veto, never a model instruction.
        rows = db.execute(
            """select t.id,o.at,t.body from turns t join origins o on o.tid=t.id
            where t.chat=? and o.revision=? order by t.rowid desc limit 32""",
            (cid, store.profile.version),
        ).fetchall()
        notes = summary(reversed(rows), now)
        blocks = {
            k: v.value
            for k, v in notes.items()
            if k in ("foto", "agenda") or (k == "pedido" and v.value == "encerrar")
        }
        meter.trace.update(revision=dialogue52.REVISION, arm=version, summary=blocks)
        if version == "D":
            meter.trace.update(
                prior=delta52.recall(db, cid, store.profile, now),
                business=store.profile.name,
                source=tid,
            )
        responder._context_builder = dialogue52.Context(store)
    elif version == "V5.1":
        view = interests.recall(db, cid, store.profile.version, time.time())
        meter.trace.update(
            revision=strategy51.REVISION,
            plan=True,
            summary=render(view.notes),
            sources={k: [v.source, v.expires, v.evidence] for k, v in view.notes.items()},
        )
        responder._context_builder = strategy51.Context(store, view)
    elif version == "V5":
        meter.trace["revision"] = rj_profile.REVISION
        notes = recall(db, cid, store.profile.version, time.time())
        meter.trace["summary"] = render(notes)
        meter.trace["sources"] = {k: [v.source, v.expires, v.evidence] for k, v in notes.items()}
        responder._context_builder = rj_profile.CandidateContext(store, notes=notes)
    elif version in PROFILES:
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
        # Submit already closes the text block. Flush the synthetic batch only.
        store.list_pending_generations(now=datetime.now(UTC) + timedelta(seconds=4))
        with historical.scope(
            enabled=version == "V5.1" or version in dialogue52.ARMS, direct=version == "V5.2"
        ):
            pump.processing.run_once()
        pump.delivery.run_once()
        chat = store.view()["chats"][0]
        answer = chat["messages"][-1]
        if (
            version == "D"
            and chat["control"] == "auto"
            and not chat["issue"]
            and answer["author"] == "Lívia"
            and answer["text"] == meter.trace.get("final")
            and not any(meter.trace.get(k) for k in ("guard", "veto", "handoff"))
        ):
            meter.trace["changes"] = getattr(meter, "changes", [])
        if chat["control"] != "auto":
            db.execute("insert or ignore into stops values(?)", (cid,))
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
        db.execute("delete from origins where tid=?", (tid,))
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


def fork(db, chat, turns, a):
    cid = chat["id"]
    # Copy the full chain of immutable pre-turn snapshots, including inherited turns.
    originals = [ROOT / cid / (t["id"] + ".sqlite") for t in turns]
    if not originals or not all(x.is_file() for x in originals):
        raise HTTPException(409, "Ponto de retomada indisponível.")
    new = create(db, chat["name"], a.version, a.tid, model=a.model)
    (ROOT / new).mkdir(mode=0o700)
    backup(originals[-1], ROOT / new / "synthetic.sqlite")
    for old, path in zip(turns[:-1], originals[:-1], strict=True):
        tid = uuid4().hex
        os.link(path, ROOT / new / (tid + ".sqlite"))
        db.execute(
            "insert into turns(id,chat,version,body,answer) values(?,?,?,?,?)",
            (tid, new, "Contexto", old["body"], old["answer"]),
        )
        db.execute(
            "insert into origins select ?,at,revision,profile from origins where tid=?",
            (tid, old["id"]),
        )
    return new


def compare(db, a, s):
    with historical.scope(direct=True):
        scoped = LiviaPersona().required_handoff_reason(a.body)
    if (
        scoped
        or not a.body.strip()
        or optout(a.body)
        or s["stopped"]
        or LiviaPersona().required_handoff_reason(a.body)
        or a.body.strip() in {"❤️", "❤", "👍", "🙏", "👌", "💛"}
    ):
        raise HTTPException(409, "Escolha uma mensagem elegível.")
    body = a.body.strip()
    if existing := db.execute(
        "select answers from comparisons where cid=? and tid=? and body=?", (a.cid, a.tid, body)
    ).fetchone():
        if existing["answers"] is None:
            raise HTTPException(409, "Par incompleto. Confira o saldo e use outro cenário.")
        raise HTTPException(409, "Este par já foi solicitado. Confira a comparação.")
    b = budget(db)
    keyfile = resources() / "key"
    if not keyfile.is_file() or not b["valid"] or not (key := keyfile.read_text().strip()):
        raise HTTPException(403, "Verifique acesso e validade antes de comparar.")
    if b["available"] < 2 * PRICES[LUNA].reserve(32000, 1024):
        raise HTTPException(409, "Saldo abaixo da margem para duas respostas. Sem chamadas.")
    history = [dict(body=t["body"], answer=t["answer"]) for t in s["turns"]]
    pid = uuid4().hex
    db.execute(
        "insert into comparisons values(?,?,?,?,?,NULL)",
        (pid, a.cid, a.tid, body, json.dumps(history[-10:])),
    )
    db.execute("insert into pair_revisions values(?,?)", (pid, dialogue52.REVISION))
    before = db.execute("select coalesce(sum(calls),0) from turns").fetchone()[0]
    try:
        generate_pair(db, a, s, body, history, key, pid)
    except Exception as error:
        count = db.execute("select coalesce(sum(calls),0) from turns").fetchone()[0] - before
        if not count:
            db.execute("delete from comparisons where pid=?", (pid,))
        raise HTTPException(
            409,
            f"Par incompleto. Chamadas debitadas ou reservadas: {count}. "
            "Confira o saldo antes de iniciar outro par.",
        ) from error


def generate_pair(db, a, s, body, history, key, pid):
    answers = {}
    versions = ["V5.1", "V5.2"]
    secrets.SystemRandom().shuffle(versions)
    for version in versions:
        clone = uuid4().hex
        db.execute("insert into hidden values(?)", (clone,))
        db.execute("insert into chats values(?,?,?,NULL)", (clone, "A/B", version))
        if history:
            (ROOT / clone).mkdir(mode=0o700)
            backup(ROOT / a.cid / "synthetic.sqlite", ROOT / clone / "synthetic.sqlite")
            for t in s["turns"]:
                copy = uuid4().hex
                db.execute(
                    "insert into turns(id,chat,version,body,answer) values(?,?,?,?,?)",
                    (copy, clone, "Contexto", t["body"], t["answer"]),
                )
                db.execute(
                    "insert into origins select ?,at,revision,profile from origins where tid=?",
                    (copy, t["id"]),
                )
        send(db, clone, version, body, key, model=LUNA)
        row = db.execute(
            "select answer,metric from turns where chat=? order by rowid desc limit 1", (clone,)
        ).fetchone()
        if not row["answer"] or json.loads(row["metric"] or "{}").get("outcome") != "success":
            raise HTTPException(409, "Par incompleto. Confira o saldo antes de novo ensaio.")
        answers[version] = row["answer"]
    db.execute("update comparisons set answers=? where pid=?", (json.dumps(answers), pid))


def pairs(db, a):
    if a.op == "judge":
        if (
            not a.winner
            or not a.scores
            or len(a.scores) != 2
            or any(len(v) != 6 or not all(1 <= n <= 5 for n in v) for v in a.scores)
        ):
            raise HTTPException(422, "Preencha as seis notas para cada resposta.")
        if not db.execute(
            "update ballots set winner=?,scores=? where pid=? and reviewer=? and winner is null",
            (a.winner, json.dumps(a.scores), a.pid, a.reviewer),
        ).rowcount:
            raise HTTPException(409, "Voto já registrado ou par inexistente.")
    result = []
    for r in db.execute(
        "select c.*,p.revision from comparisons c left join pair_revisions p "
        "on p.pid=c.pid where c.answers is not null order by c.rowid desc"
    ):
        db.execute(
            "insert or ignore into ballots(pid,reviewer,flip) values(?,?,?)",
            (r["pid"], a.reviewer, secrets.randbelow(2)),
        )
        b = db.execute(
            "select * from ballots where pid=? and reviewer=?", (r["pid"], a.reviewer)
        ).fetchone()
        answers = json.loads(r["answers"])
        versions = sorted(answers, reverse=bool(b["flip"]))
        result.append(
            dict(
                pid=r["pid"],
                current=r["revision"] == dialogue52.REVISION,
                revision=(r["revision"] or "anterior") if b["winner"] else None,
                body=r["body"],
                history=json.loads(r["history"]),
                A=answers[versions[0]],
                B=answers[versions[1]],
                winner=b["winner"],
                scores=json.loads(b["scores"] or "null"),
                versions=versions if b["winner"] else None,
            )
        )
    return {"pairs": result}


@app.post("/api")
def api(a: Action):
    with lock, closing(connect()) as db:
        if resources() != ROOT and a.model != LUNA:
            raise HTTPException(403, "Apenas Luna nesta missão.")
        cid = a.cid
        body = a.body.strip()
        if a.op in ("judge", "pairs"):
            return pairs(db, a)
        if a.op == "new":
            cid = create(db, body[:40] or "Cliente", a.version, model=a.model)
        elif a.op != "state":
            if not cid:
                raise HTTPException(404)
            s = state(db, cid)
            chat = next(c for c in s["chats"] if c["id"] == cid)
            turns = s["turns"]
            target = next((t for t in turns if t["id"] == a.tid), None)
            if a.op in ("rate", "feedback", "approve", "erase"):
                if not target or not target["answer"] or target["version"] == "Contexto":
                    raise HTTPException(404)
                if a.op == "erase":
                    db.execute("delete from annotations where tid=?", (a.tid,))
                elif a.op == "approve":
                    if not target["feedback"]:
                        raise HTTPException(409, "Salve primeiro a avaliação.")
                    db.execute("update annotations set approved=? where tid=?", (a.approved, a.tid))
                elif a.op == "rate":
                    db.execute(
                        "update turns set vote=?,ideal=? where id=? and chat=?",
                        (a.vote, body, a.tid, cid),
                    )
                else:
                    db.execute(
                        "insert or replace into annotations values(?,?,?,?,0)",
                        (a.tid, a.vote, a.edit.strip(), a.reason.strip()),
                    )
            elif a.op == "model":
                choose_model(db, cid, a.model)
            elif a.op == "version":
                db.execute("update chats set version=? where id=?", (a.version, cid))
            elif a.op == "retry":
                if not target or s["stopped"]:
                    raise HTTPException(409, "Cenário encerrado ou turno indisponível. Crie outro.")
                cid = fork(db, chat, turns[: turns.index(target) + 1], a)
            else:
                if a.tid != (turns[-1]["id"] if turns else ""):
                    raise HTTPException(409, "Atualize a conversa.")
                if a.op == "pair":
                    compare(db, a, s)
                    return pairs(db, a)
                if a.model != chat["model"] or a.version != chat["version"]:
                    raise HTTPException(409, "O modelo ou a versão mudou. Atualize a conversa.")
                keyfile = resources() / "key"
                send(
                    db,
                    cid,
                    chat["version"],
                    body,
                    keyfile.read_text() if keyfile.exists() else "",
                    model=chat["model"],
                )
        return state(db, cid)


if __name__ == "__main__":
    import uvicorn

    os.umask(0o077)
    uvicorn.run(app, host="127.0.0.1", port=58769, access_log=False)
