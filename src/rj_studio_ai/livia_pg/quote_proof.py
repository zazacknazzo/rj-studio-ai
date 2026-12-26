"""Integer arithmetic for proposed baskets, never evidence of customer intent."""

import re
from collections import Counter

from .catalog import Price
from .crm_values import _plain
from .money import (
    _NUMBER,
    _cents,
    amounts,
    installments,
    money,
    quantity,
    rates,
    unassigned_numbers,
)


def _index(sources, *, qualified=False):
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
        if price.kind in {"fixed", "minimum", "range"}:
            options = [(service, price.cents, price.kind == "minimum")]
        elif price.kind == "free":
            options = [(service, 0, False)]
        elif price.kind == "variant":
            options = [(v.id, v.cents, False) for v in price.variants]
            if qualified:
                # A qualified identifier disambiguates a variant across services.
                # It still needs the same active publication and validated price.
                options.extend((f"{service}:{v.id}", v.cents, False) for v in price.variants)
            options.append((service, min(v.cents for v in price.variants), True))
        else:
            continue
        for code, cents, minimum in options:
            lookup[code] = None if code in lookup else (key, cents, minimum)
    return lookup


def _variant_check(totals, sources):
    """Expose the selected labels. Check overlapping labels only on a single quoted choice."""
    items = [part for group in totals for part in group["parts"]]
    counts = Counter()
    for item in items:
        counts[item["service"]] += item["qty"]
    question = sources.get("customer", "")
    for part in items:
        service = part["service"]
        variants = Price.model_validate(sources[service]["price"]).variants
        chosen = next((v for v in variants if v.id == part["id"]), None)
        if chosen is None:
            continue
        part["variant"] = chosen.name
        if counts[service] != 1 or not isinstance(question, str):
            continue
        # Match whole names longest first. A shorter name inside a longer name
        # is not an independent mention. Do not infer a label from a paraphrase.
        names = {v.name.casefold(): v for v in variants}
        pattern = "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True))
        labels = re.compile(r"(?<!\w)(?:" + pattern + r")(?!\w)")
        hits = labels.findall(question.casefold())
        if not hits:
            # A follow-up may only ask to split the total. Use a unique prior
            # label from the customer's own words, never an assistant guess.
            hits = list(
                {
                    label
                    for key, text in sources.items()
                    if key.startswith("history:") and isinstance(text, str)
                    for label in labels.findall(text.casefold())
                }
            )
        if len(hits) != 1 or hits[0] == chosen.name.casefold():
            continue
        exact = names[hits[0]]
        a, b = sorted((chosen.name.casefold(), hits[0]), key=len)
        if not re.search(r"(?<!\w)" + re.escape(a) + r"(?!\w)", b):
            continue
        part["literal_match"] = dict(id=exact.id, name=exact.name, cents=exact.cents)
        return (
            "A variante calculada só coincide em parte com a fala. Confira literal_match "
            "e recalcule pelo nome exato. Não use o total anterior. Se há dúvida, esclareça."
        )
    return None


def _customer_numbers(sources, *, current=False):
    result = set()
    labels = _names(sources)
    for key, text in sources.items():
        if (key == "customer" or (not current and key.startswith("history:"))) and isinstance(
            text, str
        ):
            values = money(text)
            if values is not None:
                result.update(v.cents for v in values)
                result.update(
                    _cents(m) for m in unassigned_numbers(_plain(text), values, labels) if m[1]
                )
    return result


