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
    if ";" in statement and ":" in statement:
        service, cells = statement.split(":", 1)
        parts = []
        for cell in cells.rstrip(".").split(";"):
            label, comma, amount = cell.strip().partition(",")
            if not comma or not amount.strip().lower().startswith("r$"):
                return ()
            parts.append(f"{service} {label.removeprefix('cabelo ')}: {amount.strip()}.")
        statement = " ".join(parts)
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
    # Arithmetic is independent from prompt selection. Only a joint request
    # with unambiguous labels can authorize a total. Do not infer a category.
    turns = [normalized(message)] + [
        normalized(turn.body) for turn in reversed(history) if turn.role == "customer"
    ]
    names = [_terms(f.statement.split(":")[0].split(" custa")[0]) for f in prices]
    pending = set()
    for turn in turns:
        if _ALTERNATIVE.search(turn) or re.search(
            r"\d+\s*x\b|\b(?:duas|dois|tres|quatro|[2-9])\s+(?!junt[oa]s?\b)\w+", turn
        ):
            return None
        hits = [i for i, terms in enumerate(names) if terms & _terms(turn)]
        if hits:
            # Prefer a more specific service name over a strict subset.
            hits = [
                i
                for i in hits
                if not any(names[i] < names[j] and names[j] <= _terms(turn) for j in hits)
            ]
            if len(hits) == 1 and not any(len(_items(prices[i].statement)) > 1 for i in hits):
                return None
            if len(hits) == 1:
                # Clarifications may specify one of the jointly requested variants.
                pending.update(hits)
                continue
            if not pending.issubset(hits) or not 2 <= len(hits) <= 4:
                return None
            prices = [prices[i] for i in hits]
            break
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
        labels = [_terms(i.label) for i in options]
        common = set.intersection(*labels)
        variants = [keys - common for keys in labels]
        matches = []
        for prior in turns:
            if _ALTERNATIVE.search(prior):
                return None
            keys = _terms(prior)
            found = [v for v in variants if v and v <= keys]
            matches = [
                i
                for i, v in zip(options, variants, strict=True)
                if v in found and not any(v < other for other in found)
            ]
            if matches:
                break
        if len(matches) != 1:
            return None
        chosen.append(matches[0])
    if len({normalized(i.label) for i in chosen}) != len(chosen):
        return None
    quote = CombinedQuote(tuple(chosen))
    return quote if len(quote.text()) <= 600 else None
