"""Scheduling authority for isolated, captured Architecture C conversations.

An offer and a receipt are private PostgreSQL state. Neither is a client credential.
Only an audited, delivered offer can be selected. Models see facts, never commands.
"""

import json
import re
from datetime import date, timedelta

from fastapi import HTTPException

from . import agenda
from .crm_values import _plain as _plain


def migrate(db):
    # Earlier code-based offers deliberately expire on upgrade. Do not drop history.
    db.execute("""CREATE TABLE IF NOT EXISTS agenda_dialog (
        inbound bigint PRIMARY KEY REFERENCES messages(id) ON DELETE CASCADE,
        control bigint NOT NULL,
        published bigint NOT NULL,
        expires timestamptz NOT NULL,
        state jsonb NOT NULL
    )""")


def current_delivery(db, inbound):
    """The audited proof is persisted with this inbound, including on receipt replay."""
    row = db.execute(
        """SELECT t.details::jsonb->'evidence'->'agenda_proof',i.opaque_id,
               t.details::jsonb->'care_snapshot'
        FROM private_turns t JOIN messages m ON m.id=t.inbound
        JOIN conversation_operation_ids i ON i.conversation_id=m.conversation_id
        WHERE t.inbound=?""",
        (inbound,),
    ).fetchone()
    if not row or not row[0]:
        return False
    proof, opaque, care_snapshot = row
    from . import crm

    if not crm.person(db, opaque):
        return False
    if care_snapshot:
        from . import memory

        if care_snapshot[0] != opaque or not memory.unchanged(db, care_snapshot):
            return False
    if proof.get("kind") != "receipt":
        if proof.get("kind") in {"options", "check", "need_name", "confirm_name", "list", "which"}:
            return bool(
                db.execute(
                    """SELECT 1 FROM agenda_dialog d,agenda_control a
                WHERE d.inbound=? AND d.expires>clock_timestamp()
                AND d.state->>'revision'=a.revision::text""",
                    (inbound,),
                ).fetchone()
            )
        return True
    receipt = proof.get("saved") or {}
    return bool(
        db.execute(
            """SELECT 1 FROM agenda_records v JOIN agenda_records c
        ON c.kind='customers' AND c.id=coalesce(v.body->>'sender',v.body->>'customer')
        JOIN agenda_dialog d ON d.inbound=?
            AND d.state->'owner'=jsonb_build_array(c.id,c.body->'version')
        WHERE v.kind='visits' AND v.id=? AND v.body->>'version'=?
        AND c.body->>'conversation'=?""",
            (inbound, receipt.get("id"), str(receipt.get("version")), opaque),
        ).fetchone()
    )


def _has(text, term):
    return bool(re.search(r"\b" + re.escape(_plain(term)) + r"\b", text))


def _day(text, today):
    if "amanha" in text:
        return (today + timedelta(days=2 if "depois de" in text else 1)).isoformat()
    if "hoje" in text:
        return today.isoformat()
    parts = re.search(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{4}))?\b", text)
    if not parts:
        for idx, weekday in enumerate(
            ("segunda", "terca", "quarta", "quinta", "sexta", "sabado", "domingo")
        ):
            if _has(text, weekday):
                return (today + timedelta(days=(idx - today.weekday()) % 7 or 7)).isoformat()
        return None
    d, m, y = parts.groups()
    try:
        target = date(int(y or today.year), int(m), int(d))
        if not y and target < today:
            target = target.replace(year=today.year + 1)
        if 1900 <= target.year < 9999:
            return target.isoformat()
        return None
    except ValueError:
        return None


def _normalize_time(text):
    # Accept common forms in Portuguese without treating a standalone day,
    # option number, price or phone number as a selected hour.
    text = re.sub(r"\b([01]?\d|2[0-3])\s*horas?\b", r"\1h", text)
    text = re.sub(r"\b(as|das|pelas)\s+([01]?\d|2[0-3])\b(?!\s*[:/])", r"\1 \2h", text)

    def period(match):
        hour = int(match[1]) % 12
        return f"{hour + (0 if match[2] == 'manha' else 12)}h"

    return re.sub(r"\b(0?[1-9]|1[0-2])h?\s+da\s+(manha|tarde|noite)\b", period, text)


