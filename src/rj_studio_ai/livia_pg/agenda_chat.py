"""Scheduling authority for Architecture C conversations.

An offer and a receipt are private PostgreSQL state. Neither is a client credential.
Only an audited, delivered offer can be selected. Models see facts, never commands.
"""

import json
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from fastapi import HTTPException

from .agenda_catalog import mentions
from .crm_values import PURPOSE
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
               t.details::jsonb->'care_snapshot', d.state->>'delivery_guard',
               t.details::jsonb->'shown'
        FROM private_turns t JOIN messages m ON m.id=t.inbound
        JOIN conversation_operation_ids i ON i.conversation_id=m.conversation_id
        LEFT JOIN agenda_dialog d ON d.inbound=t.inbound
        WHERE t.inbound=?""",
        (inbound,),
    ).fetchone()
    if not row or not row[0]:
        return False
    proof, opaque, care_snapshot, guard, shown = row
    from . import crm

    if not crm.person(db, opaque):
        return False
    if care_snapshot:
        from . import memory

        if care_snapshot[0] != opaque or not memory.unchanged(db, care_snapshot):
            return False
    if proof.get("kind") == "callback" and proof.get("recorded"):
        return proof == callback_proof(db, opaque, inbound)
    if proof.get("kind") != "receipt":
        if (
            guard == "true"
            or shown
            or proof.get("kind")
            in {"options", "check", "need_name", "confirm_name", "list", "which"}
        ):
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
    # A two-visit reply additionally depends on the unmodified first appointment.
    if "reminder" in receipt:
        prior = receipt["reminder"]
        if not _current_visit(db, inbound, opaque, prior, prior.get("visit")):
            return False
    return _current_visit(db, inbound, opaque, receipt, proof.get("visit"))


def _current_visit(db, inbound, opaque, receipt, label):
    current = db.execute(
        """SELECT v.body FROM agenda_records v JOIN agenda_records c
        ON c.kind='customers' AND c.id=coalesce(v.body->>'sender',v.body->>'customer')
        JOIN agenda_dialog d ON d.inbound=?
            AND d.state->'owner'=jsonb_build_array(c.id,c.body->'version')
        WHERE v.kind='visits' AND v.id=? AND v.body->>'version'=?
        AND c.body->>'conversation'=?""",
        (inbound, receipt.get("id"), str(receipt.get("version")), opaque),
    ).fetchone()
    if not current:
        return False
    # A team member may have been renamed while the models were running.
    team = dict(db.execute("SELECT id,body->>'name' FROM agenda_records WHERE kind='staff'"))
    return all(i["staff"] in team for i in current[0]["items"]) and (
        label == visit_label(current[0], team)
    )


def visit_label(visit, team):
    """Use the same public names as the offered slots, including split visits."""
    return " + ".join(
        f"{i['name']} em {_label(visit['day'], i['start'])} com {team[i['staff']]}"
        for i in visit["items"]
    )


def _display(visit, team):
    return dict(
        day=visit["day"],
        stages=[
            dict(at=f"{i['start'] // 60:02d}h{i['start'] % 60:02d}", professional=team[i["staff"]])
            for i in visit["items"]
        ],
    )


def _has(text, term):
    return bool(re.search(r"\b" + re.escape(_plain(term)) + r"\b", text))


def _day(text, today):
    if "amanha" in text:
        offset = 2 if re.search(r"\bdepois\s+de\s+amanha\b", text) else 1
        return (today + timedelta(days=offset)).isoformat()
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


# Clock limits constrain a consultation. They are never exact selections.
_LIMIT = re.compile(
    r"\b(?:(?P<exit>sair|terminar|acabar|finalizar|pront[ao]|liberad[ao])\s+)?"
    r"(?P<relation>depois d[ae]s?|apos|mais tarde que|a partir d[ae]s?|ate|antes d[ae]s?)"
    r"\s+(?:as? )?(?P<clock>(?:[01]?\d|2[0-3])(?:h(?:[0-5]\d)?|:[0-5]\d)?)\b(?![/,:]\d)"
)


def _window(text):
    limits = {}

    def capture(match):
        relation, clock = match["relation"], match["clock"]
        at = int(clock) * 60 if clock.isdigit() else _start(clock)
        if relation.startswith(("antes", "ate")):
            key = "departure" if match["exit"] else "arrival"
            value = at - int(relation.startswith("antes"))
            limits[key] = min(limits.get(key, 1440), value)
        else:
            # Keep the salon's quarter-hour grid for strict lower bounds.
            value = at if relation.startswith("a partir") else (at // 15 + 1) * 15
            limits["earliest"] = max(limits.get("earliest", 0), value)
        return " "

    return _LIMIT.sub(capture, text), limits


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


def callback_proof(db, opaque, inbound):
    """Only expose a date for a CRM request recorded by this exact event."""
    from . import crm, crm_leads
    from .desk import occurrence

    stamp, provider = db.execute(
        "SELECT created_at,provider FROM messages WHERE id=? AND direction='inbound'",
        (inbound,),
    ).fetchone()
    event = occurrence(db, inbound) if provider == "ycloud" else datetime.fromisoformat(stamp)
    customer = crm.person(db, opaque)
    if event and customer:
        recorded = [
            lead
            for lead in crm_leads.active(db, customer).values()
            if lead["stage"] == "requested"
            and lead["action"]
            and lead.get("callbackAt") == int(event.timestamp() * 1000)
        ]
        dates = {item["due"] for item in recorded}
        if len(dates) == 1 and (due := dates.pop()):
            return dict(
                kind="callback",
                recorded=True,
                due=due,
                services=sorted(item["name"] for item in recorded),
            )
    # In application mode intake is durable before interpretation. This
    # separate fact never attests to a task, an appointment or a dispatch.
    if (
        customer
        and db.execute(
            """SELECT 1 FROM crm_turns WHERE inbound=? AND customer=?
           AND conversation=? AND result IS NULL""",
            (inbound, customer, opaque),
        ).fetchone()
    ):
        return dict(kind="callback", recorded=False, received=True)
    return dict(kind="callback", recorded=False)


def _extra_time(text):
    # Never infer an ordinal from prose that could contain another choice.
    return bool(
        re.search(
            r"\d|\b(?:hoje|amanha|segunda|terca|quarta|quinta|sexta|sabado|domingo|"
            r"meio[- ]dia|meia[- ]noite|horas?|primeir[ao]|ultim[ao])\b",
            _plain(text),
        )
    )


def fixed_prices(prices):
    from .quote_proof import amounts

    values = []
    for price in prices:
        label = price["price"]
        parsed = amounts(label)
        if not label.startswith("R$") or not parsed or len(parsed) != 1:
            return []
        values.extend(parsed)
    return values


def supported(proof, proposal, claims):
    return proof_error(proof, proposal, claims) is None


def proof_error(proof, proposal, claims, *, prices=None, sources=None):
    """Only the author can repair a draft. Never grant an invisible choice."""
    kind = proof["kind"]
    if (
        kind in {"check", "receipt", "price", "conflict"}
        or proof.get("recorded")
        or proof.get("visits")
        or proof.get("options")
    ) and not any("agenda_proof" in claim["references"] for claim in claims):
        return "Deixe explícito o fato de agenda_proof a conferir, sem citar a fonte interna."

    text = _plain(proposal)
    if kind == "external":
        # No inventory exists here. A request to check is not an offer.
        for clause in re.split(r"(?<=[.!?;])\s+|\n", text):
            if re.search(
                r"\b(?:(?:vagas?|horarios?|agenda) (?:esta(?:o)? |ficou |segue )?"
                r"(?:livres?|disponive(?:l|is))|(?:temos|tenho|ha|sobrou) "
                r"(?:(?:uma?|duas?|\d+) )?(?:vagas?|horarios?|disponibilidade|as \d+h))\b",
                clause,
            ) and not re.search(r"\bse (?:ha|temos|tenho|sobrou)\b", clause):
                return "Sem acesso à disponibilidade, só a equipe pode verificar a preferência."
    if kind == "price":
        from .quote_proof import amounts

        expected = fixed_prices(proof["prices"])
        if expected:
            # Verified groups exclude the customer's own budget and comparison deltas.
            spoken = [g["total"] for g in prices] if prices else amounts(proposal)
            if spoken != [sum(expected)] and (not spoken or sorted(spoken) != sorted(expected)):
                return "Confira o total ou os valores pedidos contra prices."
    if proof.get("slot"):
        from .visible_visit import visible

        if not visible(proposal, proof["today"], proof["service"], [proof["slot"]]):
            return "Confira o serviço, dia, horário e profissional de cada etapa da visita."
    if (
        kind == "list"
        and not proof.get("slot")
        and any(visit not in proposal for visit in proof["visits"])
    ):
        return "Inclua cada visita de visits inteira, com a respectiva profissional."
    confirmed_list = (
        kind == "list"
        and bool(proof.get("visits"))
        and proof.get("statuses") == ["confirmed"] * len(proof["visits"])
    )
    if kind != "receipt" and (
        re.search(
            r"\b(confirmei|reservei|agendei|marquei|cancelei|remarquei|cancelamento registrado)\b",
            text,
        )
        or re.search(
            r"\b(?:horario|reserva|visita|agendamento) (?:ja )?(?:foi |esta )?"
            r"(?:marcad|agendad|reservad|confirmad|cancelad)[oa]\b",
            text,
        )
        and (not confirmed_list or "cancel" in text)
    ):
        return "Não anuncie uma gravação sem recibo. Descreva só a consulta."
    if kind == "receipt":
        if not proof.get("saved") or (not proof.get("slot") and proof["visit"] not in proposal):
            return "Inclua visit exatamente como consta no recibo."
        if proof.get("completed") != "reschedule" and re.search(
            r"\b(?:remarquei|remarcad[oa]|reagendei|reagendad[oa])\b", text
        ):
            return "O recibo não comprova uma remarcação."
        if proof["cancelled"] and ("cancel" not in text or "horario confirmado" in text):
            return "Indique que a visita foi cancelada."
        if re.search(r"\b(cancelad[oa]|cancelei|cancelamento)\b", text) and not proof["cancelled"]:
            return "Este recibo não é um cancelamento."
    if kind in {"check", "receipt"} and not proof.get("slot"):
        visit = proof["visit"]
        if proposal.count(visit) != 1 or _extra_time(proposal.replace(visit, "")):
            return "Copie visit uma única vez. Não acrescente outros números, datas ou horários."
    if kind == "check":
        intended, opposite = ("cancel", "confirm") if proof["cancel"] else ("confirm", "cancel")
        if (
            "?" not in text
            or intended not in text
            or opposite in text
            or re.search(r"\b(?:remarc\w*|reagend\w*|trocar|alterar|mudar|ou|nao)\b", text)
        ):
            verb = "cancelar" if proof["cancel"] else "confirmar"
            return f"Pergunte se quer {verb} a visita, sem negação ou outra ação."
    if kind == "confirm_name" and (proof["name"] not in proposal or "?" not in proposal):
        return "Use exatamente o nome informado e faça uma pergunta."
    if kind == "options" and proof["options"]:
        if re.search(
            r"\bnao (?:consigo|posso|da (?:pra|para)) (?:te |fazer (?:a )?|"
            r"confirmar (?:a )?)?(?:reserv\w*|agend\w*|marc\w*|remarc\w*)",
            text,
        ):
            return "A opção permite solicitar o aceite e tentar gravar depois. Ainda não foi salva."
        if all("stages" in slot for slot in proof["options"]):
            from .visible_visit import visible

            if not visible(
                proposal,
                proof["today"],
                proof["service"],
                proof["options"],
                direct_sources=(
                    sources
                    if proof.get("exact")
                    and not any(
                        proof.get(k) for k in ("moving", "ambiguous", "conflict", "not_found")
                    )
                    else None
                ),
                clarification=proof.get("clarify_start", False),
                unavailable=proof.get("not_found"),
            ):
                return (
                    "Identifique o serviço, o dia, cada horário e a profissional correspondente "
                    "na ordem da consulta. Não acrescente horários ou profissionais."
                )
            return None
        # The surrounding language is free. Each selectable line and its
        # position must agree exactly, with no additional or duplicate slots.
        labels = [slot["time"] for slot in proof["options"]]
        lines = [line.strip() for line in proposal.splitlines()]
        visible = [line for line in lines if line in labels]
        if visible != labels or len(set(labels)) != len(labels):
            return "Inclua TODAS as opções do bloco, uma por linha, na ordem e sem marcadores."
        context = " ".join(line for line in lines if line not in labels)
        if proof["service"] not in context or _extra_time(context.replace(proof["service"], "")):
            return (
                "Inclua service literalmente. Deixe datas e números somente nas linhas de opções."
            )
    return None


def _repeated_service(text, services):
    # A catalog item is a type, never the number of appointments requested.
    # Do not turn repeated services or a group into one executable choice.
    if re.search(r"\b(?:nos dois|em dupla|duas pessoas|duas vezes)\b", text) or (
        re.search(r"\b(?:mais uma?|e outr[oa])\b", text)
        and (any(mentions(text, services)) or _start(text) is not None)
    ):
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
    # Occasion and body-part complements refer to the customer's own context.
    # Remove the complement, never the remaining subject of a mixed request.
    text = re.sub(
        r"\b(?:p(?:a)?ra|pro|na|no|da|do|minha|meu) "
        r"(?:(?:minha|meu|as?|os?) )?(?:bodas|colacao|formatura|casamento|cerimonia|"
        r"viagem|ferias|evento|festa|cabelos?|fios?|unhas?|pele|rosto|franja|raiz)\b",
        " ",
        text,
    )
    terms = {m[0] for m, _ in mentions(text, services)}
    # A coordinated price for two services says nothing about a second
    # beneficiary. Preserve all the other subject markers in the question.
    if len(terms) >= 2 and re.search(r"\b(?:quanto|preco|valor|custa|total)\b", text):
        text = re.sub(r"\bjunt[ao]s\b", "", text)
    scoped = text
    for name in terms:
        scoped = re.sub(r"\bde " + re.escape(name) + r"\b", "", scoped)
    if re.search(
        r"\b(?:horarios?|agendamentos?|reservas?|visitas?|atendimentos?|marcacoes|agenda) "
        r"d[aoe] (?!(?:manha|tarde|noite|hoje|amanha|dia|segunda|terca|quarta|quinta|sexta|"
        r"sabado|domingo|\d+)\b)\w+",
        scoped,
    ):
        return True
    # Detect a beneficiary slot, not a finite dictionary of relationships.
    # Date/time complements and explicit self-reference do not introduce a new person.
    for name in terms:
        term = re.escape(name)
        if re.search(rf"\b{term}\s+d[ao]\s+(?!(?:manha|tarde|noite|dia|hoje|amanha)\b)\w+", text):
            return True
        text = re.sub(rf"\b(?:para|pra|pro)\s+(?:(?:um|uma|o|a) )?{term}\b", " ", text)
    rest = re.sub(
        r"\b(?:para|pra|pro)\s+(?:mim|hoje|amanha|depois de amanha|"
        r"(?:o )?dia \d{1,2}(?:/\d{1,2})?|(?:as? )?\d+(?:(?:h|:|/)\d*)?|"
        r"(?:a )?(?:segunda|terca|quarta|quinta|sexta|sabado|domingo)|"
        r"(?:a )?(?:manha|tarde|noite)|"
        rf"(?:{PURPOSE}))\b",
        " ",
        text,
    )
    # Impersonal negation is not the subject of a third-party request.
    # Leave every other clause intact, in particular the actual beneficiary.
    rest = re.sub(r"\bnao precisa\b", "", rest)
    return bool(
        re.search(
            r"\b(para|pra|pro|pras|pros|levar|acompanhante|outra pessoa|tambem vai|"
            r"em nome d[aeo]|nos du[ao]s|ela|ele|dele|dela|terceir[oa]|eu e|queremos|"
            r"(?:a |o )?\w+ (?:quer|precisa|deseja|vai fazer)|junt[ao]s)\b",
            rest,
        )
        or re.search(
            r"\b(?:meu|minha|nosso|nossa) (?!(?:proxim[ao]|nome|horario|agenda|visita|reserva|"
            r"agendamento|orcamento|limite|bolso|medo|duvida|evento|prazo|"
            r"corte|atendimento|consulta|marcacao|servico|vaga)\b)\w+",
            rest,
        )
    )


def _identity(body, *, review_only=False):
    """Require a first-person declaration. A name by itself is not ownership."""
    match = re.fullmatch(
        r"(?:(?:oi+|ol[áa]|boa tarde|bom dia|boa noite)[,!.\s]+)?"
        r"(?:(?:sim|[ée] (?:para|pra) mim|isso)[,!.\s]+)*"
        r"(?:(?:eu )?sou (?:a |o )?|meu nome [ée] |me chamo |[ée] (?:para|pra) mim[, ]+)"
        r"([^\W\d_]+(?:[-' ][^\W\d_]+){1,5})[.!]?",
        body.strip(),
        re.I,
    )
    if not match or len(match[1]) > 80:
        return None
    name = match[1]
    from .memory_extract import SENSITIVE

    # "Sou ..." alone is also how people volunteer a role or a medical
    # condition. Only treat it as presentation with evidence of proper nouns.
    # Explicit naming markers also support uncapitalized input.
    words = name.split()
    connectors = {"de", "da", "do", "dos", "das"}
    if _plain(words[0]) in connectors or _plain(words[-1]) in connectors:
        return None
    names = [w for w in words if _plain(w) not in connectors]
    if len(names) < 2 or SENSITIVE.search(_plain(name)):
        return None
    weak = not re.search(r"\b(?:meu nome e|me chamo) ", _plain(body))
    if weak and re.search(
        r"\b(?:designer|profissional|especialista|cabeleireir[ao])\b", _plain(name)
    ):
        return None
    if weak and not review_only:
        if not all(word[0].isupper() and any(c.islower() for c in word) for word in names):
            return None
        if any(word != word.lower() for word in words if _plain(word) in connectors):
            return None
    if re.search(
        r"\b(?:muito|pouco|bem|super|bastante|mais|menos|com|sem|ao|a|em)\b", _plain(name)
    ):
        return None
    if re.search(
        r"\b(nao|mas|se|ou|e|para|talvez|sim|pode|cancelar|quero|mim|confirmo|"
        r"sou|loir[ao]|moren[ao]|natural|iluminad[ao]|cachead[ao]|ruiv[ao]|cliente|"
        r"fornecedora?|aqui|dele|dela|mae|pai|irmao?|filh[ao]|amig[ao]|uma?)\b",
        _plain(name),
    ):
        return None
    return name


def _matching_choices(text, choices, view, *, interrupted=False):
    """Narrow a delivered set. A write always requires exactly one result."""
    text = text.strip(" !.,")
    if not text or "?" in text or text == "segunda":
        return []
    # Repeating the service in an assent is evidence of scope. Consume the
    # published name only if it is unique, and verify the entire choice below.
    requested = list(mentions(text, view.get("services", [])))
    if requested:
        if len(requested) != 1 or not requested[0][1]:
            return []
        term, service = requested[0]
        text = text[: term.start()] + " " + text[term.end() :]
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
        rf"\b(?:{yes}|{action}|n?es[st][ae]|a|o|as|das|da|de|no|na|com|pra mim|"
        r"para mim|horario|opcao|por favor|obrigad[oa])\b",
        " ",
        rest,
    ).strip(" !.,")
    # Verbs and selectors bind to an offered operation. A social response
    # never does. A bare "sim" needs one direct, delivered yes/no question.
    verb = re.search(rf"\b{action}\b", text)
    direct = not interrupted and (
        re.fullmatch(r"(?:confirmo|aceito)", text)
        or (text == "sim" and len(choices) == 1 and view.get("asked_to_book"))
    )
    if verb and not re.search(
        rf"\b(?:pode|quero|vamos|prefiro|favor|sim) (?:mesmo )?{action}\b", text
    ):
        return []
    if interrupted and not (verb or (time is not None and named)):
        return []
    if remainder or not (
        verb
        or direct
        or (
            not interrupted and text == "sim" and len(choices) == 1 and choices[0]["op"] == "status"
        )
        or ordinal
        or time is not None
        or (named and text.startswith("com "))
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
        if requested and (
            command["op"] != "visit"
            or [item["service"] for item in command["items"]] != [service["id"]]
        ):
            continue
        if command["op"] == "status":
            if (
                ordinal
                or named
                or time is not None
                or (direct and command["status"] == "cancelled" and text == "confirmo")
            ):
                continue
            verbs = {"cancelar"} if command["status"] == "cancelled" else {"confirmar"}
        else:
            verbs = (
                {"remarcar", "reagendar"}
                if command.get("id")
                else {"marcar", "agendar", "reservar"}
            )
        if set(re.findall(rf"\b{action}\b", text)) - verbs:
            continue
        if command["op"] == "visit" and not (
            ordinal or verb or direct or time is not None or (named and view.get("refining"))
        ):
            continue
        if time is not None or named:
            items = command.get("items", [])
            if not items or (time is not None and time != min(i["start"] for i in items)):
                continue
            if named and not any(
                i["staff"] == named[0]["id"] and (time is None or i["start"] == time) for i in items
            ):
                continue
        matches.append(command)
    return matches


def _binding_question(body, offer=None):
    """Only an unambiguous direct question gives a bare selector binding force.

    A free-form question outside this narrow scope is still deliverable. It
    simply needs an explicit customer command rather than a bare "sim".
    """
    from .visible_visit import DAY, TIME

    question = _plain(body or "")
    if question.count("?") != 1 or not question.strip().endswith("?"):
        return False
    offer = offer or {}
    clause = re.split(r"[.!\n]", question.partition("?")[0])[-1].strip()
    verb = r"remarcar|reagendar" if offer.get("moving") else r"reservar|agendar|marcar"
    conjugated = (
        r"remarc[oa]|remarque|reagend[eo]"
        if offer.get("moving")
        else (r"reserv[oe]|agend[oe]|marco|marque")
    )
    action = re.match(
        rf"(?:(?:posso|quer|vamos|devo) (?:ja )?(?:te )?(?:{verb})"
        rf"|(?:quer que eu )?(?:{conjugated}))\b",
        clause,
    )
    if not action:
        return False
    rest = DAY.sub(" ", TIME.sub(" ", clause[action.end() :]))
    labels = offer.get("service", "").split(" + ")
    for option in offer.get("options", []):
        for stage in option.get("stages", []):
            labels.extend([stage["professional"], stage["professional"].split()[0]])
    for name in sorted(filter(None, labels), key=len, reverse=True):
        rest = re.sub(r"\b" + re.escape(_plain(name)) + r"\b", " ", rest)
    # Unknown qualifiers, alternatives, new beneficiaries, or conditions
    # change the scope. Do not try to infer them from an affirmative.
    return not re.sub(
        r"\b(?:[ao]s?|em|no|na|com|esse|essa|este|esta|horario|vaga|pra voce|para voce)\b",
        " ",
        rest,
    ).strip(" ,")


@dataclass(frozen=True)
class Candidate:
    """Private intent bound to one already delivered offer. Only proof goes on the wire."""

    proof: dict
    prior: dict
    command: dict
    name: str | None
    person: str
    publication: int
    control: int
    expiry: datetime

    def agrees(self, events, body):
        # Never turn an AI's choice of a passage into authority over hidden
        # clauses. Consent is for the whole visit and the entire current inbound.
        if self.proof.get("completing_identity"):
            events = [
                event
                for event in events
                if not (
                    event["kind"] == "introduction"
                    and event["subject"] == "self"
                    and not event["condition"]
                    and self.name
                    and self.name in event["quote"]
                )
            ]
        if len(events) != 1:
            return False
        event = events[0]
        service = event.get("service")
        items = self.command.get("items", [])
        return bool(
            event.get("kind") == self.proof["action"]
            and event.get("subject") == "self"
            and event.get("quote", "").strip() == body.strip()
            and body.strip()
            and event.get("condition") is None
            and (event.get("when") is None or event["when"] in body)
            and (service is None or (len(items) == 1 and service == items[0]["service"]))
        )


class CaptureTurn:
    def __init__(self, store, db, inbound):
        from . import agenda

        self.store, self.db, self.inbound = store, db, inbound
        self.view = agenda.snapshot(store, None)
        self.opaque = db.execute(
            "SELECT opaque_id FROM conversation_operation_ids i JOIN messages m "
            "ON i.conversation_id=m.conversation_id WHERE m.id=?",
            (inbound,),
        ).fetchone()[0]
        from . import crm

        self.person = crm.person(db, self.opaque)
        if not self.person:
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
        from . import agenda

        # The caller cannot supply this key. It survives a process restart
        # and is distinct for a contact and its booking in the same transaction.
        key = f"agenda:{self.inbound}:{payload['op']}"
        return agenda.execute(
            self.store, None, dict(payload, conversation=self.opaque, key=key), ai=True
        )

    def context(self):
        return self._previous_delivery(self.inbound)

    def _previous_delivery(self, inbound):
        # Only the immediately preceding inbound counts. A pause, takeover,
        # unpublished reply, CRM relink or catalog change invalidates its authority.
        row = self.db.execute(
            """SELECT d.state,d.expires,m.body=n.body,(
                SELECT o.body FROM messages o
                JOIN outbound_deliveries a ON a.outbound_message_id=o.id
                WHERE o.in_reply_to_message_id=m.id AND a.status_conflict=0
                AND a.state IN ('accepted','sent','delivered','read')
                ORDER BY o.id DESC LIMIT 1)
            FROM agenda_dialog d
            JOIN messages m ON m.id=d.inbound
            JOIN messages n ON m.conversation_id=n.conversation_id
            JOIN message_processing p ON p.inbound_message_id=m.id
            JOIN message_processing q ON q.inbound_message_id=n.id
            WHERE n.id=? AND m.id<n.id AND p.automation_revision=q.automation_revision
            AND d.control=? AND d.published=? AND d.expires>clock_timestamp()
            AND NOT EXISTS (SELECT 1 FROM messages x WHERE x.conversation_id=m.conversation_id
               AND x.direction='inbound' AND x.id>coalesce(
                    (SELECT max(member_id) FROM waha_message_batches WHERE leader_id=m.id),m.id)
               AND x.id<n.id)
            AND (d.state->>'receipt' IS NOT NULL OR EXISTS (
              SELECT 1 FROM messages o JOIN outbound_deliveries a ON a.outbound_message_id=o.id
              WHERE o.in_reply_to_message_id=m.id AND a.status_conflict=0
              AND a.state IN ('accepted','sent','delivered','read')
              AND (n.provider<>'ycloud' OR NOT EXISTS (
                SELECT 1 FROM messages z WHERE (z.id=n.id OR z.id IN
                 (SELECT member_id FROM waha_message_batches WHERE leader_id=n.id))
                AND NOT EXISTS (
                  SELECT 1 FROM inbound_event_receipts r
                  WHERE r.provider=z.provider AND r.provider_message_id=z.provider_message_id
                  AND r.channel_id=z.recipient_address AND r.customer_address=a.recipient_address
                  AND r.message_occurred_at::timestamptz > a.accepted_at::timestamptz)))))""",
            (inbound, self.store.revision, self.store.profile.version),
        ).fetchone()
        if not row or row[0].get("owner") != self.owner():
            return {}, None
        return dict(row[0], repeated=row[2], delivered=row[3]), row[1]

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

    def select(self, action, name=None):
        from . import crm, interpret

        if interpret.mode() == "off":
            return self.accept(action, name)
        # Build only a conditional projection. No reservation, promotion or
        # receipt yet. The author can decline the action or surface a condition.
        if action["op"] == "status":
            visit = next(
                (
                    v
                    for v in self.future
                    if v["id"] == action["id"] and v["version"] == action["version"]
                ),
                None,
            )
            if not visit:
                return dict(kind="expired")
            kind = "cancel" if action["status"] == "cancelled" else "confirm"
        else:
            names = {s["id"]: s["name"] for s in self.view["services"]}
            visit = dict(
                action,
                items=sorted(
                    (dict(i, name=names[i["service"]]) for i in action["items"]),
                    key=lambda item: item["start"],
                ),
            )
            kind = "reschedule" if action.get("id") else "book"
        if not self.customer:
            name = name or crm.declared_name(self.db, self.opaque)
        proof = dict(
            kind="candidate",
            action=kind,
            visit=self.visit_label(visit),
            needs_name=not (self.customer or name),
            completing_identity=bool(self.previous.get("selected")),
            **self.details(visit),
        )
        return Candidate(
            proof,
            self.previous,
            action,
            name,
            self.person,
            self.store.profile.version,
            self.store.revision,
            self.expires,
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
        # Persist the actual command with the committed version. A confirmed
        # visit alone cannot distinguish creation, rescheduling and check-in.
        if action["op"] == "visit":
            completed = "reschedule" if action.get("id") else "book"
        else:
            completed = "cancel" if current["status"] == "cancelled" else "confirm"
        receipt = self.make_receipt(current, completed)
        self.view = saved
        return self.remember(self.proof(receipt), receipt=receipt)

    def make_receipt(self, current, completed):
        return dict(id=current["id"], version=current["version"], completed=completed)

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

    def visit_label(self, visit):
        return visit_label(visit, {s["id"]: s["name"] for s in self.view["staff"]})

    def details(self, visit):
        return dict(
            today=self.today,
            service=" + ".join(i["name"] for i in visit["items"]),
            slot=_display(visit, {s["id"]: s["name"] for s in self.view["staff"]}),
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
                    saved=dict(id=visit["id"], version=visit["version"]),
                    completed=receipt.get("completed"),
                    **self.details(visit),
                    visit=self.visit_label(visit),
                    cancelled=visit["status"] == "cancelled",
                )
        return dict(kind="expired")

    def visit_list(self):
        return self.remember(
            dict(
                kind="list",
                visits=[self.visit_label(v) for v in self.future],
                **(self.details(self.future[0]) if len(self.future) == 1 else {}),
                statuses=[v["status"] for v in self.future],
            )
        )

    def consult(self, body):
        text = _normalize_time(_plain(body.strip()))
        prior = self.previous
        partial = prior.get("request", {})
        today = date.fromisoformat(self.today)
        temporal, limits = _window(text)
        day, start = _day(temporal, today), _start(temporal)
        if _third_party(text, self.view["services"]):
            from . import memory_extract

            # A possessive may refer to a colour or a person. Allow only a
            # clarification, under the same guard that removes history and
            # memory. Do not resolve, remember, or carry a selection forward.
            if (
                memory_extract.ambiguous(body)
                and not day
                and start is None
                and not limits
                and re.search(r"(?:\b(?:mais|menos) |\+ *)\w+", text)
                and not _third_party(re.sub(r"\bdel[ae]\b", "", text), self.view["services"])
            ):
                return dict(kind="conversation", clarify="ambiguous_reference")
            return None
        from . import crm_leads, memory

        if limits and (
            prior.get("move")
            or prior.get("offer", {}).get("moving")
            or re.search(r"\b(?:remarcar|reagendar|alterar)\b", text)
        ):
            return dict(kind="clarify")
        if crm_leads.callback(text):
            return callback_proof(self.db, self.opaque, self.inbound)
        uncertain = re.search(r"\b(nao|nem|talvez|se|mas|exceto|menos|ou)\b", text)
        if _repeated_service(text, self.view["services"]):
            return dict(kind="ask_people")
        found = list(mentions(text, self.view["services"]))
        if any(s is None for _, s in found):
            return dict(kind="ask_service")
        services = [s for _, s in found]
        if len({s["id"] for s in services}) < len(services):
            return dict(kind="ask_people")
        # A negative qualifier cannot silently reappear in a combined visit.
        # Preserve the distinction between no topic and a rejected topic.
        if services:
            services = crm_leads.interests(text, self.view["services"])
            if not services:
                return dict(kind="clarify" if prior.get("choices") else "conversation")
        price = re.search(r"\b(preco|valor|quanto|custa|custaria|orcamento)\b", text)
        if re.search(r"\bquanto (?:tempo|demora|dura)\b", text):
            price = None
        if re.search(r"\b(?:meu|do|no) orcamento\b", text):
            price = None
        if price:
            if not services and prior.get("choices"):
                codes = {i["service"] for i in prior["choices"][0].get("items", [])}
                services = [s for s in self.view["services"] if s["id"] in codes]
            if not services:
                ids = partial.get("services", [partial.get("service")])
                services = [s for s in self.view["services"] if s["id"] in ids]
            if not services:
                return dict(kind="conversation")
            proof = dict(
                kind="price", prices=[dict(name=s["name"], price=s["price"]) for s in services]
            )
            if len(fixed := fixed_prices(proof["prices"])) > 1:
                proof["total_cents"] = sum(fixed)
            # A price question is never consent. Keep only an unchanged, already
            # delivered booking offer, with its original deadline and authorization.
            offered = prior.get("choices", [])
            if (
                offered
                and not uncertain
                and not day
                and not limits
                and start is None
                and all(c["op"] == "visit" for c in offered)
            ):
                service_ids = {item["service"] for item in offered[0]["items"]}
                if {s["id"] for s in services} == service_ids:
                    return self.remember(
                        proof,
                        continue_offer=True,
                        interrupted=True,
                        request=partial,
                        choices=offered,
                        offer=prior["offer"],
                        versions=prior["versions"],
                    )
            # Keep only search parameters, never grant a slot on the basis
            # of a price. A later request must lead to a fresh availability check.
            request = dict(
                day=day or partial.get("day"),
                start=start if start is not None else (None if limits else partial.get("start")),
                limits=limits or partial.get("limits", {}),
            )
            if len(services) == 1:
                request["service"] = services[0]["id"]
            else:
                request["services"] = [s["id"] for s in services]
            return self.remember(proof, request=request)
        if uncertain:
            # Keep a positive subject for follow-up questions, never consent.
            if services and not prior.get("choices"):
                ids = [s["id"] for s in services]
                request = dict(service=ids[0]) if len(ids) == 1 else dict(services=ids)
                return self.remember(dict(kind="conversation"), request=request)
            return dict(
                kind="clarify"
                if prior.get("choices")
                or re.search(r"\b(?:agendar|marcar|cancelar|remarcar|confirmar)\b", text)
                else "conversation"
            )
        if re.search(
            r"\b(?:orcamento|limite|desconto|car[oa]|parcel\w*|meu bolso|"
            r"medo|receio|insegur\w*|vergonha|preocup\w*)\b",
            text,
        ):
            ids = [s["id"] for s in services]
            request = (
                (dict(service=ids[0]) if len(ids) == 1 else dict(services=ids)) if ids else partial
            )
            # Keep the subject, not authorization or obsolete terms of sale.
            return self.remember(dict(kind="conversation"), request=request)
        if prior.get("selected"):
            if self.versions([prior["selected"]]) != prior["versions"]:
                return dict(kind="expired")
            from . import interpret

            name = _identity(body)
            if name and (
                interpret.mode() == "off" or re.search(r"\b(?:meu nome e|me chamo) ", text)
            ):
                return self.select(prior["selected"], name)
            if re.fullmatch(r"(?:sim|isso|(?:e )?(?:pra|para) mim|sou eu)[!. ]*", text):
                return self.select(prior["selected"], prior.get("name"))
            if not services and (name := name or _identity("Sou " + body)):
                return self.remember(
                    dict(kind="confirm_name", name=name),
                    continue_offer=True,
                    selected=prior["selected"],
                    name=name,
                    versions=prior["versions"],
                )
            if not services and _start(text) is None:
                # Never feed a description back as a candidate name or accept
                # it on the next "yes". An interrupted selection has expired.
                return dict(kind="clarify")
        choices = prior.get("choices", [])
        if choices:
            if self.versions(choices) != prior["versions"]:
                return dict(kind="expired")
            binding = _binding_question(prior.get("delivered"), prior["offer"])
            matches = _matching_choices(
                text,
                choices,
                dict(
                    self.view,
                    refining=prior["offer"].get("ambiguous"),
                    asked_to_book=binding,
                ),
                interrupted=prior.get("interrupted", False),
            )
            # Never reinterpret a stage as arrival, even if another option
            # starts then. Keep the original expiry and require a new selection.
            if (
                start is not None
                and not day
                and not services
                and any(
                    min(i["start"] for i in c["items"]) < start
                    and any(i["start"] == start for i in c["items"])
                    for c in choices
                    if c["op"] == "visit"
                )
            ):
                offer = dict(prior["offer"], clarify_start=True)
                return self.remember(
                    offer,
                    continue_offer=True,
                    choices=choices,
                    request=partial,
                    offer=offer,
                    versions=prior["versions"],
                )
            if (
                prior["offer"].get("clarify_start")
                and start is None
                and not re.search(r"\b(?:primeir[oa]|segund[oa]|terceir[oa]|ultim[oa])\b", text)
                and matches
            ):
                # Generic assent cannot resolve a conflict about arrival.
                matches = []
            from . import interpret

            # A non-binding "sim" still permits asking about the same
            # single slot. It never licenses select() on this turn.
            if (
                not matches
                and not binding
                and not prior.get("interrupted")
                and not prior["offer"].get("clarify_start")
                and len(choices) == 1
                and choices[0]["op"] == "visit"
                and text.strip(" !.,") == "sim"
                and interpret.mode() != "off"
            ):
                matches = choices
            if len(matches) == 1:
                action = matches[0]
                # An explicit booking command can select an option even if
                # reception asked only for a preference. A selector alone cannot.
                implicit = action["op"] == "visit" and not re.search(
                    r"\b(?:reservar|agendar|marcar|remarcar|reagendar|confirmo|aceito)\b", text
                )
                if (
                    implicit
                    and (interpret.mode() != "off" or _has(text, "prefiro"))
                    and (prior.get("interrupted") or not binding)
                ):
                    slot = prior["offer"]["options"][choices.index(action)]
                    offer = dict(
                        prior["offer"], options=[slot], ambiguous=False, confirm_choice=True
                    )
                    return self.remember(
                        offer,
                        continue_offer=True,
                        choices=matches,
                        request=partial,
                        offer=offer,
                        versions=self.versions(matches),
                    )
                return self.select(action)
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
                    request=partial,
                    offer=offer,
                    versions=self.versions(matches),
                )
            # Keep a still-valid priced offer through a courtesy, never its
            # authorization. A later selection must bind explicitly to the offer.
            if prior.get("interrupted") and re.fullmatch(
                r"(?:(?:ok|certo|perfeito|sim|entendi|valeu|obrigad[oa]|brigad[oa]|👍)[ ,!.]*)+",
                text,
            ):
                return self.remember(
                    dict(kind="conversation"),
                    continue_offer=True,
                    interrupted=True,
                    request=partial,
                    choices=choices,
                    offer=prior["offer"],
                    versions=prior["versions"],
                )
        if self.customer and re.search(
            r"\b(?:ficou|marc[ao]do|reservad[ao]|agendad[ao]) (?:p(?:a)?ra )?"
            r"(?:que (?:horas?|dia)|quando)|\b(?:que horas|quando) (?:mesmo|ficou|eu marquei)\b",
            text,
        ):
            return self.visit_list()
        checking = re.fullmatch(r"(?:deu certo|conseguiu|ficou marcado)[!?. ]*", text)
        if checking and self.customer and not prior.get("receipt"):
            # Reception may have intervened. Read the current owner's schedule,
            # never infer a write or revive an older offer from chat history.
            return self.visit_list()
        if prior.get("receipt") and (prior["repeated"] or checking):
            return self.remember(
                self.proof(prior["receipt"]), receipt=prior["receipt"], continue_offer=True
            )
        if (
            re.search(r"\b(confirmo|sim|pode marcar|pode ser|pode cancelar|pode remarcar)\b", text)
            and not services
        ):
            return dict(kind="conversation" if prior.get("interrupted") else "expired")
        replacing = partial and re.search(r"\b(?:troca[r]?|mudar)\b.+?\bpor (.+)", text)
        if replacing and not re.search(r"\b(?:cancelar|confirmar|remarcar|reagendar)\b", text):
            services = [s for _, s in mentions(replacing[1], self.view["services"])]
            if not services:
                return dict(kind="ask_service")
        elif re.search(r"\b(remarcar|reagendar|cancelar|confirmar|alterar|mudar|trocar)\b", text):
            return self.change(text, day, start)
        if re.search(
            r"\b(?:(?:meus?|minhas?) (?:proxim[oa]s? )?(?:horario|agenda|visita|reserva|"
            r"agendamento|atendimento|marcacao)|(?:tenho|estou|fiquei) (?:algo |algum |alguma |"
            r"um |uma )?(?:marcad[oa]|agendad[oa]|reservad[oa]|agendamento|reserva)|"
            r"quando (?:eu )?vou (?:ai|ao salao)|qual (?:o )?dia (?:eu )?marquei)",
            text,
        ) and (not services or not (day or start is not None)):
            return self.visit_list()
        # "Fiquei agendada?" refers to a current booking, even though "fiquei"
        # can also introduce a past episode. Prefer the authoritative list above.
        if memory._reference(text) and not day and start is None:
            return dict(kind="conversation")
        if prior.get("offer", {}).get("moving") and (day or start is not None):
            candidate = choices[0] if choices else None
            target = next(
                (
                    v
                    for v in self.future
                    if candidate
                    and v["id"] == candidate["id"]
                    and v["version"] == candidate["version"]
                ),
                None,
            )
            if not target or services or _has(text, "com") or limits:
                return dict(kind="clarify")
            return self.move(target, day or partial.get("day"), start)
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
        named_staff = any(_has(text, s["name"].split()[0]) for s in self.view["staff"])
        scheduling = re.search(
            r"\b(?:agenda\w*|marcar|marco|hora\w*|vaga\w*|encaixe|reservar|"
            r"disponibilidade|disponivel|vir|ir|tem como|atende\w*)\b",
            text,
        )
        if (
            not day
            and start is None
            and not scheduling
            and not named_staff
            and not limits
            and not prior.get("move")
        ):
            # "Com" can introduce a concern, a condition or a product. A
            # service being discussed isn't necessarily an appointment request.
            if services and not partial.get("day") and partial.get("start") is None:
                intent = re.search(r"\b(?:quero|queria|gostaria|preciso|vou fazer)\b", text)
                if not intent or re.search(
                    r"\b(?:medo|receio|insegur\w*|duvida|como|car[oa])\b", text
                ):
                    ids = [s["id"] for s in services]
                    return self.remember(
                        dict(kind="conversation"),
                        request=(dict(service=ids[0]) if len(ids) == 1 else dict(services=ids)),
                    )
            if not services:
                if partial and not choices:
                    return self.remember(
                        dict(kind="conversation"), continue_offer=True, request=partial
                    )
                return dict(kind="conversation")
        if (
            not services
            and not day
            and start is None
            and not named_staff
            and not partial
            and not limits
        ):
            return dict(kind="conversation")
        if limits:
            partial = dict(partial, start=None)
        elif start is None:
            limits = partial.get("limits", {})
        if limits.get("earliest", 0) >= 1440:
            return dict(kind="clarify")
        if not services and partial.get("services") and (day or start is not None or limits):
            catalog = {s["id"]: s for s in self.view["services"]}
            services = [catalog[k] for k in partial["services"]]
        if len(services) > 1:
            return self.combined(
                temporal, day or partial.get("day"), services, partial, limits=limits
            )

        if (
            not partial
            and choices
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
        if not services and not (start is not None or day or named or limits):
            return dict(kind="ask_service")
        if partial.get("service") and services and services[0]["id"] != partial["service"]:
            partial = {k: v for k, v in partial.items() if k in ("day", "start")}
        if (
            re.search(r"\b\d+/", temporal)
            and not day
            or re.search(r"\b\d+[h:]", temporal)
            and start is None
        ):
            return dict(kind="clarify")
        if not day:
            day = partial.get("day")
        if start is None:
            start = partial.get("start")
        person = named[0]["id"] if named else partial.get("staff")
        request = dict(
            service=services[0]["id"] if services else None,
            day=day,
            start=start,
            staff=person,
            limits=limits,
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
        if start is None and limits:
            start = limits.get("earliest", 0)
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
        return self.offer(options, service["name"], request=request)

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

    def combined(self, text, day, services, partial, *, limits):
        """Keep the ordered request separate from executable, delivered offers."""
        from itertools import islice, product

        ids = [s["id"] for s in services]
        label = " + ".join(s["name"] for s in services)
        start = _start(text)
        if start is None:
            start = partial.get("start")
        plan = [dict(service=k, start=None, staff=None) for k in ids]
        if partial.get("services") == ids and partial.get("plan"):
            plan = partial["plan"]
        parts = re.split(r"\s*(?:,|\be\b|\+)\s*", text)
        # A single time qualifies the visit. Multiple times need to map
        # unambiguously to individual services in the customer's own order.
        timed = re.findall(r"\b\d{1,2}[h:]", text)
        named = [s for s in self.view["staff"] if _has(text, s["name"].split()[0])]
        if len(timed) > 1 or named or _has(text, "com"):
            if len(parts) != len(services):
                return dict(kind="ask_parts")
            for part, service, item in zip(parts, services, plan, strict=True):
                if [s for _, s in mentions(part, services)] != [service]:
                    return dict(kind="ask_parts")
                if _day(part, date.fromisoformat(self.today)) not in (day, None):
                    return dict(kind="clarify")
                if _has(part, "com"):
                    team = self.professionals(part, service)
                    if len(team) != 1:
                        return dict(kind="ask_professional")
                    item["staff"] = team[0]["id"]
                if len(timed) > 1:
                    item["start"] = _start(part)
                    if item["start"] is None:
                        return dict(kind="ask_parts")
            if len(timed) > 1:
                start = plan[0]["start"]
        if timed and start is None:
            return dict(kind="clarify")
        if day and (
            day < self.today
            or day == self.today
            and start is not None
            and start <= self.view["now"]
        ):
            day = None
        request = dict(services=ids, day=day, start=start, plan=plan, limits=limits)
        if start is None and limits:
            start = limits.get("earliest", 0)
            if day == self.today:
                start = max(start, self.view["now"] + 1)
        if not day or start is None:
            return self.remember(
                dict(kind="ask_time", service=label, needs_day=not day, needs_time=start is None),
                request=request,
            )
        teams = [
            [
                s
                for s in self.professionals("", service)
                if not item["staff"] or s["id"] == item["staff"]
            ]
            for item, service in zip(plan, services, strict=True)
        ]
        if not all(teams):
            return dict(kind="ask_professional")
        options = []
        # Bound CPU for large catalogs. Validate every offered combination
        # with the very same engine as the human booking command.
        for team in islice(product(*teams), 48):
            at = start
            items = []
            for item, staff in zip(plan, team, strict=True):
                if item["start"] is not None:
                    at = item["start"]
                if at >= 1440 or (day, at) <= (self.today, self.view["now"]):
                    return dict(kind="clarify")
                items.append(dict(service=item["service"], start=at, staff=staff["id"]))
                at += next(k["minutes"] for k in staff["skills"] if k["service"] == item["service"])
            options.extend(self.options(day, items))
        return self.offer(options, label, request=request)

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
                dict(kind="which", visits=[self.visit_label(v) for v in self.future]),
                change=actions[0],
            )
        target = matches[0]
        if target["sender"] and target["sender"] != target["customer"]:
            return None
        # A reference to one step cannot alter the other steps of a
        # combined visit. Ask about the scope before offering a whole move.
        requested = {s["id"] for _, s in mentions(text, self.view["services"]) if s}
        actual = {item["service"] for item in target["items"]}
        if requested and requested != actual:
            return dict(kind="clarify", scope="whole_visit")
        version = dict(id=target["id"], version=target["version"])
        if actions[0] in {"cancelar", "confirmar"}:
            cancel = actions[0] == "cancelar"
            command = dict(
                op="status",
                **version,
                status="cancelled" if cancel else "confirmed",
            )
            proof = dict(
                kind="check", cancel=cancel, visit=self.visit_label(target), **self.details(target)
            )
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
        names = {s["id"]: s["name"] for s in self.view["services"]}
        label = " + ".join(names[i["service"]] for i in command["items"])
        return self.offer(options, label, moving=True, request=dict(day=day, start=start))

    def slots(self, command):
        return self.run(**dict(command, op="slots"))["alternatives"]

    def offer(self, options, service, moving=False, conflict=False, request=None):
        choices, labels = [], []
        staff = {s["id"]: s["name"] for s in self.view["staff"]}
        # Only the presented subset ever enters the consent ledger.
        limits = (request or {}).get("limits", {})
        if limits:
            minutes = {
                (s["id"], k["service"]): k["minutes"]
                for s in self.view["staff"]
                for k in s["skills"]
            }

            def fits(slot, command):
                arrival = slot["start"]
                if not limits.get("earliest", 0) <= arrival <= limits.get("arrival", 1439):
                    return False
                # A simultaneous visit finishes after the longest path, not
                # after the sum of durations nor the start of its last step.
                items = command["items"]
                offset = arrival - min(i["start"] for i in items)
                end = max(i["start"] + minutes[i["staff"], i["service"]] for i in items)
                return offset + end <= limits.get("departure", 1440)

            options = [(slot, cmd) for slot, cmd in options if fits(slot, cmd)]
        exact = []
        if request and request.get("start") is not None:
            exact = [
                (slot, cmd)
                for slot, cmd in options
                if slot["day"] == request["day"] and slot["start"] == request["start"]
            ]
        for slot, command in sorted(exact or options, key=lambda o: (o[0]["day"], o[0]["start"]))[
            :3
        ]:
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
            labels.append(dict(time=" + ".join(parts), **_display(selected, staff)))
            choices.append(selected)
        from . import crm

        proof = dict(
            kind="options",
            moving=moving,
            unchanged_original=moving and not conflict,
            today=self.today,
            exact=bool(exact),
            ambiguous=len(exact) > 1,
            service=service,
            options=labels,
            needs_name=not (self.customer or crm.declared_name(self.db, self.opaque)),
            conflict=conflict,
        )
        if request and request.get("start") is not None and not exact:
            start = request["start"]
            proof["not_found"] = dict(day=request["day"], at=f"{start // 60:02d}h{start % 60:02d}")
        return self.remember(
            proof,
            choices=choices,
            offer=proof,
            versions=self.versions(choices),
            request=request or {},
        )


def prepare(store, claim, message, current):
    try:
        with store.journal.lock, store._connect() as db:
            if not current() or (
                not store.can_schedule()
                if hasattr(store, "can_schedule")
                else store.settings.limit - store.used < 2
            ):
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


def resolve(store, claim, message, current, candidate, events):
    """Consume the *server's* plan once, outside either provider call."""
    from . import interpret

    try:
        with store.journal.lock, store._connect() as db:
            db.execute("SELECT revision FROM agenda_control FOR UPDATE")
            if (
                store.paused
                or not current()
                or store.revision != candidate.control
                or store.profile.version != candidate.publication
            ):
                return None
            turn = CaptureTurn(store, db, claim.inbound_message_id)
            if turn.person != candidate.person:
                return None
            # Recovery never grants the old command new authority.
            prior = db.execute(
                "SELECT state FROM agenda_dialog WHERE inbound=?", (turn.inbound,)
            ).fetchone()
            if prior:
                receipt = prior[0].get("receipt")
                return (
                    turn.proof(receipt) if receipt and prior[0]["owner"] == turn.owner() else None
                )
            if (
                turn.previous != candidate.prior
                or not turn.expires
                or turn.expires != candidate.expiry
                or turn.today != candidate.proof["today"]
                or turn.versions(turn.previous.get("choices") or [candidate.command])
                != turn.previous["versions"]
            ):
                return dict(kind="expired")
            if interpret.mode() != "apply" or not candidate.agrees(events, message.body):
                return dict(kind="clarify", scope="authorization")
            # The command and any name originate in verified local state.
            # Agenda rechecks conflicts, role, version and beneficiary inside
            # this same transaction, including promotion and the receipt.
            return turn.accept(dict(candidate.command), candidate.name)
    except (HTTPException, ValueError):
        return None