def price_proof(
    groups: list[list[str]], sources: dict, proposal: str, *, totals_only: bool = False
) -> tuple[dict | None, str | None]:
    """Check the author's explicitly quoted amounts. Leave meaning to the auditor."""
    # Planning a possible basket is not itself a price claim. Never turn
    # a service or scheduling conversation into an unsolicited quote.
    if not groups or (amounts(proposal) == [] and not _NUMBER.search(proposal)):
        return None, None
    lookup = _index(sources)
    totals = []
    for group in groups:
        if not isinstance(group, list) or not group or not all(isinstance(k, str) for k in group):
            return None, "Use um grupo não vazio de IDs por valor orçado."
        parts = []
        total = 0
        minimum = False
        ceiling = 0
        for code, qty in Counter(group).items():
            match = lookup.get(code)
            if not match:
                return None, "Use apenas IDs válidos de serviços ou variantes com preço publicado."
            service, unit, floor = match
            parts.append(dict(id=code, service=service, qty=qty, unit_cents=unit))
            total += qty * unit
            ceiling += qty * (sources[service]["price"].get("max_cents") or unit)
            minimum |= floor
        brl = f"R$ {total // 100}" + (f",{total % 100:02d}" if total % 100 else "")
        totals.append(dict(parts=parts, minimum=minimum, total_cents=total, brl=brl))
        if ceiling != total:
            totals[-1]["max_cents"] = ceiling
    proof = dict(currency="BRL", groups=totals)
    if conflict := _variant_check(totals, sources):
        return proof, conflict
    expected = Counter(t["total_cents"] for t in totals)
    expected.update(t["max_cents"] for t in totals if "max_cents" in t)
    values = amounts(proposal)
    if values is None:
        return proof, "Confira o valor e os centavos de cada preço citado."
    quoted = Counter(values)
    if expected - quoted:
        return proof, "Confira os valores e as faixas na fala contra os totais calculados."
    # A quoted budget or competitor's price is not a published price. Pass it to
    # the auditor only as a customer-sourced number, never as an extra basket.
    if extra := quoted - expected:
        customer_numbers = _customer_numbers(sources)
        # A unit is not a group total. Only an itemized quote (or a legacy
        # caller without a declared scope) can use unit prices independently.
        units = set()
        if not totals_only:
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


def _names(sources):
    """Exact catalogue terms are evidence against swapping two services with equal prices."""
    titles = {}
    for key, service in sources.items():
        if key.startswith("service:") and isinstance(service, dict) and service.get("name"):
            for label in [service["name"], *re.split("[,;/|\n]", service.get("synonyms", ""))]:
                if label.strip():
                    titles.setdefault(_plain(label.strip()), set()).add(key)
    return titles


def _labels(text, titles):
    if not titles:
        return set()
    pattern = "|".join(re.escape(title) for title in sorted(titles, key=len, reverse=True))
    return {
        key
        for title in re.findall(r"(?<!\w)(?:" + pattern + r")(?!\w)", _plain(text))
        if len(titles[title]) == 1
        for key in titles[title]
    }


def _direct_groups(sources, refs, values, text):
    """An unsolicited, legacy or schedule quote needs the same calculation."""
    codes = []
    scheduled = sources.get("agenda_proof", {}).get("prices", [])
    if scheduled and "agenda_proof" in refs:
        lookup = _index(sources)
        for entry in scheduled:
            matches = []
            for code, item in lookup.items():
                if item is None:
                    continue
                service = sources[item[0]]
                label = service.get("name")
                if service["id"] != code:
                    variant = next(v for v in service["price"]["variants"] if v["id"] == code)
                    label = f"{label} · {variant['name']}"
                if entry["name"] == label:
                    matches.append(code)
            if len(matches) == 1:
                codes.append(matches[0])
    else:
        for key in sorted(refs):
            if not key.startswith("service:"):
                continue
            source = sources[key]
            code = source.get("id")
            if not code:
                return []
            if source.get("price", {}).get("kind") == "variant":
                variants = {_plain(v["name"]): {v["id"]} for v in source["price"]["variants"]}
                selected = _labels(text, variants) or _labels(sources["customer"], variants)
                if len(selected) == 1:
                    code = selected.pop()
            codes.append(code)
    if len(codes) > 1 and len(values) == 1:
        return [codes]
    return [[code] for code in codes]


_FLOOR = re.compile(r"\b(?:a partir|desde|comeca\w*|inicia\w*|minimo|part(?:e|em) de)\b")
_UNPROVEN = "Confira cada valor e a condição do serviço na publicação. Cite só o que tem prova."