def _start(text):
    matches = re.findall(r"\b([01]?\d|2[0-3])(?:h\s*(\d\d)?|:(\d\d))\b", text)
    if len(matches) != 1:
        return None
    h, m, minute = matches[0]
    mm = int(m or minute or 0)
    return int(h) * 60 + mm if mm < 60 else None


def _label(day, start):
    return f"{date.fromisoformat(day):%d/%m/%Y} às {start // 60:02d}h{start % 60:02d}"


def _bound(visit, customer):
    # The sender can request a visit for another person via the team. Such
    # histories are never returned by the self-service channel.
    return (
        customer
        and visit["customer"] == customer["id"]
        and visit["sender"] in (None, customer["id"])
    )


def _visit_label(visit):
    names = " + ".join(item["name"] for item in visit["items"])
    return names + " em " + _label(visit["day"], visit["start"])


def _extra_time(text):
    # Never infer an ordinal from prose that could contain another choice.
    return bool(
        re.search(
            r"\d|\b(?:hoje|amanha|segunda|terca|quarta|quinta|sexta|sabado|domingo|"
            r"meio[- ]dia|meia[- ]noite|horas?|primeir[ao]|ultim[ao])\b",
            _plain(text),
        )
    )


def supported(proof, proposal, claims):
    """An omitted or reordered alternative must never become an invisible grant."""
    kind = proof["kind"]
    if (
        kind in {"check", "receipt", "price", "conflict"}
        or proof.get("visits")
        or proof.get("options")
    ) and not any("agenda_proof" in claim["references"] for claim in claims):
        return False
    text = _plain(proposal)
    if kind != "receipt" and re.search(
        r"\b(confirmei|reservei|agendei|marquei|cancelei|remarquei|cancelamento registrado|"
        r"(horario|reserva|visita|agendamento) (?:ja )?(?:foi |esta )?"
        r"(?:marcad|agendad|reservad|confirmad|cancelad)[oa])\b",
        text,
    ):
        return False
    if kind == "receipt":
        if not proof.get("saved") or proof["visit"] not in proposal:
            return False
        if proof["cancelled"] and ("cancel" not in text or "horario confirmado" in text):
            return False
        if re.search(r"\b(cancelad[oa]|cancelei|cancelamento)\b", text) and not proof["cancelled"]:
            return False
    if kind in {"check", "receipt"}:
        visit = proof["visit"]
        if proposal.count(visit) != 1 or _extra_time(proposal.replace(visit, "")):
            return False
    if kind == "check":
        intended, opposite = ("cancel", "confirm") if proof["cancel"] else ("confirm", "cancel")
        if (
            "?" not in text
            or intended not in text
            or opposite in text
            or re.search(r"\b(?:remarc\w*|reagend\w*|trocar|alterar|mudar|ou|nao)\b", text)
        ):
            return False
    if kind == "confirm_name" and (proof["name"] not in proposal or "?" not in proposal):
        return False
    if kind == "options" and proof["options"]:
        # The surrounding language is free. Each selectable line and its
        # position must agree exactly, with no additional or duplicate slots.
        labels = [slot["time"] for slot in proof["options"]]
        lines = [line.strip() for line in proposal.splitlines()]
        visible = [line for line in lines if line in labels]
        if visible != labels or len(set(labels)) != len(labels):
            return False
        context = " ".join(line for line in lines if line not in labels)
        if proof["service"] not in context or _extra_time(context.replace(proof["service"], "")):
            return False
    return True


def _repeated_service(text, services):
    # A catalog item is a type, never the number of appointments requested.
    # Do not turn repeated services or a group into one executable choice.
    if re.search(r"\b(?:mais um[a]?|e outr[oa]|nos dois|em dupla|duas pessoas|duas vezes)\b", text):
        return True
    for service in services:
        name = _plain(service["name"])
        if name not in text:
            continue
        term = re.escape(name)
        if len(re.findall(rf"\b{term}s?\b", text)) > 1:
            return True
        if re.search(rf"\b(?:dois|duas|tres|quatro|cinco|[2-9]\d*)\s+{term}s?\b", text):
            return True
    return False


