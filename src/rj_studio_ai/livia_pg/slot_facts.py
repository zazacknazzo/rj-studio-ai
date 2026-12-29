"""Explicit clock references. Only the selected calendar record supplies their values."""

import re
from datetime import date, time
from unicodedata import normalize

# Grammar for references, never for the author's surrounding prose.
_REFERENCE = re.compile(r"(?<!\w)\[\[([a-z]+(?::[1-9][0-9]?)?)\]\](?!\w)")


def references(message):
    return _REFERENCE.findall(message)


def has_marker(message):
    # Reserve the delimiters, including an incomplete or compatibility-width one.
    return any(c in normalize("NFKC", message) for c in "[]")


def clock(value):
    """Normalize both the receipt display (09h30) and the agenda's 09:30."""
    if isinstance(value, str) and len(value) == 5 and value[2] in ":h":
        try:
            return time.fromisoformat(value.replace("h", ":")).strftime("%H:%M")
        except ValueError:
            pass
    return None


def hour(at):
    h, m = at.split(":")
    return f"{int(h)}h{m if m != '00' else ''}"


def joined(values, word):
    return ", ".join(values[:-1]) + f" {word} " + values[-1] if len(values) > 1 else values[0]


def within_window(slot, limits):
    start = clock(slot.get("arrival") or slot["stages"][0].get("at"))
    finish = clock(slot.get("finish"))
    earliest, latest, departure = (limits.get(k) for k in ("earliest", "latest", "departure"))
    return bool(
        start
        and (not earliest or clock(earliest) and start >= earliest)
        and (not latest or clock(latest) and start <= latest)
        and (not departure or clock(departure) and finish and start < finish <= departure)
        and (not limits.get("strict_departure") or bool(departure and finish < departure))
    )


def expand(message, slots, *, original, limits, offer, require_arrival, partial):
    """Return text and the ordered (clock, date) evidence for every insertion.

    A closing time, search limit or replaced visit must carry its own role
    in the visible text. They can never silently become additional openings.
    """
    keys = _REFERENCE.findall(message)
    if not keys or len(set(keys)) != len(keys) or has_marker(_REFERENCE.sub("", message)):
        return None
    if not offer and "vaga" in keys:
        return None
    if len(slots) > 1 and set(keys) - {"vaga", "limite"}:
        return None

    option = slots[0]
    day = option.get("day")
    stages = option.get("stages") or []
    at = [clock(s.get("at")) for s in stages]
    if not at or not all(at) or at != sorted(at):
        return None
    starts = [clock(s.get("arrival") or s["stages"][0].get("at")) for s in slots]
    if not all(starts) or starts[0] != at[0]:
        return None

    numbered = [f"etapa:{n}" for n in range(1, len(stages) + 1)]
    specified = [key for key in keys if key.startswith("etapa:")]
    if specified and ("etapas" in keys or specified != [k for k in numbered if k in keys]):
        return None
    detail = bool(specified or "etapas" in keys)
    if "vaga" in keys and ("inicio" in keys or detail):
        return None
    # A direct question about one stage can have a one-stage answer. A new
    # offer or a move must identify the arrival or show the entire itinerary.
    arrival = "vaga" in keys or "inicio" in keys or "etapas" in keys or specified == numbered
    if not arrival and (require_arrival or "anterior" in keys or "limite" in keys):
        return None
    if partial and ("vaga" not in keys or "[[vaga]]" not in message.splitlines()):
        return None

    names = [s.get("service") for s in stages]
    if (partial or detail) and not all(names):
        return None
    facts = {"inicio": (hour(at[0]), [at[0]], day)}
    if "vaga" in keys:
        literal = joined([hour(start) for start in starts], "ou")
        if partial:
            literal += " só para " + joined(names, "e")
        facts["vaga"] = (literal, starts, day)
    if detail:
        lines = [f"{name} às {hour(t)}" for name, t in zip(names, at, strict=True)]
        facts["etapas"] = (joined(lines, "e"), at, day)
        for key, line, t in zip(numbered, lines, at, strict=True):
            facts[key] = (line, [t], day)
    if "saida" in keys:
        # Unlike named fragments these two individual values get a semantic
        # position check from the independent reader of the rendered text.
        if set(keys) - {"inicio", "vaga", "saida"} or {"inicio", "vaga"} <= set(keys):
            return None
        finish = clock(option.get("finish"))
        if not finish or finish <= at[-1]:
            return None
        facts["saida"] = (hour(finish), [finish], day)
    if "fim" in keys:
        finish = clock(option.get("finish"))
        if not finish or finish <= at[-1]:
            return None
        facts["fim"] = (f"término às {hour(finish)}", [finish], day)
    if "limite" in keys:
        limit = clock(limits.get("departure"))
        if not limit or not all(within_window(s, limits) for s in slots):
            return None
        facts["limite"] = (f"limite das {hour(limit)}", [limit], day)
    if "anterior" in keys:
        start, previous = clock(original.get("start")), original.get("day")
        if not start or not previous or not day or (previous, start) == (day, at[0]):
            return None
        try:
            label = date.fromisoformat(previous).strftime("%d/%m")
        except ValueError:
            return None
        facts["anterior"] = (f"horário anterior de {label} às {hour(start)}", [start], previous)
    if set(keys) - facts.keys():
        return None
    text = _REFERENCE.sub(lambda m: facts[m[1]][0], message)
    evidence = [(t, facts[key][2]) for key in keys for t in facts[key][1]]
    return text, evidence
