"""Recognize equivalent simple price sentences; never generate customer wording.

This is a closed grammar, not a general semantic validator. Both the approved
single table cell and the proposed sentence must parse to the same service,
hair-length qualifier and integer cent amount. Anything outside that language
retains the complete approved statement, including all commercial conditions.
"""

import re
from dataclasses import dataclass

from rj_studio_ai.conversational_surface import normalized
from rj_studio_ai.salon_knowledge import SalonKnowledgeCategory, SalonKnowledgeStatus

_SERVICE = r"[a-z][a-z -]{0,99}?"
_LENGTH = r"curto a medio|longo a extra longo|extra longo|curto|medio|longo"
_AMOUNT = r"(?:0|[1-9][0-9]{0,5})(?:,[0-9]{2})?"
_SOURCE = re.compile(
    rf"(?P<service>{_SERVICE}): (?:cabelo )?(?P<length>{_LENGTH}), "
    rf"r\$ *(?P<amount>{_AMOUNT})\.?"
)

# These recognize syntax only. Customer output is always the original proposal
# or the approved source; no template chooses its wording. Each production has
# one price predicate, one exact service and one explicit hair-length qualifier.
_PRICE_SENTENCES = tuple(
    re.compile(pattern)
    for pattern in (
        rf"para (?:o )?cabelo (?P<length>{_LENGTH}),? (?:o )?(?:valor|preco) "
        rf"(?:da|do|de) (?P<service>{_SERVICE}) (?:e|fica em) r\$ *(?P<amount>{_AMOUNT})\.?",
        rf"(?:a |o )?(?P<service>{_SERVICE}) para (?:o )?cabelo (?P<length>{_LENGTH}) "
        rf"(?:custa|fica em|tem (?:o )?(?:valor|preco) de) r\$ *(?P<amount>{_AMOUNT})\.?",
        rf"(?:o )?(?:valor|preco) (?:da|do|de) (?P<service>{_SERVICE}) "
        rf"para (?:o )?cabelo (?P<length>{_LENGTH}) (?:e|fica em) "
        rf"r\$ *(?P<amount>{_AMOUNT})\.?",
    )
)


@dataclass(frozen=True, slots=True)
class SimplePriceClaim:
    service: str
    hair_length: str
    cents: int


def _text(text):
    # No controls, line breaks, markup, invisible directionality, extra sentence
    # punctuation or Unicode compatibility substitutions enter this grammar.
    if not isinstance(text, str) or not re.fullmatch(r"[A-Za-zÀ-ÿ0-9 ,.$:\-]+", text):
        return None
    return re.sub(r" +", " ", normalized(text)).strip()


def _claim(match):
    amount = match["amount"].split(",")
    return SimplePriceClaim(
        service=match["service"].strip(),
        hair_length=match["length"],
        cents=int(amount[0]) * 100 + (int(amount[1]) if len(amount) == 2 else 0),
    )


def render_price_wording(fact, wording):
    """Return model wording only after bounded semantic equality, else literal.

    Approval and mandatory policies still belong to the shared finalizer. This seam
    adds no approval, changes no claim evidence and grants no operational action.
    """
    if (
        fact.category is not SalonKnowledgeCategory.PRICE
        or fact.status is not SalonKnowledgeStatus.APPROVED
        or fact.requires_human_consultation
        or fact.mandatory_policy_ids
    ):
        return fact.statement
    source, candidate = _text(fact.statement), _text(wording)
    if source is None or candidate is None:
        return fact.statement
    approved = _SOURCE.fullmatch(source)
    if approved is None:
        return fact.statement
    original_claim = _claim(approved)
    for grammar in _PRICE_SENTENCES:
        parsed = grammar.fullmatch(candidate)
        if parsed is not None and _claim(parsed) == original_claim:
            return wording
    return fact.statement


_FIXED_SOURCE = re.compile(rf"(?P<service>{_SERVICE}): r\$ *(?P<amount>{_AMOUNT})\.?")
_FIXED_SENTENCES = tuple(
    re.compile(pattern)
    for pattern in (
        rf"(?:a |o )?(?P<service>{_SERVICE}) (?:custa|fica em) r\$ *(?P<amount>{_AMOUNT})\.?",
        rf"(?:o )?(?:valor|preco) (?:de|da|do) (?P<service>{_SERVICE}) "
        rf"(?:e|fica em) r\$ *(?P<amount>{_AMOUNT})\.?",
    )
)


