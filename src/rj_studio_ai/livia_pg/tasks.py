"""Reception's daily queue. Reconcile events by stable source, never by row position."""

import re
from contextlib import suppress
from datetime import date, datetime, timedelta
from hashlib import sha256
from typing import Literal
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi import HTTPException, Request
from pydantic import Field

from rj_studio_ai.knowledge_versions import canonical
from rj_studio_ai.livia_local.state import INTERVENTION_LABEL
from rj_studio_ai.providers.waha import is_waha_opt_out

from . import agenda, crm, crm_leads, crm_turn
from .agenda_catalog import mentions
from .agenda_chat import _day, _plain
from .agenda_forms import Day, Edit, Ref
from .agenda_rules import require
from .interpret import mode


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
    op: Literal["create", "assign", "later", "done", "answer"]
    answer: str | None = Field(default=None, max_length=360)
    cents: int | None = Field(default=None, gt=0, le=100000000)
    customer: Ref | None = None
    reason: str = Field(default="", max_length=240)
    due: Day | None = None
    owner: str = Field(default="", max_length=200)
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


def relink(db, old, customer, *, actor):
    (zone,) = db.execute("SELECT zone FROM agenda_control").fetchone()
    now = datetime.now(ZoneInfo(zone))
    for (row,) in db.execute("SELECT body FROM care_tasks WHERE body->>'customer'=?", (old,)):
        row["customer"] = customer
        _save(db, row, "Vínculo conferido", now, actor)


def await_contact(row):
    row.update(
        kind="review", reason="Pedido em conferência", action="Conferir permissão de contato"
    )


def _commitment(items, policy=None):
    """Fold the original event timeline. A social reply never closes an obligation."""
    if mode() == "contextual":
        # Only the audited decision owns a generic callback. Staff changes are
        # explicit actions on the task. Chat prose is not a delivery receipt.
        request = (policy or {}).get("generic")
        return ("request", request) if request else None
    event = None
    for line in sorted(items, key=lambda m: m["at"]):
        inbound = line["author"] == "Cliente"
        if inbound and policy is not None:
            continue
        text = _plain(line["text"])
        if inbound and (
            is_waha_opt_out(text)
            or re.search(
                r"\b(?:nao (?:precisa|quero|desejo|me)|dispenso|cancele) "
                r"(?:(?:mais|me|de|um|o) )*(?:liga[rme]?|cham[ae]r?|retorn[ao]r?)\b",
                text,
            )
        ):
            event = ("cancel", line)
        elif inbound and crm_leads.callback(text):
            event = ("request", line)
        elif line["author"] in {"Você", "Equipe"} and line.get("delivery") not in {
            "pending",
            "unknown",
            "failed",
            "sending",
            "conflict",
            "cancelled",
        }:
            if re.search(
                r"\b(?:te retorno|vou te (?:ligar|chamar|retornar)|volto a falar)\b", text
            ):
                if not crm_leads._DOUBT.search(text) and not crm_turn.conditional(text):
                    event = ("promise", line)
            elif re.search(
                r"\b(?:estou retornando|conforme combinado|retomando nosso contato)\b", text
            ):
                event = ("done", line)
    if (
        policy
        and (requested := policy.get("generic"))
        and (not event or event[1]["at"] < requested["at"])
    ):
        return "request", requested
    return event


def _return_action(action, preference):
    from .crm52 import _preferred

    if preferred := _preferred(preference):
        return f"{action} · Horário sugerido {preferred}"
    return action


def _channel_stop(chat):
    """Use the same channel control for new and already materialized tasks."""
    return any(
        is_waha_opt_out(line)
        for m in chat["messages"]
        if m["author"] == "Cliente"
        for line in m["text"].splitlines()
    )


