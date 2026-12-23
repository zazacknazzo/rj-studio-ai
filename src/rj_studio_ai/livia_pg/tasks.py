"""Reception's daily queue. Reconcile events by stable source, never by row position."""

import re
from datetime import date, datetime, timedelta
from hashlib import sha256
from typing import Literal
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi import HTTPException, Request
from pydantic import Field

from rj_studio_ai.knowledge_versions import canonical
from rj_studio_ai.providers.waha import is_waha_opt_out

from . import agenda, crm
from .agenda_forms import Day, Edit, Ref
from .agenda_rules import require


def migrate(db):
    db.execute("""
        CREATE TABLE IF NOT EXISTS care_tasks (
            id text PRIMARY KEY, source text UNIQUE NOT NULL, body jsonb NOT NULL
        );
        CREATE TABLE IF NOT EXISTS care_commands (
            actor text NOT NULL, operation text NOT NULL, digest text NOT NULL,
            PRIMARY KEY(actor,operation)
        )
    """)


class Change(Edit):
    op: Literal["create", "assign", "later", "done"]
    customer: Ref | None = None
    reason: str = Field(default="", max_length=240)
    due: Day | None = None
    owner: str = Field(default="", max_length=120)
    urgent: bool = False


def _save(db, row, event, now, actor="Lívia"):
    row["version"] += 1
    row["history"].append(dict(at=now.isoformat(), actor=actor, event=event))
    db.execute(
        """INSERT INTO care_tasks VALUES(?,?,?::jsonb)
        ON CONFLICT(id) DO UPDATE SET body=excluded.body""",
        (row["id"], row["source"], canonical(row)),
    )


def _new(source, customer, reason, action, due, *, urgent=False, owner="", kind="manual"):
    return dict(
        id=uuid4().hex,
        source=source,
        customer=customer,
        reason=reason,
        action=action,
        due=due,
        urgent=urgent,
        owner=owner,
        kind=kind,
        version=0,
        history=[],
        status="open",
    )


def relink(db, old, customer):
    zone, manager = db.execute("SELECT zone,manager FROM agenda_control").fetchone()
    now = datetime.now(ZoneInfo(zone))
    for (row,) in db.execute("SELECT body FROM care_tasks WHERE body->>'customer'=?", (old,)):
        row["customer"] = customer
        _save(db, row, "Vínculo conferido", now, manager)


