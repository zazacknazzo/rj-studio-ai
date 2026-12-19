"""Arithmetic for explicit combinations of published BRL prices, never a booking."""

import re
from dataclasses import dataclass
from decimal import Decimal

from rj_studio_ai.conversational_surface import normalized
from rj_studio_ai.salon_knowledge import SalonKnowledgeCategory, SalonKnowledgeStatus, _terms

# Only complete, independently priced items. Do not detach a per-unit price,
# payment plan, length table or package condition from its original wording.
_CELL = re.compile(
    r"(?P<label>[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ -]{1,89}?)(?::| custam?)\s*"
    r"(?P<floor>a partir de\s+)?R\$\s*(?P<amount>\d{1,6},\d{2})\.?",
    re.I,
)
_ALTERNATIVE = re.compile(r"\b(?:nao|sem|ou|exceto|so|apenas|desisti|trocar|menos|tirar)\b")


@dataclass(frozen=True)
class Item:
    label: str
    amount: Decimal
    minimum: bool
    condition: str = ""


def _items(statement):
    price, separator, condition = statement.partition(". O valor varia ")
    if separator and (price.count("R$") != 1 or re.search(r"[\d$%]", condition)):
        return ()
    result = []
    for cell in re.split(r"(?<=\.)\s+", price):
        match = _CELL.fullmatch(cell)
        if not match:
            return ()
        amount = Decimal(match["amount"].replace(",", "."))
        if amount <= 0:
            return ()
        result.append(
            Item(
                match["label"],
                amount,
                bool(match["floor"]),
                ("O valor varia " + condition) if separator else "",
            )
        )
    return tuple(result)


def _brl(amount, minimum):
    return ("a partir de " if minimum else "") + "R$ " + format(amount, ".2f").replace(".", ",")


@dataclass(frozen=True)
class CombinedQuote:
    items: tuple[Item, ...]

    @property
    def total(self):
        return sum(item.amount for item in self.items)

    @property
    def minimum(self):
        return any(item.minimum for item in self.items)

    def text(self):
        parts = [
            i.label + (" " if i.minimum else " por ") + _brl(i.amount, i.minimum) + "."
            for i in self.items
        ]
        return " ".join(
            [
                *parts,
                "Total " + _brl(self.total, self.minimum) + ".",
                *(item.condition for item in self.items if item.condition),
            ]
        )


def _distinct(groups):
    return [
        group - set().union(*(other for j, other in enumerate(groups) if j != i))
        for i, group in enumerate(groups)
    ]


def combined_quote(facts, history, message):
    """Customer turns select labels. Only current, approved price rows supply money."""
    prices = [
        f
        for f in facts
        if f.status is SalonKnowledgeStatus.APPROVED
        and f.category is SalonKnowledgeCategory.PRICE
        and not f.requires_human_consultation
        and not f.mandatory_policy_ids
    ]
    if not 2 <= len(prices) <= 4:
        return None
    turns = [normalized(message)] + [
        normalized(turn.body) for turn in reversed(history) if turn.role == "customer"
    ]
    unique = _distinct([_terms(f.topic) for f in prices])
    # Require one joint request. A later change or a separate single-service
    # question must not silently accumulate old purchases.
    for turn in turns:
        if _ALTERNATIVE.search(turn) or re.search(
            r"\d+\s*x\b|\b(?:duas|dois|tres|quatro|[2-9])\s+(?!junt[oa]s?\b)\w+", turn
        ):
            return None
        hits = [bool(_terms(turn) & tag) for tag in unique]
        if all(hits):
            break
        if any(hits):
            return None
    else:
        return None
    chosen = []
    for fact in prices:
        options = _items(fact.statement)
        if not options:
            return None
        if len(options) == 1:
            chosen.append(options[0])
            continue
        # A short customer answer may disambiguate a table, but an assistant
        # suggestion or a value echoed in history never selects an option.
        distinct = _distinct([_terms(i.label) for i in options])
        for prior in turns:
            if _ALTERNATIVE.search(prior):
                return None
            matches = [i for i, keys in zip(options, distinct, strict=True) if _terms(prior) & keys]
            if matches:
                break
        if len(matches) != 1:
            return None
        chosen.append(matches[0])
    if len({normalized(i.label) for i in chosen}) != len(chosen):
        return None
    quote = CombinedQuote(tuple(chosen))
    return quote if len(quote.text()) <= 600 else None