def _lead_task(cid, lead, *, urgent=False):
    call = lead["stage"] == "requested"
    return _new(
        "lead:" + lead["id"] + ":" + str(lead.get("actionVersion", lead["version"])),
        cid,
        lead["priority"] + " · " + lead["name"],
        _return_action(lead["action"], lead.get("callbackPreferredTime"))
        if call and lead.get("automatic")
        else lead["action"],
        lead["due"] or lead["at"][:10],
        kind="return" if call else "lead",
        urgent=urgent,
    )


def changed_destination(book, customer):
    """A promise to one number must never move to another, even before the first queue read."""
    db = book.db
    for (lead,) in db.execute(
        """SELECT body FROM crm_leads WHERE customer=?
               AND body->>'visit' IS NULL AND body->>'stage'<>'lost'""",
        (customer,),
    ):
        if not lead.get("action") and lead["stage"] != "requested":
            continue
        task = _lead_task(customer, crm_leads.public(lead, {}))
        saved = db.execute(
            "SELECT body FROM care_tasks WHERE source=?", (task["source"],)
        ).fetchone()
        if saved:
            task = saved[0]
        if task["status"] == "open":
            task["status"] = "cancelled"
            _save(db, task, "Retorno cancelado após troca de telefone", book.now, book.actor)
        if lead["stage"] == "requested":
            crm_leads.remove_callback(db, lead, book.now)
        else:
            crm_leads.put(
                db,
                dict(
                    lead, action="", due=None, version=lead["version"] + 1, at=book.now.isoformat()
                ),
            )


def _signals(person, chat, now, policy=None):
    """Only explicit requests and observed states. A quote by itself is not a reminder."""
    cid = person["id"]
    if person.get("contactStopped"):
        return
    if chat and (chat.get("draft_revision") or _channel_stop(chat)):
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
    items = sorted((chat or {}).get("messages", []), key=lambda m: m["at"])
    event = _commitment(items, policy)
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
        if call and policy and lead["service"] in policy.get("blocked", []):
            continue
        if (
            call
            and event
            and event[0] in ("cancel", "done")
            and lead.get("callbackAt", float("inf")) <= event[1]["at"]
        ):
            continue
        # An old commercial callback must never hide a new operational incident.
        # Coalesce only a callback derived from this exact inbound.
        same = call and ask and lead.get("callbackAt") == ask["at"]
        if same and issue.get("resolved"):
            continue
        requested |= bool(same)
        task = _lead_task(cid, lead, urgent=bool(same and chat["pending"]))
        if call and policy and (policy.get("pending") or lead["service"] in policy.get("hold", [])):
            await_contact(task)
        yield task
    if not chat or not ask:
        return
    last = items[-1]
    pending = chat["pending"]
    stamp = issue.get("since", ask["at"]) if pending else ask["at"]
    at = datetime.fromtimestamp(stamp / 1000, now.tzinfo)
    due = at.date()
    # A transport photo marker or punctuation in customer prose cannot
    # classify a contextual conversation. Pending states are authoritative.
    txt = "" if mode() == "contextual" else ask["text"].lower()
    photo = txt.startswith("[foto]")
    callback = bool(event and event[0] == "request" and event[1] == ask and not requested)
    if event and event[0] in ("promise", "request"):
        kind, origin = event
        promise = kind == "promise"
        represented = any(lead.get("callbackAt") == origin["at"] for lead in person["leads"])
        base = datetime.fromtimestamp(origin["at"] / 1000, now.tzinfo).date()
        scheduled = origin.get("due")
        if not scheduled and mode() != "contextual":
            scheduled = _day(_plain(origin["text"]), base)
        # A later human confirmation of the same named obligation is one
        # task. Different dates, subjects and unspecified promises stay distinct.
        if promise and scheduled:
            obligations = [
                lead
                for lead in person["leads"]
                if lead["stage"] == "requested"
                and lead["due"] == scheduled
                and lead.get("callbackAt", float("inf")) <= origin["at"]
            ]
            matches = list(mentions(_plain(origin["text"]), obligations))
            represented |= len(matches) == 1 and matches[0][1] is not None
        denied = policy and "*" in policy.get("blocked", [])
        if (
            not denied
            and not represented
            and (promise or not (issue.get("resolved") and origin == ask))
        ):
            task = _new(
                f"{'out' if promise else 'in'}:{chat['id']}:{origin['at']}",
                cid,
                "Retorno prometido" if promise else "Pediu retorno",
                "Conferir o combinado"
                if promise
                else _return_action("Retornar à cliente", origin.get("preferred_time")),
                scheduled or base.isoformat(),
                urgent=bool(callback and pending),
                kind="return",
            )
            # A generic commitment has no proven service boundary. A scoped
            # restriction can intersect it, so preserve it only for review.
            if policy and (policy.get("pending") or policy.get("hold") or policy.get("blocked")):
                await_contact(task)
            yield task
    if pending:
        reason = issue.get("reason") or ""
        intervention = reason.startswith(INTERVENTION_LABEL)
        if not intervention and (not reason or "·" in reason or "Falha" in reason):
            reason = "Dúvida sem resposta"
        if photo:
            reason = "Foto para avaliação"
        if (
            not (requested or callback)
            or photo
            or intervention
            or reason in ("Reclamação", "Problema com pagamento")
        ):
            check_contact = policy and (
                policy.get("pending")
                or any(e["kind"] == "refuse" for e in policy.get("events", []))
            )
            yield _new(
                f"chat:{chat['id']}:{stamp}",
                cid,
                reason,
                "Avaliar foto"
                if photo
                else "Conferir se cabe resposta"
                if check_contact
                else "Conferir conversa agora"
                if intervention
                else "Responder à cliente",
                due.isoformat(),
                urgent=True,
                kind="photo" if photo else "chat",
            )
    elif (
        not issue.get("resolved")
        and last["author"] == "Cliente"
        and not requested
        and not callback
        and not chat["processing"]
        and (photo or ("?" in txt and now - at >= timedelta(minutes=5)))
    ):
        kind, reason, action = (
            ("photo", "Foto para avaliação", "Avaliar foto")
            if photo
            else ("answer", "Dúvida sem resposta", "Conferir conversa")
        )
        yield _new(
            f"in:{chat['id']}:{stamp}",
            cid,
            reason,
            action,
            due.isoformat(),
            urgent=True,
            kind=kind,
        )


