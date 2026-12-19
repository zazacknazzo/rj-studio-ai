"""Select model-proposed boundaries only. No punctuation splitter, timer or I/O."""

import re

from rj_studio_ai.commercial import CommercialDecision, commercial_violation
from rj_studio_ai.conversational_surface import normalized
from rj_studio_ai.native_quote import combined_quote

MAX_WAIT = 7.0
_OPEN = re.compile(
    r"^(?:oi+|ola+|bom dia|boa (?:tarde|noite)|(?:eu )?(?:queria|preciso|gostaria|quero)"
    r"(?: de)?(?: saber| ver| perguntar)?|(?:segund|terc|quart|quint|sext)a|sabado|domingo)"
    r"[!. ,]*$|(?:^|\s)(?:e|ou|com|pra|para|de|se|mas|que|quanto|sobre|uma?|o|a)$|[,…:]$|\.\.\.$"
)
_CONTROL = re.compile(r"\b(?:pare|parar|cancelar|atendente|humano|humana|urgente|emergencia)\b")


def quiet_seconds(body):
    """Only influences the queue after ingress controls. No intent or action authority."""
    value = normalized(body.strip())
    if _CONTROL.search(value):
        return 0.0
    if _OPEN.search(value):
        return 4.5
    if value.endswith(("?", "*")) or re.match(r"^(?:qual|como|onde|quanto|quando)\b", value):
        return 1.0
    return 1.15


def pause_seconds(*, elapsed: float, urgent: bool) -> float:
    """Remaining time before the next capture, including lag already experienced."""
    return max(0.0, (0.5 if urgent else 0.95) - max(0.0, elapsed - 1.2))


_DEPENDENT = re.compile(
    r"^(?:mas|porem|apenas|exceto|desde que|se |sob |sujeit[oa]|depend|mediante|salvo|"
    r"inclui|nao inclui|o valor|a condicao|conforme|sem |com |ate |ou |e |alem de|mais |"
    r"ressalva|observacao|obs\b|valid[oa]|so |\d|[,.:;/%])"
)
_GREETING = re.compile(
    r"^(?:oi+|ola+|bom dia|boa tarde|boa noite|tudo bem|obrigad[oa]|claro|ok)\W*$"
)
_ATOMIC = re.compile(r"https?://|www\.|\b(?:rua|avenida|alameda|travessa|cep|rodovia|praca)\b|@")
_PRICE = re.compile(r"r\$|\breais\b|\d|%|\b(?:custa|valor|preco|avaliacao|depende|condicao)\b")


def _independent(parts):
    seen = set()
    for i, part in enumerate(parts):
        text = normalized(part)
        key = " ".join(re.findall(r"\w+", text))
        if (
            key in seen
            or len(key.split()) < 2
            or _GREETING.fullmatch(text)
            or _ATOMIC.search(text)
            or _OPEN.search(text)
            or (i and _DEPENDENT.search(text))
            or (i < len(parts) - 1 and ("?" in text or text.endswith(("-", "/", "$", "("))))
        ):
            return False
        seen.add(key)
    # Never infer which of several clauses qualifies a critical value. Only allow
    # a complete quote followed by a separate, non-numeric next-step question.
    if any(_PRICE.search(normalized(p)) for p in parts):
        return (
            len(parts) == 2 and not _PRICE.search(normalized(parts[1])) and parts[1].endswith("?")
        )
    return len(parts) == 2 or (sum(len(p) for p in parts) >= 100 and parts[-1].endswith("?"))


def validated_bubbles(decision, *, context, message):
    """Call only after finalization. Empty means no send. Unsafe boundaries collapse."""
    if decision.handoff or getattr(decision, "silent", False):
        return ()
    single = (decision.reply_text,)
    if not isinstance(decision, CommercialDecision) or not context.commercial:
        return single
    parts = decision.segments
    if (
        type(context.segment_limit) is not int
        or not 2 <= len(parts) <= context.segment_limit <= 3
        or " ".join(parts) != decision.reply_text
        or not _independent(parts)
    ):
        return single
    facts = {f.id: f for f in context.knowledge if f.status == "approved"}
    quote = combined_quote(facts.values(), context.history, message)
    for i, part in enumerate(parts):
        for text in {part, " ".join(parts[: i + 1])}:
            piece = decision.model_copy(update={"reply_text": text})
            if commercial_violation(piece, facts, quote, message):
                return single
    return parts
