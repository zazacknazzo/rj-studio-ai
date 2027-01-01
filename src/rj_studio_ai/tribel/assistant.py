"""Operational tools shared by the guided rehearsal and the authorized receptionist.

A plan is an untrusted suggestion. Only the current participant's explicit answer
to a delivered proposal can submit a booking or a request for human review.
"""

from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from hashlib import sha256
from typing import Literal
from uuid import uuid4

from fastapi import HTTPException
from pydantic import Field

from rj_studio_ai.knowledge_versions import canonical
from rj_studio_ai.livia_pg import agenda, crm
from rj_studio_ai.livia_pg.agenda_catalog import offers
from rj_studio_ai.livia_pg.agenda_forms import Day, Minute, Ref, standard_phone
from rj_studio_ai.livia_pg.crm_values import _plain
from rj_studio_ai.livia_pg.identity import Form

from . import business, cases, catalogue
from .contracts import Name, text
from .desk import Desk, View

Action = Literal[
    "say",
    "clarify",
    "fact",
    "price",
    "slots",
    "book",
    "move",
    "cancel",
    "remove",
    "brief",
    "handoff",
]
Risk = Literal["routine", "medical", "legal", "exception", "dispute", "uncertain", "human"]


class Part(Form):
    staff: Ref
    service: Ref
    start: Minute


class Choice(Form):
    action: Action
    risk: Risk
    speech: text(1400, 0) = ""
    topic: text(100, 0) = ""
    service: Ref | None = None
    name: Name | None = None
    day: Day | None = None
    items: list[Part] = Field(default_factory=list, max_length=10)
    visit: Ref | None = None
    project: Ref | None = None
    title: Name | None = None
    fields: dict[str, text(500)] = Field(default_factory=dict, max_length=12)


@dataclass(frozen=True)
class Turn:
    body: str
    route: Literal["send", "draft", "handoff"] = "send"
    reason: str | None = None
    proposal: dict | None = None
    effect: dict | None = None


def automated(v):
    """Internal only. This never selects an owner, company or role from client input."""
    m = v.company
    assistant = Desk(
        v.db,
        m.tenant,
        m.name,
        v.member["manager_versions"],
        modules=m.entitlements,
        restrictions=v.desk.contact_restrictions,
        automated=True,
    )
    return View(replace(m, actor="assistente"), assistant, v.member)


def handoff(reason, body=""):
    return Turn(body, route="handoff", reason=reason)


def assert_safe(condition, code="review"):
    if not condition:
        raise HTTPException(409, code)


def tag(value):
    return sha256(canonical(value).encode()).hexdigest()


def spoken_day(day):
    return date.fromisoformat(day).strftime("%d/%m/%Y")


def same_phone(a, b):
    return standard_phone(a) == standard_phone(b)


def person(v, t):
    # Keep the conversation even when its stored phone was edited. The two
    # candidate digit strings cover every match of standard_phone, including
    # a Brazilian local number. Only the linked row may supply a profile.
    number = standard_phone(t["peer"])
    phones = [number]
    if number.startswith("55") and len(number) in (12, 13):
        phones.append(number[2:])
    customer = None
    for phone, row in v.db.execute(
        """SELECT body->>'phone', CASE WHEN body->>'conversation'=%(thread)s THEN body END
           FROM agenda_records WHERE kind='customers' AND (body->>'conversation'=%(thread)s
              OR regexp_replace((body->>'phone') COLLATE "C", '[^0-9]', '', 'g')
                   = ANY(%(phones)s))""",
        dict(thread=t["id"], phones=phones),
    ):
        if row is not None:
            assert_safe(not customer and same_phone(row["phone"], t["peer"]), "identity")
            customer = row
        elif phone:
            assert_safe(not same_phone(phone, t["peer"]), "identity")
    if customer:
        key = customer["id"]
    else:
        provisional = v.db.execute(
            "SELECT id FROM crm_contacts WHERE conversation=%s AND phone=%s",
            (t["id"], t["peer"]),
        ).fetchone()
        assert_safe(provisional, "identity")
        key = provisional[0]
    profile = crm._profile(v.desk.tx, key)
    assert_safe(
        not profile.get("identityReview") and profile.get("kind", "customer") == "customer",
        "identity",
    )
    return customer


@dataclass(frozen=True)
class CalendarView:
    """Read-only inputs to a proposal. Occupancy and all writes still go through Agenda."""

    now: datetime
    staff: dict
    services: dict
    visits: dict


