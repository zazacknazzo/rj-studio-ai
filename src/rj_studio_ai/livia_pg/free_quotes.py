"""Bind each independently cited reference to a single server calculation."""

import re


def witnessed(message, quotation, calculation):
    """A missing accounting receipt skips CRM attribution, never delivery."""
    excerpt = quotation.excerpt
    if not excerpt.strip() or excerpt not in message:
        return False
    cents = calculation["total_cents"]
    if "cents" in quotation.model_fields_set:
        # Older reviews supplied a separate numeric witness. The live wire
        # does not allow that field.
        return quotation.cents == cents
    if type(cents) is not int or cents < 0:
        return False
    whole, fraction = divmod(cents, 100)
    numbers = {str(whole), f"{whole:,}".replace(",", ".")}
    integer = "|".join(re.escape(form) for form in sorted(numbers))
    decimal = f",{fraction:02}" if fraction else "(?:,00)?"
    amount = f"(?:{integer}){decimal}"
    currency = "real" if cents == 100 else "reais"
    token = re.compile(
        rf"(?<![\w.,:/+−-])(?:R\$[ \u00a0]*{amount}|{amount}[ \u00a0]+{currency})"
        r"(?![\w%°]|[.,:/ \u00a0]\d)",
        re.IGNORECASE,
    )
    # Verify the actual boundaries too: the excerpt itself could be a
    # truncated prefix of a larger amount, or the end of a date or time.
    for literal in re.finditer(re.escape(excerpt), message):
        found = token.search(message, literal.start())
        if found and found.end() <= literal.end():
            return True
    return False


def _units(basket, facts):
    """Offer standalone references only for exact, public, additive catalog prices."""
    parts = basket["parts"]
    if (
        len(parts) < 2
        or "visit" in basket
        or "historical_reference" in basket
        or basket.get("minimum")
        or basket.get("max_cents") is not None
        or any(p["qty"] != 1 or "variant" in p for p in parts)
        or sum(p["unit_cents"] for p in parts) != basket["total_cents"]
    ):
        return
    for part in parts:
        service = facts.get(part["service"]) or {}
        rate = service.get("price") or {}
        if (
            service.get("availability") == "available"
            and service.get("id") == part["id"]
            and service.get("status", "active") == "active"
            and not service.get("personal")
            and rate.get("kind") == "fixed"
            and rate.get("cents") == part["unit_cents"]
        ):
            yield dict(parts=[part], total_cents=part["unit_cents"], minimum=False)


def _reference(price):
    parts = "+".join(f"{item['qty']}x{item['id']}" for item in price["parts"])
    return f"{parts}={price['total_cents']}"


def estimates(prices, facts=None):
    """Preserve original references and precedence, including any scoped receipts."""
    table = {}
    for i, price in enumerate(prices):
        ref = _reference(price)
        if ref in table:
            ref += f"#{i}"
        table[ref] = price
    if facts:
        for price in prices:
            for unit in _units(price, facts):
                if len(table) >= 12:
                    return table
                table.setdefault(_reference(unit), unit)
    return table
