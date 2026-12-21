"""Ephemeral topic hints. Never an authoritative state, a quote or a booking."""

import re
from dataclasses import dataclass

from turn_context import DAY, SERVICE, Note, summary

from rj_studio_ai.conversational_surface import normalized

# Match closed names only. Unknown expressions stay in the customer's own message.
ITEM = re.compile(
    rf"\b({SERVICE}|(?<=[oa] )primeir[ao]|(?<=[oa] )segund[ao]|(?<=[oa] )terceir[ao])\b"
)
WANT = re.compile(
    r"\b(quero|queria|preciso|decidi|vou|vamos fazer|gostaria|prefiro|pode incluir)\b"
)
MAY = re.compile(
    r"\b(talvez|quem sabe|se |penso |pensando em|entre |ainda nao decidi|"
    r"na duvida|acho que|pode ser que|se der)\b"
)
REMOVE = re.compile(
    r"\b(nao (?:quero|vou|preciso)|sem|nem|desisti d[aoe]|esquece|em vez de|tira|dispenso)\b"
)
PAST = re.compile(r"\b(fiz|tenho|tive|uso|ofereceram|ja fiz|sempre faco|fez|minha filha)\b")
FOCUS = re.compile(r"\b(prioridade|principal|foco|primeiro)\b")
MONEY = re.compile(
    r"\b(precos?|valores|valor|custa\w*|custos?|orcamento\w*|investimento|"
    r"quanto (?!tempo|dura|demora|leva|horas|mais)\w+|sai por|fica em quanto|a partir de|"
    r"cobram|gasto|gastar|desembolso|em media|"
    r"por quanto|faixa de|cabe no|no bolso|reais)\b|r\$"
)
NOT_MONEY = re.compile(
    r"\b(nao (?:quero|preciso|era|perguntei|e)|sem|deixa|esquece)\b.{0,22}\b"
    r"(preco|valor|orcamento)|\b(preco|valor|orcamento) (?:eu )?(?:ja sei|depois|pra depois)"
)
BOOK = re.compile(r"\b(marcar|agendar|reservar|encaixar|vaga|horario disponivel)\b")
CLEAR = re.compile(
    r"\b(esque[cç]a tudo|esquece tudo|apague tudo|esquece o que eu disse|"
    r"mudei de ideia)\b|^(?:obrigad[ao],? )?(?:desisti|deixa pra la|nao quero mais|vou pensar)$"
)


@dataclass(frozen=True)
class View:
    notes: dict
    confirmed: tuple
    optional: tuple
    priority: str | None
    price: bool | None
    targets: tuple
    booking: bool


def name(word, ordered):
    if word.startswith(("primeir", "segund", "terceir")):
        index = {"pri": 0, "seg": 1, "ter": 2}[word[:3]]
        return ordered[index] if index < len(ordered) else None
    return "corte" if word == "cortar" else word


def price_signal(text, previous):
    # Conservatively abstain on short ambiguous replies or a probable quote continuation.
    if NOT_MONEY.search(text) and not MONEY.search(NOT_MONEY.sub("", text)):
        return False
    if MONEY.search(text):
        return True
    if (
        previous
        and re.match(r"^(?:e |pra |para |o |a )", text)
        and not WANT.search(text)
        and "outra" not in text
    ):
        return True if ITEM.search(text) else None
    if re.fullmatch(r"(?:e )?(?:quanto|aquela outra|esse|essa|e esse|fica como)", text):
        return None
    if previous and len(text.split()) <= 6 and not WANT.search(text):
        return None
    return False


def apply_mentions(text, items, source, stamp, price):
    ordered = tuple(items)
    mentions = [(m, key) for m in ITEM.finditer(text) if (key := name(m[1], ordered))]
    focus = None
    mode = None
    start = 0
    for i, (m, key) in enumerate(mentions):
        before = text[start : m.start()]
        start = m.end()
        after = text[start : mentions[i + 1][0].start() if i + 1 < len(mentions) else None]
        # A boundary starts a new clause. Coordinations inherit their own head.
        lead = re.split(r"[.!?;]|\bmas\b", before)[-1]
        if FOCUS.search(lead):
            focus = key
        if len(lead) != len(before):
            mode = None
        if re.match(r"^\s+nao(?:$|,| quero)", after) or REMOVE.search(lead):
            mode = "out"
        elif re.search(r"\bdeixa so\b", lead) and not price:
            mode = "yes"
        elif PAST.search(lead) and not WANT.search(lead):
            mode = None
        elif (
            MAY.search(lead)
            or re.match(r"^,? (?:ainda nao decidi|talvez$)", after)
            or re.search(r"\bou\b", lead + " " + after)
        ):
            mode = "maybe"
        elif (
            WANT.search(lead)
            or re.match(r"^ (?:eu )?quero\b", after)
            or not i
            and ordered
            and re.match(r"^e\b", lead)
            and price is False
        ):
            mode = "yes"
        elif price and MONEY.search(lead):
            mode = None
        if mode == "out":
            items.pop(key, None)
        elif mode:
            if mode == "yes" and re.search(r"\bso\b", lead) and not price:
                items.clear()
            items[key] = Note(
                mode, source, stamp + 14 * DAY, "hipótese" if mode == "maybe" else "declarado"
            )
    return focus, tuple(dict.fromkeys(key for _, key in mentions))


def project(rows, now):
    rows = [r for r in rows if 0 <= now - r[1] < 14 * DAY][-32:]
    notes = summary(rows, now)
    notes.pop("serviço", None)
    items = {}
    priority = None
    price = None
    targets = ()
    booking = False
    for source, stamp, body in rows:
        text = " ".join(normalized(body).split()).strip(" .!?")
        if CLEAR.search(text):
            items.clear()
            priority = price = None
        price = price_signal(text, price)
        booking = bool(BOOK.search(text) and not re.search(r"\b(nao|sem|talvez|se|duvida)\b", text))
        focus, mentioned = apply_mentions(text, items, source, stamp, price)
        if focus:
            priority = focus
        if priority not in items:
            priority = None
        targets = (mentioned or tuple(items)) if price else ()
        if (
            re.search(r"\b(foto|imagem|referencia)\b", text)
            and re.search(r"\b(a noite|mais tarde|depois|amanha)\b", text)
            and "foto" not in notes
        ):
            notes["foto"] = Note("adiada, não cobrar", source, stamp + 14 * DAY)
    confirmed = tuple(k for k, n in items.items() if n.value == "yes")
    optional = tuple(k for k, n in items.items() if n.value == "maybe")
    priority = priority if priority in confirmed else next(iter(confirmed), None)
    for key, n in items.items():
        notes["interesse " + key] = Note(
            "declarado" if key in confirmed else "opcional", n.source, n.expires, n.evidence
        )
    if priority:
        n = items[priority]
        notes["foco"] = Note(priority, n.source, n.expires, "hipótese")
    if rows:
        if price or booking:
            notes["pedido"] = Note(
                " e ".join(x for x, b in (("preço", price), ("agendar", booking)) if b),
                source,
                stamp + DAY,
                "hipótese",
            )
        elif notes.get("pedido") and notes["pedido"].value == "preço":
            notes.pop("pedido")
    return View(notes, confirmed, optional, priority, price, targets, booking)


def recall(db, cid, revision, now):
    rows = db.execute(
        """select t.id,o.at,t.body from turns t join origins o on o.tid=t.id
    where t.chat=? and o.revision=? and o.profile='V5.1' and o.at>? and o.at<=?
    order by t.rowid desc limit 32""",
        (cid, revision, now - 14 * DAY, now),
    ).fetchall()
    return project(reversed(rows), now)
