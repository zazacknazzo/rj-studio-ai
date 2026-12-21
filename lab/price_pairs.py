"""Veto only explicit swaps of fixed BRL values in a single approved table."""

import re

from rj_studio_ai.conversational_surface import normalized
from rj_studio_ai.native_factual_guard import _amount, _mentions

_ROW = re.compile(
    r"(?:([a-z][a-z -]{0,60}):\s*)?([a-z][a-z -]{0,70}?)\s*[:,]\s*"
    r"r\$\s*(\d+(?:\.\d{3})*(?:,\d{2})?)"
)
_SPLIT = re.compile(r";|\.(?!\d)")
_HEAD = re.compile(r"^(?:se (?:o (?:seu )?cabelo )?for |para |pra |no |na |em )?(?:o |a )?")
_LINK = re.compile(r"\s+(?:fica(?: em| por)?|custa|sai por|e|por)$")


def _table(statement):
    rows = []
    service = ""
    for part in _SPLIT.split(normalized(statement).strip().rstrip(".")):
        match = _ROW.fullmatch(part.strip())
        if not match or (rows and match[1]):
            return None
        service = match[1] or service
        rows.append((match[2].removeprefix("cabelo "), _amount(match[3])))
    if len(rows) < 2 or len(dict(rows)) != len(rows):
        return None
    # A shared noun such as "corte" can be omitted in an elliptical answer.
    if not service:
        first = rows[0][0].split()[0]
        if all(label.startswith(first + " ") for label, _ in rows):
            service = first
            rows = [(label.removeprefix(first + " "), value) for label, value in rows]
    return service, dict(rows)


def _option(phrase, service):
    phrase = _HEAD.sub("", phrase)
    if service:
        phrase = phrase.removeprefix(service + " ")
        phrase = _HEAD.sub("", phrase)
        phrase = phrase.removesuffix(" a " + service).removesuffix(" o " + service)
    return phrase.removeprefix("cabelo ")


def mismatch(text, context):
    """Abstain on ambiguity. The normal amount, minimum and total guards still run."""
    tables = [
        table
        for fact in context.knowledge
        if fact.category == "price"
        and fact.status == "approved"
        and (table := _table(fact.statement))
    ]
    if not tables:
        return False
    for clause in _SPLIT.split(normalized(text)):
        amounts = list(_mentions(clause))
        if len(amounts) != 1:
            continue
        match, currency, value = amounts[0]
        if currency != "brl" or value is None:
            continue
        left = " ".join(re.sub(r"[:,]", " ", clause[: match.start()]).split())
        right = clause[match.end() :].strip(" ,!")
        if match["implicit"] and right in {"real", "reais"}:
            right = ""
        if right and left not in {"", "fica", "fica em", "custa", "sai por"}:
            continue
        phrase = right if right else _LINK.sub("", left)
        candidates = []
        for service, options in tables:
            key = _option(phrase, service)
            if key in options:
                candidates.append(value in options.values() and value != options[key])
        if candidates == [True]:
            return True
    return False


def suppress_denied_echo(text, body):
    """De-identify a *denied* counteroffer only. All remaining prose goes to grounding."""
    # A number from the customer can never become an approved price.
    proposals = re.findall(r"(?<![\d.,])\d+(?:,\d{2})?(?![\d,]|\.\d)", body)
    if len(proposals) != 1 or not re.search(
        r"\b(gastar|faz por|fazer por|meu limite)\b", normalized(body)
    ):
        return text
    match = re.search(
        r"\bnão (?:consigo confirmar por|tenho confirmação de ajuste para|"
        r"tenho confirmação de que conseguimos fazer por) "
        r"(R\$\s*\d+(?:,\d{2})?)[.!]?$",
        text,
        re.I,
    )
    if not match or _amount(match[1][2:].strip()) != _amount(proposals[0]):
        return text
    return text[: match.start(1)] + "esse valor que você sugeriu" + text[match.end(1) :]