def _capture_intakes(db, people, now):
    """Project the isolated external book. Live channels own their own inbox episodes."""
    by_chat = {
        p["conversation"]: p["id"]
        for p in people.values()
        if p["kind"] == "customer" and not p.get("identityReview") and p["conversation"]
    }
    for ref, episode, services, day, period, professional in db.execute(
        """SELECT ids.opaque_id, i.episode_token, i.desired_service, i.preferred_day,
                  i.preferred_time, i.professional_preference
             FROM private_external e
             JOIN appointment_intakes i ON i.conversation_id=e.conversation
             JOIN conversation_operation_ids ids USING(conversation_id)
            WHERE i.state='handoff' AND i.request_kind='interest'"""
    ):
        if ref not in by_chat:
            continue
        if day:
            # Retain the original preference on older, free-form requests.
            with suppress(ValueError):
                day = date.fromisoformat(day).strftime("%d/%m/%Y")
        details = [services, day, period, professional]
        task = _new(
            "intake:" + ref,
            by_chat[ref],
            "Pedido para a agenda externa",
            "Conferir disponibilidade · " + " · ".join(v for v in details if v),
            now.date().isoformat(),
            urgent=True,
            kind="intake",
        )
        # Bind the task version to the request, including an otherwise identical
        # replacement. The private episode token never goes to the browser.
        task["requestRevision"] = sha256(episode.encode()).hexdigest()
        yield task