def _signals(person, chat, now):
    """Only explicit requests and observed states. A quote by itself is not a reminder."""
    cid = person["id"]
    if chat and (
        chat.get("draft_revision")
        or any(
            is_waha_opt_out(line)
            for m in chat["messages"]
            if m["author"] == "Cliente"
            for line in m["text"].splitlines()
        )
    ):
        return
    if person.get("identityReview"):
        yield _new(
            f"identity:{cid}:{person['version']}",
            cid,
            "Outro nome na conversa",
            "Conferir a titular na ficha",
            now.date().isoformat(),
            urgent=True,
            kind="identity",
        )
        return
    items = (chat or {}).get("messages", [])
    ask = next((m for m in reversed(items) if m["author"] == "Cliente"), None)
    issue = (chat or {}).get("issue") or {}
    requested = False
    for lead in person["leads"]:
        if not lead["action"] or lead["stage"] not in (
            "interest",
            "requested",
            "quoted",
            "maintenance",
        ):
            continue
        call = lead["stage"] == "requested"
        # An old commercial callback must never hide a new operational incident.
        # Coalesce only a callback derived from this exact inbound.
        same = call and ask and lead.get("callbackAt") == ask["at"]
        if same and issue.get("resolved"):
            continue
        requested |= bool(same)
        yield _new(
            "lead:" + lead["id"] + ":" + str(lead.get("actionVersion", lead["version"])),
            cid,
            lead["priority"] + " · " + lead["name"],
            lead["action"],
            lead["due"] or lead["at"][:10],
            kind="return" if call else "lead",
            urgent=bool(same and chat["pending"]),
        )
    if not chat or not ask:
        return
    last = items[-1]
    pending = chat["pending"]
    stamp = issue.get("since", ask["at"]) if pending else ask["at"]
    at = datetime.fromtimestamp(stamp / 1000, now.tzinfo)
    due = at.date()
    txt = ask["text"].lower()
    photo = txt.startswith("[foto]")
    callback = (
        not requested
        and re.search(
            r"\b(?:me (?:retorn[ae]|ligue|liga|cham[ae]|avis[ae])|"
            r"(?:quero|aguardo|peço) (?:um )?retorno|(?:me )?retornar (?:hoje|amanhã))\b",
            txt,
        )
        and not re.search(r"\b(?:não|dispenso|desisti|pare)\b", txt)
    )
    promise = last["author"] == "Você" and re.search(
        r"\b(?:te retorno|vou te (?:ligar|chamar|retornar)|volto a falar)\b", last["text"].lower()
    )
    if pending:
        reason = issue.get("reason", "")
        if not reason or "·" in reason or "Falha" in reason:
            reason = "Dúvida sem resposta"
        if photo:
            reason = "Foto para avaliação"
        elif callback:
            reason = "Pediu retorno"
        if callback and "amanhã" in txt:
            due += timedelta(days=1)
        if not requested or photo or reason in ("Reclamação", "Problema com pagamento"):
            yield _new(
                f"chat:{chat['id']}:{stamp}",
                cid,
                reason,
                "Avaliar foto" if photo else "Responder à cliente",
                due.isoformat(),
                urgent=True,
                kind="photo" if photo else "chat",
            )
    elif (
        not issue.get("resolved")
        and last["author"] == "Cliente"
        and not requested
        and not chat["processing"]
        and (photo or callback or ("?" in txt and now - at >= timedelta(minutes=5)))
    ):
        kind, reason, action = (
            ("photo", "Foto para avaliação", "Avaliar foto")
            if photo
            else ("return", "Pediu retorno", "Retornar à cliente")
            if callback
            else ("answer", "Dúvida sem resposta", "Conferir conversa")
        )
        if callback and "amanhã" in txt:
            due += timedelta(days=1)
        yield _new(
            f"in:{chat['id']}:{stamp}",
            cid,
            reason,
            action,
            due.isoformat(),
            urgent=not callback,
            kind=kind,
        )
    if promise:
        day = datetime.fromtimestamp(last["at"] / 1000, now.tzinfo).date()
        if "amanhã" in last["text"].lower():
            day += timedelta(days=1)
        yield _new(
            f"out:{chat['id']}:{last['at']}",
            cid,
            "Retorno prometido",
            "Conferir o combinado",
            day.isoformat(),
            kind="return",
        )


def _sync(db, people, chats, now):
    rows = {r["source"]: r for (r,) in db.execute("SELECT body FROM care_tasks")}
    wanted = {}
    for person in people.values():
        chat = chats.get(person["conversation"])
        if chat:
            chat.update(
                customer=person["id"],
                customerVersion=person["version"],
                name=person["name"] or chat["name"],
            )
        if person["kind"] == "customer":
            for task in _signals(person, chat, now):
                wanted[task["source"]] = task
    for source, task in wanted.items():
        if source not in rows:
            _save(db, task, "Criada", now)
            rows[source] = task
        else:
            row = rows[source]
            # An identity review or accidental reclassification temporarily
            # hides a source. Restore it only if the very same signal still
            # exists, never if somebody has already resolved the task.
            restore = row["status"] == "cancelled" and row.pop("awaitingIdentity", False)
            if restore:
                row["status"] = "open"
            if row["status"] != "open":
                continue
            changed = {
                key: task[key]
                for key in ("customer", "reason", "action", "urgent", "kind")
                if row[key] != task[key]
            }
            if changed or restore:
                row.update(changed)
                _save(db, row, "Cadastro conferido" if restore else "Pedido atualizado", now)
    for source, row in rows.items():
        if row["status"] != "open" or row["kind"] == "manual" or source in wanted:
            continue
        p = people.get(row["customer"])
        chat = p and chats.get(p["conversation"])
        # Resolution ends an episode. A new request gets a new source.
        resolved = chat and (chat.get("issue") or {}).get("resolved") and source.startswith("chat:")
        row["status"] = "done" if resolved else "cancelled"
        if not resolved and p and (p["kind"] != "customer" or p.get("identityReview")):
            row["awaitingIdentity"] = True
        _save(db, row, "Resolvida na conversa" if resolved else "Sem ação pendente", now)
    return {r["id"]: r for r in rows.values() if r["customer"] in people}