def _third_party(text, services=()):
    scoped = text
    for service in services:
        scoped = re.sub(r"\bde " + re.escape(_plain(service["name"])) + r"\b", "", scoped)
    if re.search(
        r"\b(?:horarios?|agendamentos?|reservas?|visitas?|atendimentos?|marcacoes|agenda) "
        r"d[aoe] (?!(?:manha|tarde|noite|hoje|amanha|dia|segunda|terca|quarta|quinta|sexta|"
        r"sabado|domingo|\d+)\b)\w+",
        scoped,
    ):
        return True
    # Detect a beneficiary slot, not a finite dictionary of relationships.
    # Date/time complements and explicit self-reference do not introduce a new person.
    for service in services:
        name = _plain(service["name"])
        if name not in text:
            continue
        term = re.escape(name)
        if re.search(rf"\b{term}\s+d[ao]\s+(?!(?:manha|tarde|noite|dia|hoje|amanha)\b)\w+", text):
            return True
        text = re.sub(rf"\b(?:para|pra|pro)\s+(?:(?:um|uma|o|a) )?{term}\b", " ", text)
    rest = re.sub(
        r"\b(?:para|pra|pro)\s+(?:mim|hoje|amanha|depois de amanha|"
        r"(?:o )?dia \d{1,2}(?:/\d{1,2})?|(?:as? )?\d+(?:(?:h|:|/)\d*)?|"
        r"(?:a )?(?:segunda|terca|quarta|quinta|sexta|sabado|domingo)|"
        r"(?:a )?(?:manha|tarde|noite)|(?:remarcar|confirmar|cancelar|marcar|fazer|agendar))\b",
        " ",
        text,
    )
    return bool(
        re.search(
            r"\b(para|pra|pro|pras|pros|levar|acompanhante|outra pessoa|tambem vai|"
            r"em nome d[aeo]|nos du[ao]s|ela|ele|dele|dela|terceir[oa]|eu e|queremos|"
            r"(?:a |o )?\w+ (?:quer|precisa|deseja|vai fazer)|junt[ao]s)\b",
            rest,
        )
        or re.search(
            r"\b(?:meu|minha|nosso|nossa) (?!(?:proxim[ao]|nome|horario|agenda|visita|reserva|"
            r"agendamento|"
            r"corte|atendimento|consulta|marcacao|servico|vaga)\b)\w+",
            rest,
        )
    )


def _identity(body):
    """Require a first-person declaration. A name by itself is not ownership."""
    match = re.fullmatch(
        r"(?:(?:sim|[ée] (?:para|pra) mim|isso)[,!.\s]+)*"
        r"(?:(?:eu )?sou (?:a |o )?|meu nome [ée] |me chamo |[ée] (?:para|pra) mim[, ]+)"
        r"([^\W\d_]+(?:[-' ][^\W\d_]+){1,5})[.!]?",
        body.strip(),
        re.I,
    )
    if not match or len(match[1]) > 80:
        return None
    name = match[1]
    # A first-person role ("sou ... da Maria") does not establish whose
    # name this is. Ask the reception team rather than creating a card.
    if re.search(r"\bd[aeo] ", _plain(name)) and not re.search(r"\bmeu nome e ", _plain(body)):
        return None
    if re.search(
        r"\b(nao|mas|se|ou|e|para|talvez|sim|pode|cancelar|quero|mim|confirmo|"
        r"cliente|fornecedora?|aqui|dele|dela|mae|pai|irmao?|filh[ao]|amig[ao]|uma?)\b",
        _plain(name),
    ):
        return None
    return name