def _supported_terms(text, claims, sources, groups):
    """Match numeric terms only to cited policies or the selected price conditions."""
    # Outside a quote a percentage can qualify hair composition or confidence.
    # Check isolated discounts, not every expression such as "100% certa".
    percentages = rates(text) if groups or "desconto" in text else set()
    plans = installments(text)
    if not (percentages or plans):
        return True
    terms = []
    for claim in claims:
        if not (rates(claim["excerpt"]) or installments(claim["excerpt"])):
            continue
        for key in claim["references"]:
            source = sources[key]
            if isinstance(source, dict) and source.get("status") == "approved":
                terms.append(source.get("statement", ""))
            elif key.startswith("service:") and not groups:
                terms.append(source.get("conditions", ""))
    for group in groups:
        for part in group["parts"]:
            service = sources[part["service"]]
            terms.append(service.get("conditions", ""))
            terms.extend(
                v.get("conditions", "")
                for v in service["price"].get("variants", [])
                if v["id"] == part["id"]
            )
    published = " ".join(terms)
    return percentages <= rates(published) and plans <= installments(published)


def _matching_variants(sources, group, prefix, suffix, single):
    """Return whether the group matches and whether it uses the label after the price."""
    choices = {}
    for part in group["parts"]:
        if "variant" in part:
            choices.setdefault(part["service"], set()).add(part["id"])
    amounts_first = False
    for key, selected in choices.items():
        options = sources[key]["price"]["variants"]
        variants = {_plain(v["name"]): {v["id"]} for v in options}
        left, right = _labels(prefix, variants), _labels(suffix, variants)
        labels = left | right if single else left or right
        amounts_first |= not left and bool(right)
        restricted = any(v.get("conditions") for v in options if v["id"] in selected)
        if not labels and not restricted:
            labels = _labels(sources["customer"], variants)
        if (labels or restricted) and labels != selected:
            return False, False
    return True, amounts_first


def _quote_rows(groups, sources):
    return [
        dict(
            items=[
                dict(
                    service=part["service"].removeprefix("service:")
                    + (":" + part["id"] if part.get("variant") else ""),
                    qty=part["qty"],
                    unit=part["unit_cents"],
                    kind=(
                        "minimum"
                        if "variant" not in part
                        and sources[part["service"]]["price"]["kind"] == "variant"
                        else sources[part["service"]]["price"]["kind"]
                    ),
                )
                for part in g["parts"]
            ],
            total=g["total_cents"],
            maximum=g.get("max_cents"),
            minimum=g["minimum"],
        )
        for g in groups
    ]