def _answered_intervention(db, row, chat):
    """The live desk removes the issue after resolution. Retain its actual disposition."""
    if (
        not chat
        or chat.get("pending")
        or row.get("kind") != "chat"
        or not (row.get("reason") or "").startswith(INTERVENTION_LABEL)
    ):
        return False
    episode = db.execute(
        """SELECT h.activated_at, h.released_at FROM conversation_handoffs h
           JOIN conversation_operation_ids i USING (conversation_id)
           WHERE i.opaque_id=? AND h.active=0 AND h.released_at IS NOT NULL
             AND h.reason_code='immediate_intervention'""",
        (chat["id"],),
    ).fetchone()
    if not episode:
        return False
    start, end = (int(datetime.fromisoformat(value).timestamp() * 1000) for value in episode)
    if row["source"] != f"chat:{chat['id']}:{start}":
        return False
    # These messages are already scoped to the operator's participant and channel.
    return any(
        m["author"] == "Equipe"
        and start <= m["at"] <= end
        and m.get("delivery") in {"accepted", "sent", "delivered", "read"}
        and not m.get("incident")
        for m in chat["messages"]
    )


def _sync(db, people, chats, now, *, capture=False, modules=None, complete=True):
    rows = {r["source"]: r for (r,) in db.execute("SELECT body FROM care_tasks")}
    policies = crm_turn.policies(db)
    wanted = {}
    if capture:
        for intake in _capture_intakes(db, people, now):
            wanted[intake["source"]] = intake
    if mode() == "contextual":
        from .team_review import pending_receipts

        for receipt in pending_receipts(db, people, now):
            wanted[receipt["source"]] = receipt
    for person in people.values():
        chat = chats.get(person["conversation"])
        if chat:
            chat.update(
                customer=person["id"],
                customerVersion=person["version"],
                name=person["name"] or chat["name"],
            )
        if person["kind"] == "customer":
            for task in _signals(person, chat, now, crm_turn.policy(policies, person)):
                wanted[task["source"]] = task
    if modules is not None:
        allowed_cases = {
            case
            for case, kind in db.execute("SELECT id,kind FROM cases")
            if kind == "intake" or "projects" in modules
        }

        def visible(source):
            if source.startswith("lead:"):
                return "pipeline" in modules
            if source.startswith("case:"):
                return "intake" in modules and source.split(":")[1] in allowed_cases
            if source.startswith(("chat:", "in:", "out:")):
                return "inbox" in modules
            return True

        rows = {k: v for k, v in rows.items() if visible(k)}
        wanted = {k: v for k, v in wanted.items() if visible(k)}
    for source, task in wanted.items():
        if source not in rows:
            _save(db, task, "Criada", now)
            rows[source] = task
        else:
            row = rows[source]
            # An identity review or accidental reclassification temporarily
            # hides a source. Restore it only if the very same signal still
            # exists, never if somebody has already resolved the task.
            restore = row["status"] == "cancelled" and (
                row.pop("awaitingIdentity", False) or row["kind"] == "communication"
            )
            if restore:
                row["status"] = "open"
            updated = task.get("requestRevision") != row.get("requestRevision")
            if updated and row["status"] != "open":
                row.update(status="open", due=task["due"], owner="")
            if row["status"] != "open":
                continue
            changed = {
                key: task[key]
                for key in ("customer", "reason", "action", "urgent", "kind")
                if row[key] != task[key]
            }
            if updated:
                changed["requestRevision"] = task["requestRevision"]
            if changed or restore:
                row.update(changed)
                event = "Cadastro conferido" if restore else "Pedido atualizado"
                if restore and row["kind"] == "communication":
                    event = "Entrega em revisão"
                _save(db, row, event, now)
    for source, row in rows.items():
        if row["status"] != "open" or row["kind"] in ("manual", "technical") or source in wanted:
            continue
        if people.get(row["customer"], {}).get("contactStopped") and source.startswith(
            ("lead:", "chat:", "in:", "out:")
        ):
            row["status"] = "cancelled"
            event = (
                "Retorno suspenso por restrição no número"
                if people[row["customer"]].get("destinationStopped")
                else "Contato recusado"
            )
            _save(db, row, event, now)
            continue
        if not complete and source.startswith(("chat:", "in:", "out:")):
            # An absent integration is not evidence of a resolved conversation.
            continue
        p = people.get(row["customer"])
        chat = p and chats.get(p["conversation"])
        if (
            row["kind"] in ("return", "review")
            and chat
            and p["kind"] == "customer"
            and not p.get("identityReview")
        ):
            policy = crm_turn.policy(policies, p)
            opted_out = _channel_stop(chat)
            if not opted_out and policy and policy.get("pending") and row["kind"] == "review":
                continue
            event = _commitment(chat["messages"], policy)
            if not opted_out and event and event[0] in ("done", "cancel"):
                row["status"] = "done" if event[0] == "done" else "cancelled"
                _save(
                    db, row, "Retorno cumprido" if event[0] == "done" else "Retorno dispensado", now
                )
                continue
            if (
                not opted_out
                and source.startswith(("in:", "out:"))
                and not (policy and "*" in policy.get("blocked", []))
            ):
                # Scrolling old messages out of a paged history isn't a cancellation.
                if not event or event[1]["at"] <= int(source.rsplit(":", 1)[1]):
                    continue
                row["status"] = "cancelled"
                _save(db, row, "Retorno reagendado", now)
                continue
        # Resolution ends an episode. A new request gets a new source.
        resolved = chat and (chat.get("issue") or {}).get("resolved") and source.startswith("chat:")
        if not resolved and source.startswith("chat:"):
            resolved = _answered_intervention(db, row, chat)
        row["status"] = "done" if resolved else "cancelled"
        if not resolved and p and (p["kind"] != "customer" or p.get("identityReview")):
            row["awaitingIdentity"] = True
        _save(db, row, "Resolvida na conversa" if resolved else "Sem ação pendente", now)
    return {r["id"]: r for r in rows.values() if r["customer"] in people}