def _matching_choices(text, choices, view):
    """Narrow a delivered set. A write always requires exactly one result."""
    text = text.strip(" !.,")
    if not text or "?" in text or text == "segunda":
        return []
    time = _start(text)
    ordinal = re.search(r"\b(primeir[oa]|segund[oa]|terceir[oa]|ultim[oa])\b", text)
    if (
        ordinal
        and ordinal[0] == "segunda"
        and not re.search(r"\b(?:a segunda|segunda opcao)\b", text)
    ):
        return []
    named = [s for s in view["staff"] if _has(text, s["name"]) or _has(text, s["name"].split()[0])]
    rest = text
    for person in named:
        for term in (person["name"], person["name"].split()[0]):
            rest = re.sub(r"\b" + re.escape(_plain(term)) + r"\b", " ", rest)
    if time is not None:
        rest = re.sub(r"\b\d{1,2}(?:h\s*(?:\d\d)?|:\d\d)\b", " ", rest)
    if ordinal:
        rest = rest.replace(ordinal[0], " ", 1)
    yes = r"(?:sim|ok|isso|certo|fechado|perfeito|combinado|confirmo|aceito|"
    yes += r"quero|prefiro|pode ser|pode|vamos)"
    action = r"(?:marcar|agendar|reservar|confirmar|cancelar|remarcar|reagendar)"
    remainder = re.sub(
        rf"\b(?:{yes}|{action}|esse|essa|a|o|as|das|da|de|no|na|com|pra mim|"
        r"para mim|horario|opcao|por favor|obrigad[oa])\b",
        " ",
        rest,
    ).strip(" !.,")
    if remainder or not (
        ordinal
        or time is not None
        or (named and text.startswith("com "))
        or re.search(rf"\b{yes}\b", text)
    ):
        return []
    if ordinal and (time is not None or named):
        return []
    if len(named) > 1:
        return []
    if ordinal:
        index = {"p": 0, "s": 1, "t": 2, "u": len(choices) - 1}[ordinal[0][0]]
        choices = choices[index : index + 1]
    matches = []
    for command in choices:
        if command["op"] == "status":
            verbs = {"cancelar"} if command["status"] == "cancelled" else {"confirmar"}
        else:
            verbs = (
                {"remarcar", "reagendar"}
                if command.get("id")
                else {"marcar", "agendar", "reservar"}
            )
        if set(re.findall(rf"\b{action}\b", text)) - verbs:
            continue
        if (time is not None or named) and not any(
            (time is None or time == item["start"])
            and (not named or item["staff"] == named[0]["id"])
            for item in command.get("items", [])
        ):
            continue
        matches.append(command)
    return matches