def render_conversational_price(fact, wording):
    """A single faithful price sentence, or None when qualification is needed.

    The model owns normal wording. The small trusted fallback only realizes a
    single approved predicate, retaining its original conditions verbatim. It
    cannot pick one cell from an unresolved table or invent a price interval.
    Legacy literal rendering remains a separate, explicitly selected preference.
    """
    if (
        fact.category is not SalonKnowledgeCategory.PRICE
        or fact.status is not SalonKnowledgeStatus.APPROVED
    ):
        return None
    statement = fact.statement
    if statement.count("R$") > 1 or ";" in statement:
        return None
    if ":" not in statement:
        return statement
    if statement.count("R$") != 1:
        return None
    source = _text(statement)
    length_claim = _SOURCE.fullmatch(source) if source else None
    if length_claim is not None:
        proposed = render_price_wording(fact, wording)
        if proposed != statement:
            return proposed
        service, cell = statement.split(":", 1)
        qualifier, amount = cell.strip().split(",", 1)
        qualifier = qualifier.removeprefix("cabelo ")
        return f"Para cabelo {qualifier}, o valor de {service} é {amount.strip()}"
    fixed = _FIXED_SOURCE.fullmatch(source) if source else None
    candidate = _text(wording)
    if fixed is not None and candidate is not None and not fact.mandatory_policy_ids:
        for grammar in _FIXED_SENTENCES:
            proposed = grammar.fullmatch(candidate)
            if proposed is not None and (
                proposed["service"],
                _claim_amount(proposed["amount"]),
            ) == (fixed["service"], _claim_amount(fixed["amount"])):
                return wording
    prefix, predicate = statement.split(":", 1)
    predicate = predicate.strip()
    if (
        re.fullmatch(_SERVICE, normalized(prefix))
        and ":" not in predicate
        and re.match(r"(?:a partir de )?R\$\s*\d+,\d{2}(?:[ .]|$)", predicate)
    ):
        return f"O valor de {prefix} é {predicate}"
    return None


def _claim_amount(amount):
    units, _, cents = amount.partition(",")
    return int(units) * 100 + (int(cents) if cents else 0)


def price_needs_length(statement):
    text = normalized(statement)
    return bool(re.search(rf":\s*(?:cabelo )?(?:{_LENGTH}),\s*r\$", text))


def select_price_variant(fact, query):
    """Select one exact unqualified approved clause, never infer an interval.

    Unsupported conditions remain attached to the original fact and are not
    narrowed. The caller can qualify the Customer instead of displaying a table.
    """
    if fact.category is not SalonKnowledgeCategory.PRICE or fact.statement.count("R$") < 2:
        return fact
    text = normalized(query)
    if re.search(r"\b(?:nao|ou|entre)\b", text):
        return fact
    clauses = re.split(r"(?<=\.)\s+", fact.statement.strip())
    if len(clauses) > 1 and all(_FIXED_SOURCE.fullmatch(_text(c) or "") for c in clauses):
        matches = [
            c
            for c in clauses
            if re.search(r"\b" + re.escape(normalized(c.split(":", 1)[0])) + r"\b", text)
        ]
        return fact.model_copy(update={"statement": matches[0]}) if len(matches) == 1 else fact
    if ":" not in fact.statement or ";" not in fact.statement:
        return fact
    prefix, table = fact.statement.split(":", 1)
    cells = [cell.strip() for cell in table.split(";")]
    pattern = re.compile(r"(?P<label>[A-Za-zÀ-ÿ -]+),\s*(?P<price>R\$\s*\d+,\d{2})\.?")
    parsed = [pattern.fullmatch(cell) for cell in cells]
    if not all(parsed):
        return fact
    matches = [
        m for m in parsed if re.search(r"\b" + re.escape(normalized(m["label"])) + r"\b", text)
    ]
    if len(matches) != 1:
        return fact
    chosen = matches[0]
    return fact.model_copy(update={"statement": f"{prefix} {chosen['label']}: {chosen['price']}."})