def personal_visits(v, customer, now):
    if not customer:
        return {}
    day = now.date().isoformat()
    return {
        key: r
        for key, r in v.db.execute(
            """SELECT id, body FROM agenda_records WHERE kind='visits'
                AND body->>'customer'=%s AND body->>'day'>=%s ORDER BY seq""",
            (customer["id"], day),
        )
        if r["customer"] == customer["id"]
        and r["sender"] in (None, customer["id"])
        and r["status"] in {"pending", "booked", "confirmed"}
        and (r["day"], r["start"]) > (day, now.hour * 60 + now.minute)
    }


def calendar_view(v, customer=None, *, now=None):
    v.company.require("agenda")
    agenda.allowed(not v.desk.manual_only)
    now = now or cases.local(v)
    staff = dict(v.db.execute("SELECT id,body FROM agenda_records WHERE kind='staff' ORDER BY seq"))
    return CalendarView(
        now,
        staff,
        {s["id"]: s for s in offers(v.desk.profile.edition)},
        personal_visits(v, customer, now),
    )


def in_horizon(now, day):
    return bool(day) and now.date() <= date.fromisoformat(day) <= now.date() + timedelta(days=366)


def request(v, t, c, customer):
    """Build an exact confirmed visit from current catalogue, permissions and versions."""
    calendar = calendar_view(v, customer if c.visit else None)
    surname = (customer or {}).get("name") or c.name
    previous = None
    if c.action in {"cancel", "remove", "move"} or c.visit:
        previous = calendar.visits.get(c.visit)
        assert_safe(previous and c.action in {"slots", "cancel", "remove", "move"})
    old = {}
    notice = ""
    if previous:
        old = dict(id=previous["id"], version=previous["version"])
        notice = (
            spoken_day(previous["day"])
            + " às "
            + agenda.clock(previous["start"])
            + " · "
            + ", ".join(i["name"] for i in previous["items"])
        )
    if c.action == "remove":
        assert_safe(not c.items and not c.day and c.service)
        remove = [i for i in previous["items"] if i["service"] == c.service]
        keep = [i for i in previous["items"] if i["service"] != c.service]
        assert_safe(len(remove) == 1 and keep)
        lines = ", ".join(i["name"] + " às " + agenda.clock(i["start"]) for i in keep)
        return (
            dict(op="cancel_stage", service=c.service, **old),
            f"Retirar somente {remove[0]['name']} da visita de {notice}. Mantidos · {lines}",
        )
    if c.action == "cancel":
        assert_safe(not c.items and not c.day and not c.service)
        return (
            dict(op="status", status="cancelled", **old),
            "Cancelar a visita inteira de " + notice,
        )
    assert_safe(in_horizon(calendar.now, c.day))
    assert_safe(c.items)
    people = calendar.staff
    items = []
    lines = []
    for part in c.items:
        worker = people.get(part.staff)
        service = calendar.services.get(part.service)
        assert_safe(worker and service)
        items.append(dict(**part.model_dump(), staffVersion=worker["version"]))
        lines.append(
            f"{agenda.clock(part.start)} · {service['name']} com {worker['name']}"
            f" · {service['price']}"
        )
    if previous:
        # Moving cannot silently discard a stage or change a service.
        assert_safe(
            sorted(i["service"] for i in previous["items"]) == sorted(i["service"] for i in items)
        )
    form = dict(day=c.day, items=items, publication=v.desk.profile.version, **old)
    current = dict(customer=(customer or {}).get("id"), sender=(previous or {}).get("sender"))
    result = agenda.execute(
        v.desk,
        None,
        dict(op="slots", key=uuid4().hex, conversation=t["id"], **form, **current),
        ai=True,
    )
    # Agenda also serves people and can return days beyond the assistant's
    # confirmation horizon. A suggested day must still be selectable today.
    alternatives = [o for o in result["alternatives"] if in_horizon(calendar.now, o["day"])]
    exact = {"day": c.day, "start": min(i["start"] for i in items)}
    if c.action == "slots" or exact not in alternatives:
        if not alternatives:
            return (
                None,
                "Não encontrei vaga para essa combinação. Quer tentar outra data?",
            )
        options = "\n".join(
            f"{spoken_day(o['day'])} às {agenda.clock(o['start'])}" for o in alternatives[:3]
        )
        label = " + ".join(
            calendar.services[i["service"]]["name"] + " com " + people[i["staff"]]["name"]
            for i in items
        )
        return None, f"Encontrei estas opções para {label}\n{options}\nQual prefere?"
    assert_safe(surname)
    prefix = (
        "Remarcar a visita de " + notice + " para " if previous else "Agendar para "
    ) + spoken_day(c.day)
    return (
        dict(op="visit", status="confirmed", sender=current["sender"], **form),
        f"{prefix} · {surname}\n" + "\n".join(lines),
    )


