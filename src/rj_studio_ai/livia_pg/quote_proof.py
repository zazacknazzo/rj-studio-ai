"""Integer arithmetic for proposed baskets, never evidence of customer intent."""

import re
from collections import Counter

from .catalog import Price

_BRL = re.compile(r"R\$\s*", re.I)
_NUMBER = re.compile(
    r"(?<!\w)([0-9]{1,3}(?:\.[0-9]{3}){1,4}|[0-9]{1,14})(?:,([0-9]{2}))?(?!\w|[.,][0-9])"
)


def _cents(match):
    return 100 * int(match[1].replace(".", "")) + int(match[2] or 0)


def _index(sources):
    """Resolve only unambiguous published IDs, including cross-service variant IDs."""
    lookup = {}
    for key, item in sources.items():
        if not key.startswith("service:") or not isinstance(item, dict):
            continue
        service = key.removeprefix("service:")
        if (
            item.get("id") != service
            or item.get("availability") != "available"
            or item.get("status", "active") != "active"
        ):
            continue
        try:
            price = Price.model_validate(item.get("price"))
        except ValueError:
            continue
        if price.kind in {"fixed", "minimum"}:
            options = [(service, price.cents, price.kind == "minimum")]
        elif price.kind == "variant":
            options = [(v.id, v.cents, False) for v in price.variants]
            options.append((service, min(v.cents for v in price.variants), True))
        else:
            continue
        for code, cents, minimum in options:
            lookup[code] = None if code in lookup else (key, cents, minimum)
    return lookup


def price_proof(
    groups: list[list[str]], sources: dict, proposal: str
) -> tuple[dict | None, str | None]:
    """Check the author's explicitly quoted amounts. Leave meaning to the auditor."""
    # Planning a possible basket is not itself a price claim. Never turn
    # a service or scheduling conversation into an unsolicited quote.
    if not groups or not (_BRL.search(proposal) or _NUMBER.search(proposal)):
        return None, None
    lookup = _index(sources)
    totals = []
    for group in groups:
        if not isinstance(group, list) or not group or not all(isinstance(k, str) for k in group):
            return None, "Use um grupo não vazio de IDs por valor orçado."
        parts = []
        total = 0
        minimum = False
        for code, qty in Counter(group).items():
            match = lookup.get(code)
            if not match:
                return None, "Use apenas IDs válidos de serviços ou variantes com preço publicado."
            service, unit, floor = match
            parts.append(dict(id=code, service=service, qty=qty, unit_cents=unit))
            total += qty * unit
            minimum |= floor
        brl = f"R$ {total // 100}" + (f",{total % 100:02d}" if total % 100 else "")
        totals.append(dict(parts=parts, minimum=minimum, total_cents=total, brl=brl))
    proof = dict(currency="BRL", groups=totals)
    expected = Counter(t["total_cents"] for t in totals)
    quoted = Counter()
    for prefix in _BRL.finditer(proposal):
        amount = _NUMBER.match(proposal, prefix.end())
        if not amount:
            return proof, "Use R$ e formato brasileiro em cada preço citado."
        quoted[_cents(amount)] += 1
    if expected - quoted:
        return proof, "Ajuste os valores na fala aos totais calculados, com R$ em cada preço."
    # A quoted budget or competitor's price is not a published price. Pass it to
    # the auditor only as a customer-sourced number, never as an extra basket.
    if extra := quoted - expected:
        customer_numbers = {
            _cents(m)
            for k, text in sources.items()
            if (k == "customer" or k.startswith("history:")) and isinstance(text, str)
            for m in _NUMBER.finditer(text)
        }
        # A separately mentioned component can be verified when it is an
        # actual unit in the calculation (not any other published amount).
        # The author still owns wording. The auditor checks attribution.
        units = {part["unit_cents"] for group in totals for part in group["parts"]}
        # When discussing affordability, a difference is not a second fee.
        # Verify the arithmetic here. Only Luna 2 can judge whether the
        # reported number is actually a budget or a competing offer.
        for value in extra.keys() - customer_numbers - units:
            difference = next(
                (
                    (total, number)
                    for total in expected
                    for number in sorted(customer_numbers)
                    if abs(total - number) == value
                ),
                None,
            )
            if difference is None:
                return proof, "Mantenha só o total de cada grupo e os limites citados pela cliente."
            total, number = difference
            proof.setdefault("differences", []).append(
                dict(total_cents=total, customer_cents=number, delta_cents=total - number)
            )
    return proof, None
