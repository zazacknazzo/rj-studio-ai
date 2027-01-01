"""One active interest per person and published service. A visit owns its own outcome."""

import re
from datetime import date
from hashlib import sha256
from typing import Literal
from uuid import uuid4

from fastapi import HTTPException
from pydantic import Field

from rj_studio_ai.knowledge_versions import canonical

from .agenda import allowed, edited
from .agenda_catalog import mentions
from .agenda_chat import _day, _plain, _third_party, fixed_prices
from .agenda_forms import Day, Edit, Ref
from .agenda_rules import require
from .quote_proof import amounts

REASONS = {
    "interest": "Perguntou sobre o serviço",
    "quoted": "Orçamento sem agendamento",
    "requested": "Pediu retorno",
    "maintenance": "Manutenção a avaliar",
    "lost": "Encerrada pela equipe",
    "booked": "Visita agendada",
    "done": "Visita finalizada",
    "missed": "Falta registrada",
    "cancelled": "Visita cancelada",
}


class Lead(Edit):
    op: Literal["lead"]
    customer: Ref
    customerVersion: int | None = Field(default=None, ge=1)
    service: Ref
    origin: str = Field(default="Recepção", min_length=1, max_length=120)
    stage: Literal["interest", "quoted", "requested", "maintenance", "lost"]
    cents: int | None = Field(default=None, ge=0, le=999_999_999)
    objection: str = Field(default="", max_length=500)
    action: str = Field(default="", max_length=500)
    due: Day | None = None


def active(db, customer):
    return {
        r["service"]: r
        for (r,) in db.execute(
            "SELECT body FROM crm_leads WHERE customer=? "
            "AND body->>'visit' IS NULL AND body->>'stage'<>'lost'",
            (customer,),
        )
    }


def put(db, item):
    item.setdefault("actionVersion", item["version"])
    db.execute(
        "INSERT INTO crm_leads(id,customer,body) VALUES(?,?,?::jsonb) "
        "ON CONFLICT (id) DO UPDATE SET body=excluded.body,customer=excluded.customer",
        (item["id"], item["customer"], canonical(item)),
    )


def edit(book, form, key):
    require(form.service in book.services, "Confira o serviço da oportunidade.")
    row = book.db.execute(
        "SELECT body FROM crm_leads WHERE id=? AND customer=?", (key, form.customer)
    ).fetchone()
    allowed(not form.id or row)
    old = row[0] if row else None
    require(not old or not old["visit"], "A situação desta visita é definida na Agenda.")
    version = edited(old, form.version)
    duplicate = active(book.db, form.customer).get(form.service)
    require(
        not duplicate or duplicate["id"] == key or form.stage == "lost",
        "Já existe uma oportunidade aberta para esse serviço.",
    )
    if form.due:
        require(form.action, "Informe o que a equipe deve fazer.")
        try:
            date.fromisoformat(form.due)
        except ValueError:
            raise HTTPException(422, "Confira a data do retorno.") from None
    item = dict(
        form.model_dump(exclude={"op", "key", "customerVersion"}),
        id=key,
        version=version,
        name=book.services[form.service]["name"],
        visit=None,
        at=book.now.isoformat(),
    )
    if item["stage"] == "lost":
        item.update(action="", due=None)
    if old and all(item[k] == old[k] for k in ("service", "action", "due", "stage")):
        item["actionVersion"] = old.get("actionVersion", old["version"])
        if "callbackAt" in old:
            item["callbackAt"] = old["callbackAt"]
    put(book.db, item)


def public(lead, visits):
    if lead["visit"]:
        status = visits[lead["visit"]]["status"]
        stage = status if status in ("cancelled", "done", "missed") else "booked"
        lead = dict(lead, stage=stage, action="", due=None)
    return dict(
        lead,
        priority="Substituída por outra oportunidade"
        if lead.get("superseded")
        else "Recusada pela cliente"
        if lead.get("withdrawn")
        else REASONS[lead["stage"]],
        actionVersion=lead.get("actionVersion", lead["version"]),
    )