class CaptureTurn:
    def __init__(self, store, db, inbound):
        self.store, self.db, self.inbound = store, db, inbound
        self.view = agenda.snapshot(store, None)
        self.opaque = db.execute(
            "SELECT opaque_id FROM conversation_operation_ids i JOIN messages m "
            "ON i.conversation_id=m.conversation_id WHERE m.id=?",
            (inbound,),
        ).fetchone()[0]
        from . import crm

        if not crm.person(db, self.opaque):
            raise ValueError("Confira o titular da conversa.")
        contacts = [c for c in self.view["customers"] if c["conversation"] == self.opaque]
        if len(contacts) > 1:
            raise ValueError("Vínculo ambíguo")
        self.customer = contacts[0] if contacts else None
        self.today = self.view["today"]
        self.future = sorted(
            (
                v
                for v in self.view["visits"]
                if _bound(v, self.customer)
                and v["status"] in ("booked", "pending", "confirmed")
                and (v["day"], v["start"]) > (self.today, self.view["now"])
            ),
            key=lambda v: (v["day"], v["start"]),
        )
        self.previous, self.expires = self.context()

    def run(self, **payload):
        # The caller cannot supply this key. It survives a process restart
        # and is distinct for a contact and its booking in the same transaction.
        key = f"agenda:{self.inbound}:{payload['op']}"
        return agenda.execute(
            self.store, None, dict(payload, conversation=self.opaque, key=key), ai=True
        )

    def context(self):
        # Only the immediately preceding inbound counts. A pause, takeover,
        # unpublished reply, CRM relink or catalog change invalidates its authority.
        row = self.db.execute(
            """SELECT d.state,d.expires,m.body=n.body FROM agenda_dialog d
            JOIN messages m ON m.id=d.inbound
            JOIN messages n ON m.conversation_id=n.conversation_id
            JOIN message_processing p ON p.inbound_message_id=m.id
            JOIN message_processing q ON q.inbound_message_id=n.id
            WHERE n.id=? AND m.id<n.id AND p.automation_revision=q.automation_revision
            AND d.control=? AND d.published=? AND d.expires>clock_timestamp()
            AND NOT EXISTS (SELECT 1 FROM messages x WHERE x.conversation_id=m.conversation_id
               AND x.direction='inbound' AND x.id>m.id AND x.id<n.id)
            AND (d.state->>'receipt' IS NOT NULL OR EXISTS (
              SELECT 1 FROM messages o JOIN outbound_deliveries a ON a.outbound_message_id=o.id
              WHERE o.in_reply_to_message_id=m.id AND a.state='accepted'))""",
            (self.inbound, self.store.revision, self.store.profile.version),
        ).fetchone()
        if not row or row[0].get("owner") != self.owner():
            return {}, None
        return dict(row[0], repeated=row[2]), row[1]

    def owner(self):
        return [self.customer["id"], self.customer["version"]] if self.customer else None

    def remember(self, proof, *, continue_offer=False, **state):
        self.db.execute(
            """INSERT INTO agenda_dialog VALUES(?,?,?,
            coalesce(?::timestamptz,clock_timestamp()+interval '10 minutes'),?::jsonb)""",
            (
                self.inbound,
                self.store.revision,
                self.store.profile.version,
                self.expires if continue_offer else None,
                json.dumps(dict(owner=self.owner(), revision=self.view["revision"], **state)),
            ),
        )
        return proof

    def versions(self, commands):
        team = {i["staff"] for command in commands for i in command.get("items", [])}
        return dict(
            pairs=self.view["pairsVersion"],
            staff={s["id"]: s["version"] for s in self.view["staff"] if s["id"] in team},
        )

    def accept(self, action, name=None):
        # PgStore nests calls on this same transaction. Check capacity BEFORE
        # creating a contact, and persist the receipt together with the visit.
        if self.customer is None:
            from . import crm

            name = name or crm.declared_name(self.db, self.opaque)
            if not name:
                return self.remember(
                    dict(kind="need_name"),
                    continue_offer=True,
                    selected=action,
                    versions=self.versions([action]),
                )
            alternatives = self.slots(action)
            start = min(i["start"] for i in action["items"])
            if not alternatives or alternatives[0] != dict(day=action["day"], start=start):
                return self.retry(action, alternatives)
            phone = self.store.customer(self.opaque)
            if any(
                re.sub(r"\D", "", contact["phone"]) == re.sub(r"\D", "", phone)
                for contact in self.view["customers"]
            ):
                # Phone reuse, shared numbers and pre-registered CRM cards
                # require an explicit owner link by reception.
                return None
            created = self.run(op="customer", name=name, phone=phone, preferences="")
            self.customer = next(
                c for c in created["customers"] if c["id"] == created["result"]["id"]
            )
        if action["op"] == "visit":
            action.setdefault("customer", self.customer["id"])
        try:
            saved = self.run(**action)
        except HTTPException as exc:
            if name or exc.status_code != 409 or not isinstance(exc.detail, dict):
                raise
            return self.retry(action, exc.detail["alternatives"])
        current = next(v for v in saved["visits"] if v["id"] == saved["result"]["id"])
        receipt = dict(id=current["id"], version=current["version"])
        self.view = saved
        return self.remember(self.proof(receipt), receipt=receipt)

    def retry(self, action, alternatives):
        if not alternatives:
            return dict(kind="conflict", alternatives=[])
        names = {s["id"]: s["name"] for s in self.view["services"]}
        service = " + ".join(names[i["service"]] for i in action["items"])
        return self.offer(
            [(slot, action) for slot in alternatives],
            service,
            moving=bool(action.get("id")),
            conflict=True,
        )

    def proof(self, receipt):
        for visit in self.view["visits"]:
            if (
                visit["id"] == receipt["id"]
                and _bound(visit, self.customer)
                and visit["version"] == receipt["version"]
            ):
                return dict(
                    kind="receipt",
                    saved=receipt,
                    visit=_visit_label(visit),
                    cancelled=visit["status"] == "cancelled",
                )
        return dict(kind="expired")

    def consult(self, body):
        text = _normalize_time(_plain(body.strip()))
        prior = self.previous
        if _third_party(text, self.view["services"]):
            return None
        if re.search(r"\b(nao|nem|talvez|se|mas|exceto|menos|ou)\b", text):
            return dict(kind="clarify")
        if _repeated_service(text, self.view["services"]):
            return dict(kind="ask_people")
        services = [s for s in self.view["services"] if _has(text, s["name"])]
        price = re.search(r"\b(preco|valor|quanto|custa|custaria)\b", text)
        if price:
            if not services and prior.get("choices"):
                codes = {i["service"] for i in prior["choices"][0].get("items", [])}
                services = [s for s in self.view["services"] if s["id"] in codes]
            if not services:
                return dict(kind="ask_service")
            proof = dict(
                kind="price", prices=[dict(name=s["name"], price=s["price"]) for s in services]
            )
            # A price question is never consent. Keep only an unchanged, already
            # delivered booking offer, with its original deadline and authorization.
            offered = prior.get("choices", [])
            if offered and all(c["op"] == "visit" for c in offered):
                service_ids = {item["service"] for item in offered[0]["items"]}
                if {s["id"] for s in services} == service_ids:
                    return self.remember(
                        proof,
                        continue_offer=True,
                        choices=offered,
                        offer=prior["offer"],
                        versions=prior["versions"],
                    )
            return proof
        if prior.get("selected"):
            if self.versions([prior["selected"]]) != prior["versions"]:
                return dict(kind="expired")
            if name := _identity(body):
                return self.accept(prior["selected"], name)
            if re.fullmatch(r"(?:sim|isso|(?:e )?(?:pra|para) mim|sou eu)[!. ]*", text):
                return self.accept(prior["selected"], prior.get("name"))
            if not services and (name := _identity("Sou " + body)):
                return self.remember(
                    dict(kind="confirm_name", name=name),
                    continue_offer=True,
                    selected=prior["selected"],
                    name=name,
                    versions=prior["versions"],
                )
            if not services and not _start(text):
                return None
        choices = prior.get("choices", [])
        if choices:
            if self.versions(choices) != prior["versions"]:
                return dict(kind="expired")
            matches = _matching_choices(text, choices, self.view)
            if len(matches) == 1:
                return self.accept(matches[0])
            if matches:
                # A partial answer (e.g. only the time) can disambiguate
                # professionals on the next turn without a fresh authorization.
                labels = [
                    label
                    for label, choice in zip(prior["offer"]["options"], choices, strict=True)
                    if choice in matches
                ]
                offer = dict(prior["offer"], ambiguous=True, options=labels)
                return self.remember(
                    offer,
                    continue_offer=True,
                    choices=matches,
                    offer=offer,
                    versions=self.versions(matches),
                )
        if prior.get("receipt") and (
            prior["repeated"] or re.fullmatch(r"(?:deu certo|conseguiu|ficou marcado)[!?. ]*", text)
        ):
            return self.remember(
                self.proof(prior["receipt"]), receipt=prior["receipt"], continue_offer=True
            )
        if (
            re.search(r"\b(confirmo|sim|pode marcar|pode ser|pode cancelar|pode remarcar)\b", text)
            and not services
        ):
            return dict(kind="expired")
        today = date.fromisoformat(self.today)
        day = _day(text, today)
        start = _start(text)
        if re.search(r"\b(remarcar|reagendar|cancelar|confirmar|alterar|mudar|trocar)\b", text):
            return self.change(text, day, start)
        if re.search(
            r"\b(?:(?:meus?|minhas?) (?:proxim[oa]s? )?(?:horario|agenda|visita|reserva|"
            r"agendamento|atendimento|marcacao)|(?:tenho|estou|fiquei) (?:algo |algum |alguma |"
            r"um |uma )?(?:marcad[oa]|agendad[oa]|reservad[oa]|agendamento|reserva)|"
            r"quando (?:eu )?vou (?:ai|ao salao)|qual (?:o )?dia (?:eu )?marquei)",
            text,
        ) and (not services or not (day or start is not None)):
            return self.remember(dict(kind="list", visits=[_visit_label(v) for v in self.future]))
        if prior.get("move") and (day or start is not None) and not services:
            saved = prior["move"]
            target = next((v for v in self.future if v["id"] == saved["id"]), None)
            if not target or target["version"] != saved["version"]:
                return dict(kind="expired")
            if re.search(r"\d+/", text) and not day:
                return dict(kind="clarify")
            if re.search(r"\d+[h:]", text) and start is None:
                return dict(kind="clarify")
            return self.move(
                target, day or saved["day"], start if start is not None else saved["start"]
            )
        if prior.get("change") and (day or start is not None):
            return self.change(prior["change"] + " " + text, day, start)
        if len(services) > 1:
            return self.combined(text, day, services)
        partial = prior.get("request", {})
        if (
            choices
            and choices[0]["op"] == "visit"
            and not choices[0].get("id")
            and len(choices[0]["items"]) == 1
            and (start is not None or day or _has(text, "com"))
        ):
            # A new time may refine a prior search. It cannot authorize a
            # booking that was never offered, even if the time is available.
            first = choices[0]
            partial = dict(day=first["day"], service=first["items"][0]["service"])
            staff = {choice["items"][0]["staff"] for choice in choices}
            if len(staff) == 1:
                partial["staff"] = staff.pop()
        if not services:
            services = [s for s in self.view["services"] if s["id"] == partial.get("service")]
        team = self.view["staff"]
        named = [s for s in team if _has(text, s["name"].split()[0])]
        if len(named) > 1 or (not named and _has(text, "com")):
            return dict(kind="ask_professional")
        if not services and not (start is not None or day or named):
            return dict(kind="ask_service")
        if partial.get("service") and services and services[0]["id"] != partial["service"]:
            partial = {}
        if (
            re.search(r"\b\d+/", text)
            and not day
            or re.search(r"\b\d+[h:]", text)
            and start is None
        ):
            return dict(kind="clarify")
        if not day:
            day = partial.get("day")
        if start is None:
            start = partial.get("start")
        person = named[0]["id"] if named else partial.get("staff")
        request = dict(
            service=services[0]["id"] if services else None, day=day, start=start, staff=person
        )
        if not services:
            return self.remember(dict(kind="ask_service"), request=request)
        service = services[0]
        if (
            day
            and day < self.today
            or day == self.today
            and start is not None
            and start <= self.view["now"]
        ):
            day = request["day"] = None
        if start is None and day:
            # Periods are search preferences, never a promise or an authorization.
            start = 720 if _has(text, "tarde") else 1080 if _has(text, "noite") else 0
        if not day and re.search(
            r"\b(?:primeir[oa]|proxim[ao]) (?:horario|vaga|disponibilidade)\b", text
        ):
            day = self.today
            start = self.view["now"] + 1 if self.view["now"] < 1439 else 0
        if not day or start is None:
            return self.remember(
                dict(
                    kind="ask_time",
                    service=service["name"],
                    needs_day=not day,
                    needs_time=start is None,
                ),
                request=request,
            )
        options = []
        for staff in team:
            if person and staff["id"] != person:
                continue
            if any(k["service"] == service["id"] and k["minutes"] for k in staff["skills"]):
                item = dict(staff=staff["id"], service=service["id"], start=start)
                options.extend(self.options(day, [item]))
        return self.offer(options, service["name"])

    def professionals(self, text, service):
        staff = self.view["staff"]
        named = [s for s in staff if _has(text, s["name"].split()[0])]
        if len(named) > 1 or (not named and _has(text, "com")):
            return []
        return [
            s
            for s in named or staff
            if any(k["service"] == service["id"] and k["minutes"] for k in s["skills"])
        ]

    def options(self, day, items):
        command = dict(op="visit", day=day, status="confirmed", items=items, note="")
        if self.customer:
            command["customer"] = self.customer["id"]
        return [(slot, command) for slot in self.slots(command)]

    def combined(self, text, day, services):
        # Each option binds every item and its offset. Never reserve a subset.
        parts = re.split(r"\s+(?:e|\+)\s+", text)
        if not day or len(parts) != len(services):
            return dict(kind="ask_parts")
        items = []
        names = []
        for part in parts:
            chosen = [s for s in services if _has(part, s["name"])]
            start = _start(part)
            if (
                len(chosen) != 1
                or start is None
                or (day, start) <= (self.today, self.view["now"])
                or _day(part, date.fromisoformat(self.today)) not in (day, None)
            ):
                return dict(kind="ask_parts")
            service = chosen[0]
            team = self.professionals(part, service)
            if len(team) != 1 or service["name"] in names:
                return dict(kind="ask_parts")
            names.append(service["name"])
            items.append(dict(staff=team[0]["id"], service=service["id"], start=start))
        return self.offer(self.options(day, items), " + ".join(names))

    def change(self, text, day, start):
        # Choose among own future visits using the exact prior date + time, never by name.
        if not self.future:
            return None
        actions = re.findall(
            r"\b(remarcar|reagendar|cancelar|confirmar|alterar|mudar|trocar)\b", text
        )
        if len(actions) != 1 or re.search(r"\b(nao|nem|talvez|ou|se|mas|exceto|menos)\b", text):
            return dict(kind="clarify")
        matches = self.future
        previous, sep, destination = text.replace(" pra ", " para ").partition(" para ")
        # For cancellation/confirmation "para" qualifies the existing appointment.
        # Only a move has a separate destination.
        if actions[0] in {"cancelar", "confirmar"}:
            previous = text
        if sep or actions[0] in {"cancelar", "confirmar"} or len(matches) > 1:
            prior_day = _day(previous, date.fromisoformat(self.today))
            prior_start = _start(previous)
            if re.search(r"\d+/", previous) and not prior_day:
                return dict(kind="clarify")
            if re.search(r"\d+[h:]", previous) and prior_start is None:
                return dict(kind="clarify")
            if prior_day:
                matches = [v for v in matches if v["day"] == prior_day]
            if prior_start is not None:
                matches = [v for v in matches if v["start"] == prior_start]
            for service in self.view["services"]:
                if _has(previous, service["name"]):
                    matches = [
                        v for v in matches if any(i["service"] == service["id"] for i in v["items"])
                    ]
            for pro in self.view["staff"]:
                if _has(previous, pro["name"].split()[0]):
                    matches = [
                        v for v in matches if any(i["staff"] == pro["id"] for i in v["items"])
                    ]
        if len(matches) != 1:
            return self.remember(
                dict(kind="which", visits=[_visit_label(v) for v in self.future]), change=actions[0]
            )
        target = matches[0]
        if target["sender"] and target["sender"] != target["customer"]:
            return None
        version = dict(id=target["id"], version=target["version"])
        if actions[0] in {"cancelar", "confirmar"}:
            cancel = actions[0] == "cancelar"
            command = dict(
                op="status",
                **version,
                status="cancelled" if cancel else "confirmed",
            )
            proof = dict(kind="check", cancel=cancel, visit=_visit_label(target))
            return self.remember(
                proof, choices=[command], offer=proof, versions=self.versions([command])
            )
        if sep:
            day, start = _day(destination, date.fromisoformat(self.today)), _start(destination)
        elif len(self.future) > 1:
            day, start = None, None
        return self.move(target, day, start)

    def move(self, target, day, start):
        version = dict(id=target["id"], version=target["version"])
        if day and (
            day < self.today
            or (day == self.today and start is not None and start <= self.view["now"])
        ):
            day, start = None, None
        if not day or start is None:
            return self.remember(
                dict(
                    kind="ask_time",
                    service="a remarcação",
                    needs_day=not day,
                    needs_time=start is None,
                ),
                move=dict(**version, day=day, start=start),
            )
        command = dict(
            op="visit",
            **version,
            customer=target["customer"],
            sender=target["sender"],
            status="confirmed",
            day=day,
            items=[
                dict(
                    service=i["service"],
                    staff=i["staff"],
                    start=start + i["start"] - target["start"],
                )
                for i in target["items"]
            ],
        )
        options = [(slot, command) for slot in self.slots(command)]
        return self.offer(options, _visit_label(target), moving=True)

    def slots(self, command):
        return self.run(**dict(command, op="slots"))["alternatives"]

    def offer(self, options, service, moving=False, conflict=False):
        choices, labels = [], []
        staff = {s["id"]: s["name"] for s in self.view["staff"]}
        for slot, command in sorted(options, key=lambda o: (o[0]["day"], o[0]["start"]))[:3]:
            offset = slot["start"] - min(i["start"] for i in command["items"])
            selected = dict(
                command,
                day=slot["day"],
                items=[dict(i, start=i["start"] + offset) for i in command["items"]],
            )
            parts = [
                f"{_label(slot['day'], i['start'])} com {staff[i['staff']]}"
                for i in selected["items"]
            ]
            labels.append(dict(time=" + ".join(parts)))
            choices.append(selected)
        proof = dict(
            kind="options",
            moving=moving,
            service=service,
            options=labels,
            needs_name=not self.customer,
            conflict=conflict,
        )
        return self.remember(proof, choices=choices, offer=proof, versions=self.versions(choices))


def prepare(store, claim, message, current):
    try:
        with store.journal.lock, store._connect() as db:
            if not current() or store.settings.limit - store.used < 2:
                return None
            if store.interactive and not store.interactive.can_generate(store, message):
                return None
            turn = CaptureTurn(store, db, claim.inbound_message_id)
            # If the operation committed before the response was lost, recover
            # the same version. Never interpret this message as a second choice.
            prior = db.execute(
                "SELECT state FROM agenda_dialog WHERE inbound=?", (claim.inbound_message_id,)
            ).fetchone()
            if prior:
                receipt = prior[0].get("receipt")
                return (
                    turn.proof(receipt) if receipt and prior[0]["owner"] == turn.owner() else None
                )
            return turn.consult(message.body)
    except (HTTPException, ValueError):
        # An invalid request rolls back all nested writes before the handoff.
        return None
