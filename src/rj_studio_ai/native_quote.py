"""Arithmetic for explicit combinations of published BRL prices, never a booking."""

import re
from dataclasses import dataclass
from decimal import Decimal

from rj_studio_ai.conversational_surface import normalized
from rj_studio_ai.salon_knowledge import (
    SalonKnowledgeCategory,
    SalonKnowledgeStatus,
    _terms,
)

# Only complete, independently priced items. Do not detach a per-unit price,
# payment plan, length table or package condition from its original wording.
_CELL = re.compile(
    r"(?P<label>[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ -]{1,89}?)(?::| custam?)\s*"
    r"(?P<floor>a partir de\s+)?R\$\s*(?P<amount>\d{1,6},\d{2})\.?",
    re.IGNORECASE,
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


def service_terms(text):
    """Vocabulary for matching published labels only, never customer intent."""
    text = normalized(text)
    keys = _terms(text)
    if re.search(r"\bpint(?:ar|ura) (?:so )?(?:a )?raiz\b", text):
        keys.add("coloracao")
    if re.search(r"\b(?:o pe|os pes|fazer pe|do pe|dos pes|pe e mao|mao e pe)\b", text):
        keys.add("pedicure")
    return keys


@dataclass(frozen=True)
class RangeQuote:
    bounds: tuple[Decimal, Decimal]
    labels: tuple[str, ...]

    def text(self):
        return (
            "Serviços: "
            + ", ".join(self.labels)
            + ". Faixa total conforme o comprimento: "
            + _brl(self.bounds[0], False)
            + " a "
            + _brl(self.bounds[1], False)
            + ". Sem comprimento definido, não escolha um valor único."
        )


def greeting_only(message):
    return bool(
        re.fullmatch(
            r"(?:(?:oi+|ola+|bom dia+(?: [a-z]{2,12})?|boa (?:tarde|noite)"
            r"|tudo (?:bem|bom|certo)|e voce|ta bem)"
            r"[\s!?.,]*)+",
            normalized(message).strip(),
        )
    )


def root_question(history, message):
    """Resolve only explicit customer evidence, never a prior assistant's guess."""
    turn = normalized(message)
    if greeting_only(turn):
        return False
    previous = [normalized(t.body) for t in reversed(history) if t.role == "customer"]
    if re.fullmatch(r"(?:da |de )?progressiva[.!? ]*", turn) and previous and "raiz" in previous[0]:
        return True
    if "raiz" not in turn and re.search(
        r"\b(?:quanto|preco|valor|qto|ambos|os dois|juntos)\b", turn
    ):
        if re.search(r"\b(?:pe|pedicure|corte|manicure|escova|mechas|luzes)\b", turn):
            return False
        for prior in previous:
            if greeting_only(prior):
                break
            if "raiz" in prior:
                turn = prior + " " + turn
                break
            if not re.search(r"\b(?:quanto|preco|valor|qto)\b", prior):
                break
    if "raiz" not in turn:
        return False
    if re.search(r"\b(?:pint\w*|tint\w*|color\w*)\b", turn):
        return False
    if "progressiva" in turn:
        return True
    return not (previous and re.search(r"\b(?:coloracao|tinta|pintar)\b", previous[0]))


def combined_quote(facts, history, message):
    """Customer turns select labels. Only current, approved price rows supply money."""
    if greeting_only(message) or root_question(history, message):
        return None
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
    for index, fact in enumerate(prices):
        # A grouped publication may contain independent services after the first cell.
        if ";" not in fact.statement:
            for item in _items(fact.statement):
                names[index].update(_terms(item.label))
    pending = set()
    for turn in turns:
        if (
            greeting_only(turn)
            or _ALTERNATIVE.search(turn)
            or re.search(r"\d+\s*x\b|\b(?:duas|dois|tres|quatro|[2-9])\s+(?!junt[oa]s?\b)\w+", turn)
        ):
            return None
        hits = [i for i, terms in enumerate(names) if terms & service_terms(turn)]
        if hits:
            # Prefer a more specific service name over a strict subset.
            hits = [
                i
                for i in hits
                if not any(names[i] < names[j] and names[j] <= service_terms(turn) for j in hits)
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
    ranges = []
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
            keys = service_terms(prior)
            found = [v for v in variants if v and v <= keys]
            matches = [
                i
                for i, v in zip(options, variants, strict=True)
                if v in found and not any(v < other for other in found)
            ]
            if not matches and "raiz" in keys and "coloracao" in set.union(*labels):
                matches = [i for i, label in zip(options, labels, strict=True) if "raiz" in label]
            if matches:
                break
        if (
            not matches
            and ";" in fact.statement
            and all(not i.minimum and not i.condition for i in options)
            and {"curto", "longo"} <= set.union(*labels)
        ):
            amounts = [i.amount for i in options]
            ranges.append((fact.statement.split(":")[0], min(amounts), max(amounts)))
            continue
        if len(matches) != 1:
            return None
        chosen.append(matches[0])
    if len({normalized(i.label) for i in chosen}) != len(chosen):
        return None
    if ranges:
        if len(ranges) != 1 or not chosen or any(i.minimum or i.condition for i in chosen):
            return None
        label, low, high = ranges[0]
        fixed = sum(i.amount for i in chosen)
        return RangeQuote((fixed + low, fixed + high), tuple([i.label for i in chosen] + [label]))
    quote = CombinedQuote(tuple(chosen))
    return quote if len(quote.text()) <= 600 else None