def scheduled(db, visit, old, *, removed_stage=None):
    # Bind only the beneficiary, never the phone owner or the person who made the request.
    customer = visit["customer"]
    services = {i["service"] for i in visit["items"]}
    # Changing a previous visit's status, time or notes cannot consume a
    # subsequent callback for the same service. Only new pairings qualify.
    before = {i["service"] for i in old["items"]} if old and old["customer"] == customer else set()
    if old and old["customer"] == customer and services == before:
        return
    linked = set()
    for (item,) in db.execute("SELECT body FROM crm_leads WHERE body->>'visit'=?", (visit["id"],)):
        if item["service"] not in services or item["customer"] != customer:
            # Only an explicit partial cancellation closes this visit's own
            # opportunity. A separate callback or later inquiry remains independent.
            if item["customer"] == customer and item["service"] == removed_stage:
                item.update(stage="lost", withdrawn=True, at=visit["history"][0]["at"])
            elif item["service"] in active(db, item["customer"]):
                item.update(stage="lost", superseded=True)
            put(
                db,
                dict(item, visit=None, version=item["version"] + 1, action="", due=None),
            )
        else:
            linked.add(item["service"])
    for key, item in active(db, customer).items():
        if key in services - before - linked:
            put(db, dict(item, visit=visit["id"], version=item["version"] + 1))
            linked.add(key)
    # An inquiry may have been conditional or never captured. Only a new
    # self-booking proves the missing outcome. No price or callback is inferred.
    if old is None and visit["origin"] == "WhatsApp" and not visit.get("sender"):
        for part in visit["items"]:
            key = part["service"]
            if key not in linked:
                item = new_interest(customer, dict(id=key, name=part["name"]))
                put(db, dict(item, visit=visit["id"], version=1, at=visit["history"][0]["at"]))
                linked.add(key)


def callback(text):
    """An explicit contact request is not a request for appointment times."""
    clauses = re.split(r"[!.;?\n]|\bmas\b", text)
    return any(_requests_contact(clause) for clause in clauses)


CONTACT_REQUEST = re.compile(
    r"\b(?:me (?:liga|ligue|chama|chame|avisa|avise|retorna|retorne|retornar)|"
    r"(?:quero|peco|aguardo) (?:um )?retorno|pode (?:me )?(?:ligar|chamar|retornar))\b",
)


def _requests_contact(text):
    if re.search(r"\b(?:se|talvez|nem|nunca|pare)\b", text):
        return False
    return CONTACT_REQUEST.search(text) and not re.search(
        r"\b(?:nao (?:precisa|quero|me)|dispenso|desisti|pare)\b", text
    )


_EXCLUSION = r"sem(?! (?:pressa|problemas?)\b)|exceto|(?<!pelo )menos|nada de|dispenso|desisti"
_DOUBT = re.compile(
    rf"\b(?:nao|nem|talvez|acho|quem sabe|se|{_EXCLUSION}|duvida|"
    r"incert[ao]|ainda vou (?:ver|pensar)|deixa (?:pra|para) la)\b"
)
_BOUNDARY = re.compile(r"[!.;?\n]|\b(?:mas|porem|so que)\b")


def interests(text, services):
    """Attach modifiers to the service or coordinated group, in discourse order."""
    selected = {}
    for sentence in _BOUNDARY.split(_plain(text)):
        blocked = False
        for clause in sentence.split(","):
            hits = list(mentions(clause, services))
            scope = []
            for i, (match, service) in enumerate(hits):
                left = clause[hits[i - 1][0].end() if i else 0 : match.start()]
                right = clause[match.end() : hits[i + 1][0].start() if i + 1 < len(hits) else None]
                # A leading modifier spans a bare enumeration, including
                # commas and disjunctions. A new predicate resets its scope.
                before = re.split(r"\b(?:e|ou)\b", left)[-1].strip()
                after = re.split(rf"\b(?:e|ou|nem|{_EXCLUSION})\b", right)[0].strip()
                if before or not re.fullmatch(r"\s*(?:e|ou)\s*", left):
                    scope = []
                if before:
                    blocked = bool(_DOUBT.search(before))
                if re.match(r"sim\b", after):
                    blocked = False
                if not service:
                    continue
                key = service["id"]
                scope.append(key)
                # Deferring a purchase says nothing against the service itself.
                after = re.sub(r"^nao (?:agora|hoje)\b", "", after)
                if _DOUBT.search(after):
                    group = re.match(r"nao (?:quero|vou fazer|preciso)", after)
                    for item in scope if group else [key]:
                        selected.pop(item, None)
                elif blocked:
                    selected.pop(key, None)
                else:
                    selected[key] = service
    return list(selected.values())


def withdrawn(text, services):
    """Only unqualified, explicit withdrawals can retire a previous automatic lead."""
    if "?" in text or re.search(r"\b(?:se|talvez|hoje|amanha|agora|por enquanto)\b", text):
        return
    for clause in re.split(r"[,!.;\n]|\bmas\b", text):
        found = list(mentions(clause, services))
        if len(found) != 1 or not found[0][1]:
            continue
        match, service = found[0]
        subject = (clause[: match.start()] + "@" + clause[match.end() :]).strip()
        if re.fullmatch(
            r"(?:eu )?(?:(?:nao quero(?: mais)?(?: fazer)?|desisti d[ao]) "
            r"(?:[ao] )?@|@ nao(?: quero(?: mais)?)?)",
            subject,
        ):
            yield service["id"]


def price_objection(text):
    return re.search(
        r"\b(?:achei caro|muito caro|fora do meu orcamento|ficou caro|"
        r"passou do meu limite|so tenho \d+)\b",
        text,
    )