def _change(db, form, rows, people, now, actor, owners):
    digest = sha256(canonical(form.model_dump()).encode()).hexdigest()
    old = db.execute(
        "SELECT digest FROM care_commands WHERE actor=? AND operation=?", (actor, form.key)
    ).fetchone()
    if old:
        if old[0] != digest:
            raise HTTPException(409)
        return
    if form.due:
        try:
            due = date.fromisoformat(form.due)
        except ValueError:
            raise HTTPException(422, "Confira a data.") from None
        if form.op == "later":
            require(due > now.date(), "Escolha uma data futura.")
    require(form.owner in ("", *owners), "Escolha um responsável da equipe.")
    if form.op == "create":
        require(
            form.customer in people
            and people[form.customer]["kind"] == "customer"
            and form.reason
            and form.due
            and not form.id,
            "Escolha a cliente, o motivo e uma data.",
        )
        row = _new(
            "manual:" + uuid4().hex,
            form.customer,
            form.reason,
            "Conferir tarefa",
            form.due,
            urgent=form.urgent,
            owner=form.owner,
        )
        event = "Criada"
    else:
        row = rows.get(form.id)
        if not row or row["version"] != form.version or row["status"] != "open":
            raise HTTPException(409, "A tarefa mudou. Confira a fila.")
        if form.op == "assign":
            row["owner"] = form.owner
            event = "Responsável · " + (form.owner or "Equipe")
        elif form.op == "later":
            require(form.due, "Escolha uma data.")
            row["due"] = form.due
            if "owner" in form.model_fields_set:
                row["owner"] = form.owner
            event = "Adiada para " + due.strftime("%d/%m/%Y")
        else:
            require(not row["source"].startswith("chat:"), "Assuma e resolva pela conversa.")
            require(row["kind"] != "identity", "Confirme a titular na ficha da cliente.")
            row["status"] = "done"
            event = "Resolvida"
    _save(db, row, event, now, actor)
    db.execute("INSERT INTO care_commands VALUES(?,?,?)", (actor, form.key, digest))


def snapshot(store, member, chats, form=None):
    with store._connect() as db:
        agenda.allowed(
            not agenda.restricted(store, member)
            and store.channel == "simulation-" + member["company"]
        )
        zone = db.execute("SELECT zone FROM agenda_control FOR UPDATE").fetchone()[0]
        now = datetime.now(ZoneInfo(zone))
        today = now.date().isoformat()
        crm_data = crm.snapshot(store, member)
        people = {p["id"]: p for p in crm_data["customers"]}
        owners = ["Recepção", "Gerência"] + [
            s["name"]
            for (s,) in db.execute(
                "SELECT body FROM agenda_records WHERE kind='staff' ORDER BY seq"
            )
        ]
        rows = _sync(db, people, {c["id"]: c for c in chats}, now)
        if form:
            _change(db, form, rows, people, now, member["email"], owners)
        result = sorted(
            rows.values(),
            key=lambda r: (r["kind"] == "lead", not r["urgent"], r["due"], r["history"][0]["at"]),
        )
        count = len({r["customer"] for r in result if r["status"] == "open" and r["due"] <= today})
        return dict(today=today, zone=zone, owners=owners, items=result, count=count, crm=crm_data)


def install(app, access):
    @app.post("/api/tasks")
    def change(request: Request, form: Change):
        with access(request, True) as (store, member):
            snapshot(store, member, store.view()["chats"], form)
            return {"saved": True}