def briefing(v, c, customer):
    v.company.require("intake")
    v.company.require("tasks")
    labels = cases.labels(v)
    assert_safe(c.fields and c.fields.keys() <= labels.keys())
    assert_safe(
        "subject" in c.fields or ("projects" in v.company.modules and "objective" in c.fields)
    )
    assert_safe(all("\n" not in value for value in c.fields.values()))
    if c.project:
        assert_safe(customer and not c.title)
        row = v.db.execute(
            """SELECT title,revision FROM cases WHERE id=%s AND customer=%s
                      AND closed_at IS NULL""",
            (c.project, customer["id"]),
        ).fetchone()
        assert_safe(row)
        title, version = row
    else:
        assert_safe(c.title)
        title, version = c.title, None
        if customer:
            assert_safe(
                not v.db.execute(
                    """SELECT 1 FROM cases WHERE customer=%s
                  AND lower(title)=lower(%s) AND closed_at IS NULL""",
                    (customer["id"], title),
                ).fetchone()
            )
    item = dict(op="case", id=c.project, revision=version, title=c.title, fields=c.fields)
    who = (customer or {}).get("name") or c.name
    assert_safe(who)
    summary = "\n".join(f"{label} · {c.fields[k]}" for k, label in labels.items() if k in c.fields)
    return item, f"Enviar para análise da equipe · {title} · {who}\n{summary}"


def proposal(v, t, c, config, epoch):
    customer = person(v, t)
    if c.action == "brief":
        action, words = briefing(v, c, customer)
    else:
        action, words = request(v, t, c, customer)
    if action is None:
        return Turn(words)
    if config["details"].autonomy != "confirm":
        return handoff("permission", words)
    assert_safe(len(words) <= 2400)
    pending = dict(
        choice=c.model_dump(),
        action=action,
        thread=t["id"],
        channel=t["channel"],
        epoch=epoch,
        revision=config["revision"],
        policy=v.company.policy,
        person=tag(customer) if customer else None,
        summary=words,
        deadline=int((cases.local(v) + timedelta(minutes=10)).timestamp()),
    )
    ask = (
        "Responda CONFIRMO CANCELAMENTO para cancelar."
        if c.action == "cancel"
        else "Responda CONFIRMO RETIRADA para retirar somente essa etapa."
        if c.action == "remove"
        else "Posso enviar o pedido para análise?"
        if c.action == "brief"
        else "Posso confirmar essa visita?"
    )
    return Turn(f"{words}\n\n{ask}", proposal=pending)


def published(v, c, details):
    table = {"hours": details.hours, "address": details.address, "about": details.summary}
    if c.topic in table:
        return table[c.topic]
    results = [
        item.statement
        for item in v.desk.profile.edition.items
        if item.category not in {"price", "service"} and item.topic == c.topic
    ]
    return results[0] if len(results) == 1 else ""


def plan(v, t, c, epoch):
    if t["mode"] != "auto":
        return handoff("manual")
    cfg = business.current(v.db)
    details = cfg["details"]
    if c.risk != "routine" or c.action == "handoff":
        return handoff("review." + c.risk)
    try:
        if c.action == "price" or (c.action == "fact" and c.topic == "service" and c.service):
            evidence = catalogue.evidence(v.desk.profile.edition, c.service)
            if not evidence or "project" in v.company.safeguards:
                return handoff("price")
            result = Turn(evidence)
        elif c.action == "fact":
            result = Turn(published(v, c, details))
        elif c.action == "clarify":
            subjects = {
                "welcome": "Saudação e apresentação como assistente virtual.",
                "day": "Perguntar data e hora de preferência.",
                "what": "Perguntar que atendimento a pessoa busca.",
                "name": "Perguntar o nome para o atendimento.",
                "project": "Perguntar qual projeto ou entrega precisa de atenção.",
                "contact": "Perguntar por qual meio e em que horário pode receber um retorno.",
                "staff": "Perguntar se deseja alguém da equipe em especial.",
                "identity": "Informar o nome e que é atendente virtual da empresa.",
            }
            assert_safe(c.topic in subjects)
            result = Turn(subjects[c.topic])
        elif c.action == "say":
            # In protected industries only reviewed facts and operational tools
            # can be sent autonomously. Free prose is a suggestion for a person.
            result = Turn(c.speech)
            if (
                v.company.safeguards
                or v.desk.profile.edition.personality.response_mode == "constrained"
            ):
                return Turn(c.speech, "draft", "protected")
        else:
            result = proposal(v, t, c, cfg, epoch)
        if not result.body.strip():
            return handoff("missing")
        if details.autonomy == "draft":
            return Turn(result.body, "draft", "draft")
        return result
    except (HTTPException, ValueError, OverflowError):
        return handoff("verify")