def new_interest(customer, service):
    return dict(
        id=uuid4().hex,
        version=0,
        customer=customer,
        service=service["id"],
        name=service["name"],
        stage="interest",
        cents=None,
        origin="WhatsApp",
        automatic=True,
        objection="",
        action="",
        due=None,
        visit=None,
    )


def retire(db, item, now):
    put(
        db,
        dict(
            item,
            version=item["version"] + 1,
            stage="lost",
            withdrawn=True,
            at=now.isoformat(),
            action="",
            due=None,
        ),
    )


def remove_callback(db, item, now):
    put(
        db,
        dict(
            item,
            version=item["version"] + 1,
            stage="quoted" if item["cents"] is not None else "interest",
            at=now.isoformat(),
            action="",
            due=None,
        ),
    )


def observe(db, customer, body, services, now):
    text = _plain(body)
    if _third_party(text, services):
        return
    current = active(db, customer)
    selected = interests(text, services)
    for key in set(withdrawn(text, services)) - {s["id"] for s in selected}:
        item = current.get(key)
        # A desk edit replaces the automatic marker. Never close a manual
        # opportunity, appointment or follow-up merely inferred from silence.
        if item and item.get("automatic"):
            retire(db, item, now)
            current.pop(key)
    if re.search(
        r"\b(?:nao (?:precisa|quero|desejo|me)|dispenso|cancele) "
        r"(?:(?:mais|me|de|um|o) )*(?:liga[rme]?|cham[ae]r?|retorn[ao]r?)\b",
        text,
    ):
        for service, item in current.items():
            if item["stage"] != "requested" or (
                any(mentions(text, services))
                and not any(s and s["id"] == service for _, s in mentions(text, services))
            ):
                continue
            put(
                db,
                dict(
                    item,
                    version=item["version"] + 1,
                    stage="quoted" if item["cents"] is not None else "interest",
                    action="",
                    due=None,
                ),
            )
        return
    if re.search(r"\b(?:cancelar|desisti|remarcar|confirmar|meus horarios)\b", text):
        return
    from . import memory

    call = callback(text)
    commercial = re.search(
        r"\b(?:quero|queria|interesse|quanto|custa|preco|valor|orcamento|gostaria|fazer|tem|"
        r"marcar|agendar|disponibilidade|amanha|hoje|vaga)\b",
        text,
    )
    if not (commercial or call) and memory._reference(text):
        # Identifying last time's service is not a new lead.
        return
    objection = price_objection(text)
    if (
        not selected
        and not any(mentions(text, services))
        and (call or objection)
        and len(current) == 1
    ):
        selected = [s for s in services if s["id"] in current]
    for service in selected:
        key = service["id"]
        old = current.get(key)
        if old and not call and not objection:
            continue
        if (
            not old
            and not call
            and not commercial
            and "?" not in text
            and not re.fullmatch(
                rf"(?:{re.escape(_plain(service['name']))})(?: com (?:[ao] )?[\w -]+)?[ .!]*",
                text.strip(),
            )
        ):
            continue
        item = dict(old) if old else new_interest(customer, service)
        if call:
            item.update(
                actionVersion=item["version"] + 1,
                callbackAt=int(now.timestamp() * 1000),
                stage="requested",
                action="Retornar sobre " + service["name"],
                due=_day(text, now.date()) or now.date().isoformat(),
            )
        if objection:
            item["objection"] = "Preço acima do esperado"
        put(db, dict(item, version=item["version"] + 1, at=now.isoformat()))


def quoted_in(body, service, prices):
    """A single fixed quote is unambiguous even when the subject is implicit."""
    if len(prices) > 1 and (values := fixed_prices(prices)) and amounts(body) == [sum(values)]:
        return {"name": service["name"], "price": service["price"]} in prices
    if len(prices) == 1 and service["cents"]:
        return amounts(body) == [service["cents"]]
    if not re.search(r"(?<!\w)" + re.escape(_plain(service["name"])) + r"(?!\w)", _plain(body)):
        return False
    if service["cents"]:
        return service["cents"] in (amounts(body) or ())
    return bool(re.search(re.escape(service["price"]) + r"(?!\w|[.,]\d)", body, re.I))


