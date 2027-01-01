"""Traceable briefs and contact requests. No promise of price, scope or deadline."""

import csv
from datetime import date, datetime
from io import StringIO
from typing import Literal
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi import HTTPException, Request
from fastapi.responses import Response
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from pydantic import Field

from rj_studio_ai.livia_pg import crm, tasks
from rj_studio_ai.livia_pg.identity import Form, Key

from .contracts import Name, Revision, invalid, stale, text
from .desk import open_view

COMMON = {
    "subject": "Assunto geral",
    "preference": "Como prefere o contato",
    "requested": "Quando gostaria de receber um retorno",
}
PROJECT = {
    "client": "Contratante",
    "brand": "Marca final",
    "objective": "Objetivo",
    "deliverables": "Peças e formatos",
    "distribution": "Veiculação",
    "shoot": "Datas de captação solicitadas",
    "delivery": "Entrega pretendida",
    "approver": "Quem valida o escopo",
}
SOURCES = Literal["whatsapp", "meeting", "email", "instagram", "phone", "other"]


class Proposal(Form):
    operation: Key
    customer: text(180)
    id: Key | None = None
    revision: Revision | None = None
    title: Name | None = None
    source: SOURCES
    source_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    fields: dict[str, text(500, 0)] = Field(min_length=1, max_length=16)
    reason: text(600, 0) = ""
    urgent: bool = False


class Decision(Form):
    operation: Key
    id: Key
    proposal: Revision
    revision: Revision
    accept: bool
    notes: text(350, 2)


class Close(Form):
    operation: Key
    id: Key
    revision: Revision


def labels(view):
    return (COMMON | PROJECT) if "projects" in view.company.modules else COMMON


def local(view):
    zone = view.db.execute("SELECT zone FROM agenda_control").fetchone()[0]
    return datetime.now(ZoneInfo(zone))


def active(view, key, revision):
    with view.db.cursor(row_factory=dict_row) as cur:
        row = cur.execute(
            "SELECT * FROM cases WHERE id=%s AND closed_at IS NULL FOR UPDATE", (key,)
        ).fetchone()
        if not row or row["revision"] != revision:
            stale()
        if row["kind"] == "project":
            view.company.require("projects")
        return row


def verified_contact(view, customer):
    people = crm.snapshot(view.desk, view.member)["customers"]
    if not any(
        c["id"] == customer
        and c["kind"] == "customer"
        and not c.get("identityReview")
        and not c["provisional"]
        for c in people
    ):
        invalid("Selecione um contato conferido.")


