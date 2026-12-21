"""Transient projection. Only closed vocabulary goes into the prompt. No authorization."""

import re
from dataclasses import dataclass

from rj_studio_ai.conversational_surface import normalized

DAY = 86400
WEEK = r"segunda|terca|quarta|quinta|sexta|sabado|domingo"
SERVICE = (
    r"corte|cortar|progressiva|escova|luzes|mechas|penteado|manicure|pedicure|unhas?|mega hair"
)


@dataclass(frozen=True)
class Note:
    value: str
    source: str
    expires: float
    evidence: str = "declarado"


def summary(rows, now):
    """Oldest first, rows pre-scoped to one chat, participant, profile and publication."""
    notes = {}
    for source, stamp, body in rows:
        if stamp > now or now - stamp >= 14 * DAY:
            continue
        text = " ".join(normalized(body).split()).strip(".,! ")
        notes.pop("pedido", None)  # interpretation for this turn only

        def put(key, value, days=14, evidence="declarado", src=source, at=stamp):
            notes[key] = Note(value, src, at + days * DAY, evidence)

        if re.fullmatch(
            r"(?:obrigad[ao]?,? )?(?:nao quero mais|desisti|deixa pra la|vou pensar)", text
        ):
            notes.clear()
            put("pedido", "encerrar", 1, "hipótese")
            continue
        if re.search(r"\b(?:esqueca|esquece|apague) (?:tudo|o que eu disse)\b", text):
            notes.clear()
            continue

        if re.search(
            r"\b(?:nao|nem|nunca)\b.{0,22}\b(?:marca\w*|agenda\w*|reserva\w*|fechar)\b|"
            r"\b(?:sem (?:marcar|agendar)|ainda nao|deixa em aberto)\s*$",
            text,
        ):
            put("agenda", "não marcar")
        elif re.fullmatch(
            r"(?:agora |sim,? )?(?:pode|quero|gostaria de) (?:marcar|agendar|reservar)"
            r"(?: entao| sim| agora)?",
            text,
        ):
            notes.pop("agenda", None)
            put("pedido", "interesse em marcar, sem confirmação", 1, "hipótese")
        elif re.search(r"\b(?:quanto tempo|demora quanto|quanto dura|duracao)\b", text):
            if not re.search(r"\b(?:custa|fica|preco|valor)\b", text):
                put("pedido", "duração", 1, "hipótese")
        elif re.fullmatch(
            r"(?:e )?(?:quanto (?:custa|fica|sai)|qual (?:o )?(?:valor|preco))\??", text
        ):
            put("pedido", "preço", 1, "hipótese")
        elif re.fullmatch(
            r"(?:eu )?(?:achei|ta|esta|ficou) (?:muito |bem )?(?:car[oa]|salgado)", text
        ):
            put("pedido", "objeção de preço", 1, "hipótese")

        days = re.findall(rf"\b({WEEK})\b", text)
        if days:
            notes.pop("dia", None)
            if len(days) == 1 and not re.search(r"\b(?:ou|talvez|se|acho|antes|depois)\b|\?", text):
                day = days[0]
                if re.search(
                    rf"(?:menos|exceto|nao (?:quero|posso|consigo|da)(?: no| na)?) {day}\b|"
                    rf"\b{day} nao\b",
                    text,
                ):
                    put("dia", day + " recusado", 2)
                elif not re.search(r"\b(?:nao|nem|nunca)\b", text) and (
                    re.fullmatch(
                        day + r"(?:-feira)?\*?(?: (?:de|a|pela) (?:manha|tarde|noite))?", text
                    )
                    or re.search(r"\b(?:prefiro|quero|consigo|melhor|pra|para|na|no)\b", text)
                ):
                    put("dia", day + " preferido", 2)
        if re.search(
            r"\b(?:nao quero(?: mais)?(?: fazer)?|desisti d[aeo]|esquece|sem) (?:a |o |as )?("
            + SERVICE
            + r")\b",
            text,
        ):
            notes.pop("serviço", None)
        request = re.search(
            r"\b(?:quero|queria|preciso|decidi|vou) (?:fazer |de |um |uma )?(" + SERVICE + r")\b",
            text,
        )
        if request and not re.search(r"\b(?:se|talvez|ou|acho)\b", text):
            choices = list(re.finditer(request.re, text))
            last = choices[-1]
            if not re.search(
                r"\b(?:nao|nem|nunca)(?: mais)?\s*$", text[: last.start()]
            ) and not re.search(r"\b(?:" + SERVICE + r")\b", text[last.end() :]):
                put("serviço", "corte" if last[1] == "cortar" else last[1])
        if re.search(r"\b(?:foto|imagem|referencia|print)s?\b", text):
            if re.search(
                r"\b(?:nao (?:vou |quero |posso |curto |aceito |consigo )?(?:mand|envi|tenho)"
                r"|sem (?:a |uma )?(?:foto|imagem)|vergonha de (?:mand|envi)|prefiro evitar)",
                text,
            ):
                put("foto", "não pedir")
            elif re.search(r"\b(?:enviei|mandei|ja foi)\b", text):
                put("foto", "envio relatado, mídia indisponível")
            elif re.search(r"\b(?:depois|mais tarde|amanha|quando|mando|envio|vou mandar)\b", text):
                put("foto", "adiada, não cobrar")
        if re.search(r"\b(?:nao tenho (?:mais )?medo|perdi o medo|nao estou com medo)\b", text):
            notes.pop("receio", None)
        elif re.search(
            r"\b(?:tenho medo|to com medo|meu trauma|tenho receio|com receio|sempre tiram mais)\b",
            text,
        ):
            put("receio", "relatado")
        if re.search(
            r"\b(?:(?:sem|nao quero) (?:perder|tirar) (?:o )?comprimento|deixando crescer)\b", text
        ):
            put("objetivo", "preservar comprimento")
        elif re.search(r"\b(?:mudei de ideia|quero curto|quero tirar|pode cortar)\b", text):
            notes.pop("objetivo", None)
        chem = re.search(
            r"\b(?:usei|apliquei|fiz|passei|tenho) (?:uma? )?"
            r"(hene|tinta|tonalizante|progressiva|luzes|mechas|descoloracao)\b",
            text,
        )
        if chem and not re.search(r"\b(?:nao|nunca|nem)\b", text[: chem.start()]):
            put("química relatada", chem[1])
        elif re.search(r"\b(?:virgem|sem quimica|nunca fiz|nao usei|me enganei)\b", text):
            notes.pop("química relatada", None)
    return {k: v for k, v in notes.items() if now < v.expires}


def recall(db, cid, revision, now):
    # One immutable local participant and one publication per scope. No lookup by name.
    rows = db.execute(
        """select t.id,o.at,t.body from turns t join origins o on o.tid=t.id
        where t.chat=? and o.revision=? and o.profile='V5' and o.at>?
        order by t.rowid desc limit 32""",
        (cid, revision, now - 14 * DAY),
    ).fetchall()
    return summary(reversed(rows), now)


def render(notes):
    return {k + ("?" if n.evidence == "hipótese" else ""): n.value for k, n in notes.items()}
