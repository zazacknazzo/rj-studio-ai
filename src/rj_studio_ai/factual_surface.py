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