def decision(texts, pending):
    if not pending or len(texts) != 1:
        return None
    value = _plain(texts[0]).strip().strip("!.").strip()
    if value in ("nao", "nao quero", "deixa pra la", "nao confirmo"):
        return False
    if pending["choice"]["action"] == "remove":
        return True if value == "confirmo retirada" else None
    if pending["choice"]["action"] == "cancel":
        return True if value == "confirmo cancelamento" else None
    if value in (
        "sim",
        "pode",
        "pode sim",
        "sim, pode",
        "pode confirmar",
        "confirmo",
        "sim, confirmo",
    ):
        return True
    return None


def proposal_valid(v, pending):
    return bool(pending and pending["deadline"] > cases.local(v).timestamp())


def accept(v, t, epoch, texts):
    pending = t["pending"]
    if t["mode"] != "auto":
        return handoff("manual")
    vote = decision(texts, pending)
    if vote is None:
        return handoff("confirmation")
    cfg = business.current(v.db)
    if not vote:
        return Turn("Tudo bem, deixei como estava.")
    try:
        with v.db.transaction():
            assert_safe(proposal_valid(v, pending))
            c = Choice.model_validate(pending["choice"])
            refreshed = proposal(v, t, c, cfg, epoch).proposal
            assert_safe(refreshed and dict(refreshed, deadline=pending["deadline"]) == pending)
            assert_safe(proposal_valid(v, pending))
            customer = person(v, t)
            ref = tag([t["id"], pending])
            if not customer:
                preferences = v.db.execute(
                    """SELECT p.body->>'preferences' FROM crm_contacts c
                         LEFT JOIN crm_profiles p USING(id) WHERE c.conversation=%s""",
                    (t["id"],),
                ).fetchone()
                assert_safe(preferences, "identity")
                record = agenda.execute(
                    v.desk,
                    None,
                    dict(
                        op="customer",
                        name=c.name,
                        phone=t["peer"],
                        preferences=preferences[0] or "",
                        conversation=t["id"],
                        key="person:" + ref,
                    ),
                    ai=True,
                )
                key = record["result"]["id"]
            else:
                key = customer["id"]
            action = pending["action"].copy()
            op = action.pop("op")
            if op == "case":
                form = cases.Proposal(
                    **action,
                    customer=key,
                    source="whatsapp",
                    source_date=cases.local(v).date().isoformat(),
                    operation=ref[:32],
                )
                saved = cases.propose(v, form, automated=True)
                words = (
                    "Registrei o pedido para análise. "
                    "Escopo, prazos e valores dependem da aprovação da equipe."
                    if "projects" in v.company.modules
                    else "Registrei seu pedido de contato para a equipe analisar."
                )
            else:
                if op == "visit":
                    action["customer"] = key
                saved = agenda.execute(
                    v.desk, None, dict(op=op, conversation=t["id"], key=ref, **action), ai=True
                )["result"]
                words = (
                    "Somente a etapa solicitada foi retirada. "
                    + pending["summary"].split("Mantidos · ")[-1]
                    + " segue na visita."
                    if op == "cancel_stage"
                    else "Visita cancelada."
                    if op == "status"
                    else "Visita remarcada!"
                    if c.action == "move"
                    else "Visita confirmada!"
                )
                if op == "visit":
                    words += (
                        "\n"
                        + spoken_day(c.day)
                        + "\n"
                        + "\n".join(pending["summary"].splitlines()[1:])
                    )
            v.record("assistant." + c.action, saved["id"])
            assert_safe(proposal_valid(v, pending))
            return Turn(words, effect=dict(kind=c.action, id=saved["id"]))
    except (HTTPException, ValueError, OverflowError):
        return handoff("changed")