def propose(view, form, *, automated=False):
    view.company.require("intake")
    view.company.require("crm")
    view.company.require("tasks")
    if not set(form.fields) <= labels(view).keys():
        invalid("Informe apenas os campos deste segmento.")
    try:
        source_date = date.fromisoformat(form.source_date)
    except ValueError:
        invalid("Revise a data da origem.")
    now = local(view)
    if not source_date.year >= 1900 or source_date > now.date():
        invalid("A data de origem não pode ser futura.")

    def apply():
        verified_contact(view, form.customer)
        kind = "project" if "projects" in view.company.modules else "intake"
        if form.id:
            row = active(view, form.id, form.revision)
            if row["customer"] != form.customer or row["kind"] != kind or form.title:
                invalid("Confira a solicitação e o contato.")
            key, base, title = row["id"], row["approved"], row["title"]
            version = view.db.execute(
                """UPDATE cases SET revision=revision+1 WHERE id=%s
                    RETURNING revision""",
                (key,),
            ).fetchone()[0]
        else:
            if not form.title or form.revision:
                invalid("Dê um nome à solicitação.")
            if view.db.execute(
                """SELECT 1 FROM cases WHERE customer=%s AND lower(title)=lower(%s)
                 AND closed_at IS NULL""",
                (form.customer, form.title),
            ).fetchone():
                raise HTTPException(409, "Há outra solicitação com este nome. Confira o projeto.")
            key, base, title, version = uuid4().hex, None, form.title, 1
            view.db.execute(
                """INSERT INTO cases(id,customer,kind,title)
                  VALUES (%s,%s,%s,%s)""",
                (key, form.customer, kind, title),
            )
        original = view.db.execute(
            "SELECT fields FROM case_proposals WHERE id=%s AND proposal=%s", (key, base)
        ).fetchone()
        before = original[0] if original else {}
        fields = {k: v for k, v in (before | form.fields).items() if v}
        if not fields or fields == before:
            invalid("Informe uma alteração ao registro validado.")
        number = view.db.execute(
            """SELECT coalesce(max(proposal),0)+1 FROM case_proposals
                              WHERE id=%s""",
            (key,),
        ).fetchone()[0]
        task = tasks._new(
            f"case:{key}:{number}",
            form.customer,
            "Revisar · " + title,
            "Conferir o pedido antes de responder",
            now.date().isoformat(),
            urgent=form.urgent,
        )
        actor = "assistente" if automated else view.company.actor
        tasks._save(view.desk.tx, task, "Pedido recebido", now, actor)
        view.db.execute(
            """INSERT INTO case_proposals(id,proposal,based_on,actor,source,
                  source_date,fields,reason,task) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            (
                key,
                number,
                base,
                actor,
                form.source,
                source_date,
                Jsonb(fields),
                form.reason,
                task["id"],
            ),
        )
        return dict(id=key, proposal=number, revision=version)

    return view.once("case.submit", form, apply)


def decide(view, form):
    def apply():
        now = local(view)
        row = active(view, form.id, form.revision)
        if form.accept:
            verified_contact(view, row["customer"])
        pending = view.db.execute(
            """SELECT p.based_on,p.task FROM case_proposals p LEFT JOIN
             case_decisions d USING(id,proposal) WHERE p.id=%s AND p.proposal=%s
             AND d.actor IS NULL""",
            (form.id, form.proposal),
        ).fetchone()
        if not pending:
            stale()
        if form.accept and pending[0] != row["approved"]:
            raise HTTPException(
                409, "Outra versão foi aprovada. Concilie os dois pedidos primeiro."
            )
        view.db.execute(
            """INSERT INTO case_decisions(id,proposal,actor,accepted,notes)
          VALUES (%s,%s,%s,%s,%s)""",
            (form.id, form.proposal, view.company.actor, form.accept, form.notes),
        )
        version = view.db.execute(
            """UPDATE cases SET revision=revision+1,approved=%s
          WHERE id=%s RETURNING revision""",
            (form.proposal if form.accept else row["approved"], form.id),
        ).fetchone()[0]
        task = view.db.execute("SELECT body FROM care_tasks WHERE id=%s", (pending[1],)).fetchone()[
            0
        ]
        if task["status"] == "open":
            task["status"] = "done"
            tasks._save(
                view.desk.tx,
                task,
                "Escopo validado" if form.accept else "Pedido recusado",
                now,
                view.company.email,
            )
        return dict(id=form.id, revision=version)

    return view.once("case.review", form, apply)


def close(view, form):
    def apply():
        active(view, form.id, form.revision)
        if view.db.execute(
            """SELECT 1 FROM case_proposals p LEFT JOIN case_decisions d
             USING(id,proposal) WHERE p.id=%s AND d.actor IS NULL LIMIT 1""",
            (form.id,),
        ).fetchone():
            raise HTTPException(409, "Revise as solicitações antes de encerrar.")
        version = view.db.execute(
            """UPDATE cases SET revision=revision+1,closed_at=now()
            WHERE id=%s RETURNING revision""",
            (form.id,),
        ).fetchone()[0]
        return dict(id=form.id, revision=version)

    return view.once("case.close", form, apply)


def snapshot(view):
    permitted = ["intake"]
    if "projects" in view.company.modules:
        permitted.append("project")
    with view.db.cursor(row_factory=dict_row) as c:
        rows = c.execute(
            """SELECT * FROM cases WHERE kind=ANY(%s)
            ORDER BY created_at DESC,id""",
            (permitted,),
        ).fetchall()
        parents = {r["id"]: r for r in rows}
        for r in rows:
            r.update(history=[], fields={})
        for item in c.execute(
            """SELECT p.*,d.actor AS reviewer,d.accepted,d.notes,
                  d.created_at AS reviewed_at,base.fields AS previous
               FROM case_proposals p JOIN cases s ON s.id=p.id
               LEFT JOIN case_decisions d ON (d.id,d.proposal)=(p.id,p.proposal)
               LEFT JOIN case_proposals base ON (base.id,base.proposal)=(p.id,p.based_on)
               WHERE s.kind=ANY(%s) ORDER BY p.proposal DESC""",
            (permitted,),
        ):
            parent = parents[item["id"]]
            if parent["approved"] == item["proposal"]:
                parent["fields"] = item["fields"]
            prev = item["previous"] or {}
            item["changed"] = [k for k in labels(view) if prev.get(k) != item["fields"].get(k)]
            item["conflict"] = item["accepted"] is None and item["based_on"] != parent["approved"]
            parent["history"].append(item)
    return dict(labels=labels(view), items=rows, today=local(view).date().isoformat())


def spreadsheet(data):
    def cell(value):
        raw = str(value or "")
        return "'" + raw if raw.lstrip().startswith(("=", "+", "-", "@")) else raw

    buffer = StringIO()
    writer = csv.writer(buffer, delimiter=";", quoting=csv.QUOTE_ALL)
    writer.writerow(
        [
            "ID",
            "Título",
            "Contato",
            "Versão validada",
            "Em revisão",
            "Encerrado",
            *data["labels"].values(),
        ]
    )
    for r in data["items"]:
        if not r["approved"]:
            continue
        writer.writerow(
            [
                r["id"],
                cell(r["title"]),
                cell(r["customer"]),
                r["approved"] or "",
                sum(item["accepted"] is None for item in r["history"]),
                "Sim" if r["closed_at"] else "Não",
                *(cell(r["fields"].get(k)) for k in data["labels"]),
            ]
        )
    return ("\ufeff" + buffer.getvalue()).encode()


def install(app, directory, token):
    def scope(req, *, write=False):
        return open_view(directory, token(req), "intake", write=write)

    @app.get("/api/cases")
    def listing(req: Request):
        with scope(req) as v:
            return snapshot(v)

    @app.post("/api/cases")
    def submit(req: Request, form: Proposal):
        with scope(req, write=True) as v:
            return propose(v, form)

    @app.post("/api/cases/review")
    def review(req: Request, form: Decision):
        with scope(req, write=True) as v:
            return decide(v, form)

    @app.post("/api/cases/close")
    def finish(req: Request, form: Close):
        with scope(req, write=True) as v:
            return close(v, form)

    @app.post("/api/cases/export")
    def export(req: Request):
        with scope(req, write=True) as v:
            v.company.require(owner=True)
            v.record("case.export")
            return Response(
                spreadsheet(snapshot(v)),
                media_type="text/csv",
                headers={"Content-Disposition": "attachment; filename=solicitacoes.csv"},
            )