def verify_prices(sources, proposal, claims, proof):
    """After the factual vote, bind each spoken amount to its own proof, even with no basket."""
    values = money(proposal)
    if values is None:
        return None, _UNPROVEN
    normalized = _plain(proposal)
    titles = _names(sources)
    if (
        values
        or re.search(r"\b(?:quanto|preco|valor|orcamento|custa)\b", _plain(sources["customer"]))
    ) and any(unassigned_numbers(normalized, values, titles)):
        return None, _UNPROVEN
    if not values:
        if not _supported_terms(normalized, claims, sources, []):
            return None, _UNPROVEN
        return None, None
    references = set()
    spans = []
    for claim in claims:
        excerpt = _plain(claim["excerpt"])
        if not amounts(excerpt):
            continue
        references.update(claim["references"])
        for match in re.finditer(re.escape(excerpt), normalized):
            spans.append((*match.span(), set(claim["references"])))

    cited = {k for k in references if k.startswith("service:")}
    customer = _customer_numbers(sources)
    if not proof:
        groups = _direct_groups(sources, references, values, proposal)
        if not groups:
            # Reflecting someone's stated limit or a competing quote grants no CRM credit.
            if (
                all(v.cents in customer for v in values)
                and re.search(
                    r"\b(?:orcamento|limite|teto|outr[ao] (?:salao|empresa)|concorrente)\b",
                    normalized,
                )
                and not _labels(proposal, _names(sources))
            ):
                return None, None
            return None, _UNPROVEN
        proof, error = price_proof(groups, sources, proposal)
        if error:
            return None, error

    groups = proof["groups"]
    keys = {part["service"] for g in groups for part in g["parts"]}
    if cited - keys:
        return None, _UNPROVEN
    if len(groups) == 1:
        for part in groups[0]["parts"]:
            service = sources[part["service"]]
            if name := service.get("name"):
                count = quantity(normalized, name)
                if count is not None and count != part["qty"]:
                    return None, _UNPROVEN
        if len(groups[0]["parts"]) == 1:
            people = quantity(normalized, "pessoa")
            if people is not None and people != groups[0]["parts"][0]["qty"]:
                return None, _UNPROVEN
    if not _supported_terms(normalized, claims, sources, groups):
        return None, _UNPROVEN
    request = _labels(sources["customer"], titles)
    if len(request) == 1 and not _labels(proposal, titles) and not request <= keys:
        return None, _UNPROVEN
    unconfirmed = list(groups)
    deltas = {abs(d["delta_cents"]) for d in proof.get("differences", [])}
    end = 0
    suffix_used = variant_suffix_used = False
    for i, value in enumerate(values):
        refs = set().union(*(r for a, b, r in spans if a <= value.start and value.end <= b))
        before = normalized[end : value.start]
        end = value.end
        # Bind only the local clause, never a different item mentioned two sentences earlier.
        clause = re.split(r"[.!?;\n]", before)[-1]
        after = normalized[end : values[i + 1].start if i + 1 < len(values) else None]
        suffix = re.split(r"[.!?;\n]", after)[0]
        # In "R$ 90 o corte e R$ 65 a escova", a label already bound to
        # the preceding amount cannot also name this amount.
        if suffix_used and clause == before:
            clause = ""
        named = _labels(clause, titles)
        suffix_used = False
        # A leading budget and a service price can share one approved claim.
        # The auditor cites the business source, not necessarily the customer's
        # own words. Only the current message can ground an uncited budget.
        # Require a separate offer in that same claim. Later matching must
        # still cover every group, even if a price equals the spending limit.
        if (
            i == 0
            and len(values) > 1
            and clause.strip() == "com"
            and suffix.lstrip().startswith(",")
            and value.cents in _customer_numbers(sources, current=True)
            and any(
                a <= value.start and values[1].end <= b and (r & keys or "price_proof" in r)
                for a, b, r in spans
            )
        ):
            continue
        candidates = [g for g in groups if value.cents in (g["total_cents"], g.get("max_cents"))]
        if not candidates:
            if value.cents in deltas and not named and refs:
                continue
            if (
                value.cents in customer
                and not named
                and any(key == "customer" or key.startswith("history:") for key in refs)
            ):
                continue
            # An itemization was checked by the calculator. It still has to use a real part.
            candidates = [
                g
                for g in groups
                if any(
                    p["unit_cents"] == value.cents and (not named or p["service"] in named)
                    for p in g["parts"]
                )
            ]
        if not named:
            # Amount-first wording is just as valid as a subject before the price.
            named = _labels(suffix, titles)
            suffix_used = bool(named)
            if not named and len(values) == 1:
                named = _labels(proposal, titles)
        matched, matched_suffix = None, False
        for group in candidates:
            service_keys = {part["service"] for part in group["parts"]}
            if named and not named <= service_keys:
                continue
            if not (
                service_keys <= refs
                or "price_proof" in refs
                or "agenda_proof" in refs
                and sources.get("agenda_proof", {}).get("kind") == "price"
            ):
                continue
            if group["minimum"] != bool(_FLOOR.search(clause)):
                continue
            if (
                "max_cents" in group
                and value.cents == group["total_cents"]
                and (i + 1 >= len(values) or values[i + 1].cents != group["max_cents"])
            ):
                continue
            prefix = "" if variant_suffix_used and clause == before else clause
            allowed, postfix = _matching_variants(sources, group, prefix, suffix, len(values) == 1)
            if allowed:
                matched, matched_suffix = group, postfix
                if group in unconfirmed:
                    break
        if not matched:
            return None, _UNPROVEN
        variant_suffix_used = matched_suffix
        if value.cents == matched["total_cents"] and matched in unconfirmed:
            unconfirmed.remove(matched)
    if unconfirmed:
        return None, _UNPROVEN
    return _quote_rows(groups, sources), None
