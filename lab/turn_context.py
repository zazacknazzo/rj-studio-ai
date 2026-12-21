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

        # Rejecting a particular date doesn't veto all booking.
        reservation = r"(?:marcar|agendar|reservar)"
        if re.search(rf"\bnao (?:quero |pode )?{reservation} (?:n[oa] |pra )?(?:{WEEK})\b", text):
            pass
        elif re.search(
            r"\b(?:nao|nem|nunca) (?:quero |posso |pode |vou |vamos |precisa )?"
            r"(?:mais )?(?:marc(?:ar|a)|agend(?:ar|a)|reserv(?:ar|a)|fechar)\b|"
            r"\b(?:sem (?:marcar|agendar)|deixa em aberto)\s*$",
            text,
        ):
            put("agenda", "não marcar")
        elif re.fullmatch(
            rf"(?:agora |sim,? )?(?:pode|quero|gostaria de) {reservation}"
            rf"(?: entao| sim| agora| (?:na |no |pra )?(?:{WEEK}))?",
            text,
        ):
            notes.pop("agenda", None)
            put("pedido", "interesse em marcar, sem confirmação", 1, "hipótese")
        elif re.search(r"\b(?:quanto tempo|demora quanto|quanto dura|duracao)\b", text):
            if not re.search(r"\b(?:custa|fica|preco|valor)\b", text):
                put("pedido", "duração", 1, "hipótese")
        elif re.search(
            r"(?:^|\bsaber )(?:e )?(?:quanto (?:custa|fica|sai|ta)|"
            r"qual (?:o )?(?:valor|preco))\b",
            text,
        ) and not re.search(r"\b(?:tempo|dura|demora|hora)\b", text):
            put("pedido", "preço", 1, "hipótese")
        elif re.fullmatch(
            r"(?:eu )?(?:achei|ta|esta|ficou) (?:muito |bem )?(?:car[oa]|salgado)", text
        ):
            put("pedido", "objeção de preço", 1, "hipótese")

        days = re.findall(rf"\b({WEEK})\b", text)
        if days:
            notes.pop("dia", None)
            if len(days) == 1 and re.search(
                rf"\b(?:na|no) {days[0]} nao (?:pode ser|consigo) (?:antes|depois)", text
            ):
                put("dia", days[0] + " preferido", 2)
            elif len(days) == 1 and not re.search(
                r"\b(?:ou|talvez|se|acho|antes|depois)\b|\?", text
            ):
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
        rejected = (
            rf"\b(?:nao (?:quero|vou|preciso)|desisti d[aeo]|esquece|sem) "
            rf"(?:mais )?(?:fazer )?(?:a |o |as |um |uma )?({SERVICE})\b|\b({SERVICE}) nao\b"
        )
        if re.search(rejected, text):
            notes.pop("serviço", None)
        positive = re.sub(rejected, " ", text)
        targets = list(
            re.finditer(
                rf"\b(?:quero|queria|preciso|decidi|vou|so) (?:fazer |de |um |uma )?({SERVICE})\b",
                positive,
            )
        )
        if targets and not re.search(r"\b(?:se|talvez|ou|acho|nem|nunca)\b", positive):
            last = targets[-1]
            if not re.search(rf"\b(?:{SERVICE})\b", positive[last.end() :]) and not re.search(
                r"\bnao(?: mais)?\s*$", positive[: last.start()]
            ):
                put("serviço", "corte" if last[1] == "cortar" else last[1])
        if re.search(r"\b(?:foto|imagem|referencia|print)s?\b", text):
            if re.search(
                r"\b(?:nao (?:vou |quero |posso |curto |aceito |consigo )?(?:mand|envi|tenho)"
                r"|sem (?:a |uma )?(?:foto|imagem)|vergonha (?:ate )?de (?:mand|envi)"
                r"|prefiro evitar)",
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
        for clause in re.split(r"[,;.!\n]|\b(?:mas|lembrei que|na verdade)\b", normalized(body)):
            if re.search(
                r"\b(?:nao fiz quimica|me confundi|nao descolori|virgem|sem quimica|"
                r"nunca fiz|nao usei|me enganei)\b",
                clause,
            ):
                notes.pop("química relatada", None)
                continue
            chem = re.search(
                r"\b(?:usei|apliquei|fiz|passei|tenho) (?:uma? )?"
                r"(hene|tinta|tonalizante|progressiva|luzes|mechas|descoloracao)\b",
                clause,
            )
            if re.search(r"\bdescolori\b", clause) and not re.search(r"\b(?:nao|nunca)\b", clause):
                put("química relatada", "descoloracao")
            elif chem and not re.search(r"\b(?:nao|nunca|nem)\b", clause[: chem.start()]):
                put("química relatada", chem[1])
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