def _change(db, form, rows, people, now, actor, owners, manager, grants):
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
        if form.op in ("create", "later"):
            require(due >= now.date(), "Escolha hoje ou uma data futura.")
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
        technical = row["kind"] == "technical"
        delegated = form.owner
        if technical:
            # Assignment, deferral and closing must not bypass the decision owner.
            agenda.allowed(actor in (manager, row["owner"]))
            if form.op == "assign" or form.op == "later" and "owner" in form.model_fields_set:
                delegated = manager if form.owner == "Gerência" else form.owner
                require(delegated in grants, "Escolha uma pessoa responsável pela decisão.")
                if delegated == manager:
                    row.pop("ownerGrant", None)
                else:
                    row["ownerGrant"] = grants[delegated]
        if form.op == "answer":
            from .team_review import answer

            answer(db, row, form, now, actor)
            event = "Decisão liberada para a próxima resposta"
        elif form.op == "assign":
            row["owner"] = delegated
            event = "Responsável · " + (delegated or "Equipe")
        elif form.op == "later":
            require(form.due, "Escolha uma data.")
            earlier = form.due < row["due"]
            row["due"] = form.due
            if "owner" in form.model_fields_set:
                row["owner"] = delegated
            event = ("Antecipada para " if earlier else "Adiada para ") + due.strftime("%d/%m/%Y")
        else:
            require(not row["source"].startswith("chat:"), "Assuma e resolva pela conversa.")
            require(not row["source"].startswith("case:"), "Revise o pedido na solicitação.")
            require(row["kind"] != "identity", "Confirme a titular na ficha da cliente.")
            row["status"] = "done"
            event = "Resolvida"
    _save(db, row, event, now, actor)
    db.execute("INSERT INTO care_commands VALUES(?,?,?)", (actor, form.key, digest))


def _grants(db, member, manager):
    """Intersect the account snapshot with this company's current reception grants."""
    if "manager_versions" in member:
        # V7 supplies only the current tenant's verified owner and managers.
        agenda.allowed(manager in member["manager_versions"])
        return dict(member["manager_versions"])
    eligible = dict(
        db.execute(
            """SELECT id,(body->>'version')::int FROM agenda_records WHERE kind='grants'
        AND body->'reception'='true'::jsonb"""
        )
    )
    eligible[manager] = 0
    return {email: eligible[email] for email in member.get("operators", []) if email in eligible}