def voluntary_quote(trace, body, services, customer_text):
    """Only a unique, audited fixed amount for the customer's selected service."""
    evidence = trace.get("evidence", {})
    audit = trace.get("reaudit") or trace.get("audit") or {}
    values = amounts(body)
    if not (
        trace.get("final") == body
        and audit.get("approved")
        and values
        and len(values) == 1
        and values[0]
        and customer_text
    ):
        return []
    claims = [c for c in audit.get("claims", []) if amounts(c["excerpt"]) == values]
    if len(claims) != 1 or claims[0]["status"] != "supported":
        return []
    refs = [r for r in claims[0]["references"] if r.startswith("service:")]
    if len(refs) != 1:
        return []
    subject = interests(_plain(customer_text), services)
    if len(subject) != 1:
        return []
    service = subject[0]
    published = evidence.get(refs[0], {})
    if not (
        refs[0] == "service:" + service["id"]
        and sum(s["name"] == service["name"] for s in services) == 1
        and published.get("name") == service["name"]
        and published.get("price") == dict(kind="fixed", cents=values[0])
        and values == [service["cents"]]
    ):
        return []
    return [dict(name=service["name"], price=service["price"])]


def bind_quote(db, inbound, result):
    """Only the server chooses the addressee and active opportunities at approval."""
    from .crm import person

    if result["status"] != "approved" or not result.get("final") or not result.get("quote"):
        return None
    row = db.execute(
        """SELECT i.opaque_id FROM messages m JOIN conversation_operation_ids i
        ON i.conversation_id=m.conversation_id WHERE m.direction='inbound' AND m.id=?""",
        (inbound,),
    ).fetchone()
    customer = person(db, row[0]) if row else None
    if not customer:
        return None
    current = active(db, customer)
    # A valid price proof alone cannot assign another beneficiary's quote.
    from .interpret import mode

    if mode() == "contextual":
        permitted = set(result.get("quote_subjects", ()))
        current = {key: lead for key, lead in current.items() if key in permitted}
    leads = {}
    for group in result["quote"]:
        for part in group["items"]:
            key = part["service"]
            lead = current.get(key)
            if lead and lead.get("automatic"):
                leads[key] = [lead["id"], lead["version"]]
    if not leads:
        return None
    return dict(
        format=1,
        customer=customer,
        leads=leads,
        groups=result["quote"],
        individual=result.get("individual_price", {}),
        digest=sha256(result["final"].encode()).hexdigest(),
        attempt=2 if result.get("reaudit") else 1,
        publication=result["version"],
        inbound=inbound,
    )


def accepted(db, delivery, services, publication):
    """Process only the exact, accepted outbound. Never reuse a stale lead or a draft."""
    from .crm import person

    row = db.execute(
        """SELECT i.opaque_id,t.details::jsonb->'quote_binding',m.body,d.accepted_at,
                  t.inbound,t.version
        FROM outbound_deliveries d JOIN messages m ON m.id=d.outbound_message_id
        JOIN conversation_operation_ids i ON i.conversation_id=m.conversation_id
        JOIN private_turns t ON t.inbound=m.in_reply_to_message_id
        JOIN messages original ON original.id=t.inbound
            AND original.conversation_id=m.conversation_id
        WHERE d.id=? AND d.accepted_at IS NOT NULL AND d.status_conflict=0
        AND d.state IN ('accepted','sent','delivered','read') AND t.version>0""",
        (delivery,),
    ).fetchone()
    if not row or not row[1]:
        return
    opaque, proof, body, at, inbound, version = row
    if (
        proof.get("format") != 1
        or proof["inbound"] != inbound
        or proof["publication"] != str(version)
        or proof["digest"] != sha256(body.encode()).hexdigest()
    ):
        return
    # The historical fact is acceptance of that output, not delivery/read or
    # permission to recreate an opportunity. This writer also handles reconciliation.
    if not db.execute(
        """INSERT INTO crm_receipts VALUES('system:quote',?,?,?)
           ON CONFLICT DO NOTHING RETURNING operation""",
        (str(delivery), proof["digest"], str(inbound)),
    ).fetchone():
        return
    customer = person(db, opaque)
    if customer != proof["customer"] or version != publication:
        return
    current = active(db, customer)
    catalog = {s["id"]: s for s in services}
    for key, target in proof["leads"].items():
        item = current.get(key)
        if not item or [item["id"], item["version"]] != target:
            continue
        parts = [p for g in proof["groups"] for p in g["items"] if p["service"] == key]
        # A comparison is not a choice. Do not collapse incompatible prices into one.
        if not parts or any(p != parts[0] for p in parts):
            continue
        part = parts[0]
        individual = proof.get("individual", {}).get(key)
        if individual is not None:
            if part["kind"] != "fixed" or part["qty"] != 1 or part["unit"] != individual:
                continue
            cents = individual
        else:
            if key not in catalog:
                continue
            cents = catalog[key]["cents"]
            if part["kind"] in {"fixed", "variant", "free"}:
                if cents != part["unit"]:
                    continue
                cents *= part["qty"]
            elif cents is not None:
                continue
        stage = "quoted" if item["stage"] == "interest" else item["stage"]
        put(
            db,
            dict(
                item,
                at=at,
                stage=stage,
                cents=cents,
                version=item["version"] + 1,
            ),
        )
