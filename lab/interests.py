"""Ephemeral topic hints. Never an authoritative state, a quote or a booking."""

import re
from dataclasses import dataclass

from turn_context import DAY, SERVICE, WEEK, Note, summary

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
    r"\b(precos?|valores|valor|quantia|custa\w*|custos?|orcamento\w*|investimento|"
    r"quanto (?!tempo|dura|demora|leva|horas|mais)\w+|sai por|fica em quanto|a partir de|"
    r"cobram|gasto|gastar|desembolso|total|tabelinha|"
    r"(?:fica|da|sai|a|por) quanto|faixa de|cabe no|no bolso|reais)\b|r\$"
)
NOT_MONEY = re.compile(
    r"\b(nao (?:quero|preciso|era|perguntei|e)|sem|deixa|esquece)\b.{0,22}\b"
    r"(preco|valor|orcamento|quanto(?: custa)?)|"
    r"\b(preco|valor|orcamento) (?:eu )?(?:ja sei|depois|pra depois)"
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
    clean = NOT_MONEY.sub("", text)
    clean = re.sub(r"\bquanto (?:tempo|dura|demora|leva|preciso esperar)\b", "", clean)
    if re.search(r"\b(paguei|pagou|cobraram)\b", clean) and not re.search(
        r"\b(quanto|preco|valor)\b", clean
    ):
        return False
    if previous and re.search(r"\b(encarec\w*|mais car[oa]|mais barat[oa]|o que varia)\b", clean):
        return True
    if MONEY.search(clean) or re.search(r"\bpor \d", clean):
        return True
    if clean != text or re.search(r"\b(duracao|demora|horas|tempo|fazem|pode ser)\b", text):
        return False
    if previous and re.fullmatch(
        rf"(?:e |pra |para )?(?:o |a |as )?(?:{SERVICE})(?: feminino| masculino)?", text
    ):
        return True
    if re.fullmatch(r"(?:e )?(?:quanto|aquela outra|esse|essa|e esse|fica como)", text):
        return None
    if previous and len(text.split()) <= 6 and not WANT.search(text):
        return None
    return False


def apply_mentions(text, items, source, stamp, price):
    ordered = tuple(items)
    mentions = [(m, key) for m in ITEM.finditer(text) if (key := name(m[1], ordered))]
    focus = None
    exclude = set()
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
        # Questions about availability, price, timing or hypotheticals are not selections.
        if price and re.search(r"\b(sem|tirar|excluir|menos)\b", lead):
            exclude.add(key)
            mode = None
        elif (
            re.search(r"\b(saber|entender|perguntar|consultar|nao desisti)\b", lead)
            or (price and (MONEY.search(lead) or MAY.search(lead)))
            or (BOOK.search(lead) and "nao" in lead)
            or (REMOVE.search(lead) and re.search(rf"\b({WEEK})\b", after))
        ):
            mode = None
        elif re.match(r"^\s+nao(?:$|,| quero)", after) or REMOVE.search(lead):
            mode = "out"
        elif re.search(r"\bso\s+(?:[oa]s? )?$", lead) and not MAY.search(lead) and not price:
            mode = "yes"
        elif PAST.search(lead) and not WANT.search(lead):
            mode = None
        elif (
            MAY.search(lead)
            or re.match(r"^,? (?:ainda nao decidi|talvez$|(?:eu )?vou pensar\b)", after)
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
        if mode == "out":
            items.pop(key, None)
        elif mode:
            if mode == "yes" and re.search(r"\bso\b", lead) and not price:
                items.clear()
            items[key] = Note(
                mode, source, stamp + 14 * DAY, "hipótese" if mode == "maybe" else "declarado"
            )
    if exclude:
        return focus, tuple(k for k in ordered if k not in exclude)
    return focus, tuple(dict.fromkeys(key for _, key in mentions)) or tuple(items)


def project(rows, now):
    rows = [r for r in rows if 0 <= now - r[1] < 14 * DAY][-32:]
    notes = summary(
        [(i, t, re.sub(r"\bpra noite\b", "mais tarde", b, flags=re.I)) for i, t, b in rows], now
    )
    notes.pop("serviço", None)
    items = {}
    priority = None
    price = None
    targets = ()
    booking = False
    for source, stamp, body in rows:
        text = " ".join(normalized(body).split()).strip(" .!?")
        text = text.replace("escova progressiva", "progressiva")
        if CLEAR.search(text) and not text.startswith("mudei de ideia "):
            items.clear()
            priority = price = None
        price = price_signal(text, price)
        booking = bool(
            BOOK.search(text)
            and re.search(r"\b(quero|queria|gostaria|pode|vamos|preciso)\b", text)
            and not re.search(r"\b(nao|sem marcar|talvez|duvida|como|preciso reservar)\b", text)
        )
        focus, mentioned = apply_mentions(text, items, source, stamp, price)
        if focus:
            priority = focus
        if priority not in items:
            priority = None
        targets = (mentioned or targets) if price else ()
        if price:
            if "principal" in text and items:
                targets = (priority or next(iter(items)),)
            elif re.search(r"\bquanto fica com\b", text):
                targets = tuple(dict.fromkeys((*items, *mentioned)))
            elif (
                "so " in text
                and (m := ITEM.search(text.split("so ")[-1]))
                and (target := name(m[1], tuple(items)))
            ):
                targets = (target,)
        if (
            source == rows[-1][0]
            and re.search(r"\b(foto|imagem|referencia)\b", text)
            and re.search(r"\b((?:a|pra) noite|mais tarde|depois|amanha)\b", text)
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
