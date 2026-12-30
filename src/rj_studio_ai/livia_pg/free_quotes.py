"""Bind each independently cited reference to a single server calculation."""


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