def snapshot(store, member, chats, form=None):
    with store._connect() as db:
        agenda.allowed(not agenda.restricted(store, member) and agenda.bound(store, member))
        zone, manager = db.execute("SELECT zone,manager FROM agenda_control FOR UPDATE").fetchone()
        now = datetime.now(ZoneInfo(zone))
        today = now.date().isoformat()
        crm_data = crm.snapshot(store, member)
        people = {p["id"]: p for p in crm_data["customers"]}
        grants = _grants(db, member, manager)
        desk = list(grants)
        actor = member["email"]
        if "operators" in member:
            agenda.allowed(actor in grants)
        owners = ["Recepção", "Gerência", *desk]
        if "operators" not in member:
            # Legacy import of the local fixture only. Staff names are not login IDs.
            owners.extend(
                s["name"]
                for (s,) in db.execute(
                    "SELECT body FROM agenda_records WHERE kind='staff' ORDER BY seq"
                )
            )
        rows = _sync(
            db,
            people,
            {c["id"]: c for c in chats or []},
            now,
            capture=getattr(store, "local_capture", False) or getattr(store, "manual_only", False),
            modules=getattr(store, "enabled_modules", None),
            complete=chats is not None,
        )
        for task in rows.values():
            if task["status"] != "open":
                continue
            owner = task["owner"]
            if task["kind"] == "technical":
                # A regrant with the same email is a new authority. Never turn a
                # revoked or legacy assignment into a decision by the whole desk.
                if owner != manager and (
                    owner not in grants or task.get("ownerGrant") != grants[owner]
                ):
                    task["owner"] = manager
                    task.pop("ownerGrant", None)
                    _save(db, task, "Delegação encerrada · devolvida à gerência", now)
            elif "operators" in member and "@" in owner and owner not in desk:
                task["owner"] = ""
                _save(db, task, "Responsável sem acesso · devolvida à equipe", now)
        if form:
            _change(db, form, rows, people, now, actor, owners, manager, grants)
        for task in rows.values():
            if task["kind"] == "technical":
                from . import team_review

                opened = task["status"] == "open"
                task.update(
                    canManage=opened and actor in (manager, task["owner"]),
                    canAnswer=opened and actor == task["owner"] and team_review.current(db, task),
                )
        result = sorted(
            rows.values(),
            key=lambda r: (r["kind"] == "lead", not r["urgent"], r["due"], r["history"][0]["at"]),
        )
        count = len({r["customer"] for r in result if r["status"] == "open" and r["due"] <= today})
        return dict(
            today=today,
            zone=zone,
            owners=owners,
            operators=desk,
            me=member["email"],
            items=result,
            count=count,
            crm=crm_data,
        )


def install(app, access):
    from . import assist

    @app.post("/api/tasks/transfer")
    def transfer(request: Request, form: assist.Transfer):
        with access(request, True) as (store, member), store._connect() as db:
            agenda.allowed(agenda.bound(store, member) and not agenda.restricted(store, member))
            manager = db.execute("SELECT manager FROM agenda_control FOR UPDATE").fetchone()[0]
            desk = list(_grants(db, member, manager))
            agenda.allowed(member["email"] in desk and form.owner in desk)
            # Transferring the live conversation does not delegate a technical decision.
            if hasattr(store, "transfer"):
                store.transfer(member, form, desk)
            else:
                assist.transfer(store, member, form, desk)
            return {"saved": True}

    @app.post("/api/tasks")
    def change(request: Request, form: Change):
        with access(request, True) as (store, member):
            chats = store.chats(member) if hasattr(store, "chats") else store.view()["chats"]
            snapshot(store, member, chats, form)
            return {"saved": True}
