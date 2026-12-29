"""Calendar literals in an outbound proposal. No routing or customer-intent detection."""

import re
from collections import Counter
from datetime import date
from unicodedata import normalize

from . import slot_facts, visit_summary
from .slot_facts import has_marker

_CLOCK = re.compile(
    r"(?<![\d/])(\d{1,2})\s*(?::\s*(\d{2})h?|h(?:oras?|s)?(?:\s*(\d{2})(?:min)?)?)(?!\w)"
    r"|\bmeio[-\u2010 ]dia\b(\s+e\s+meia\b)?",
    re.I,
)
# Other notations are ambiguous in a calendar assertion (12h vs 24h, quantities,
# fractions of hours). Fail closed for an explicit time in an unsupported unit.
_CARDINAL = (
    r"(?:uma|duas|três|quatro|cinco|seis|sete|oito|nove|dez|onze|doze|treze|"
    r"catorze|quatorze|quinze|dezesseis|dezessete|dezoito|dezenove|vinte)"
)
_IMPRECISE = re.compile(
    rf"\b{_CARDINAL}\s+horas?\b|\bàs\s+{_CARDINAL}\b"
    r"|\b\d{1,2}(?:h|:)(?:\d|\d{3,})(?:min)?\b"
    r"|\b(?:às|as|das)\s+\d{1,2}\b(?!\s*[:/h])"
    rf"|\bmeio[-\u2010 ]dia\s+e\s+(?:{_CARDINAL}\b|\d+(?![:/\dh]))"
    rf"|\b(?:h|horas?)\s+e\s+meia\b|\d(?:h|:\d\d)\s+e\s+(?:meia|{_CARDINAL}|\d+(?![:/]))\b",
    re.I,
)
_DATE = re.compile(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{4}|\d{2}))?\b")
_DAY = re.compile(r"\bdia\s+(\d{1,2})\b", re.I)
_WEEKDAY = re.compile(
    r"\b(segunda|terça|quarta|quinta|sexta|sábado|domingo)\b"
    r"(?:-feira\b|(?=\s*(?:às\b|dia\b|\d|\(\s*(?:dia\s+)?\d|[,.!?)]|$)))",
    re.I,
)
WEEKDAYS = ("segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo")
_DATE_LABEL = re.compile(
    rf"{_WEEKDAY.pattern}|(?:\bdia\s+)?(?:{_DATE.pattern}|{visit_summary._WRITTEN.pattern})"
    rf"|{_DAY.pattern}",
    re.I,
)
_ALTERNATIVES = {"ou", "alternativas", "opções"}
_TOKEN = "[[vaga]]"
_STEPS = "[[etapas]]"
_TIME_ERROR = (
    "Confira os inícios em shown, na ordem da fala. Use [[vaga]] uma única vez "
    "para inserir os horários verificados sem repeti-los."
)
_SCOPE_ERROR = "A composição da vaga difere da consulta. Não anuncie esse encaixe."
_DATE_ERROR = "Confira a data e o horário da opção. Use horas em algarismos no formato 24h."


def _times(message):
    return [
        f"{int(h):02}:{m or other or '00'}" if h else ("12:30" if half else "12:00")
        for h, m, other, half in _CLOCK.findall(message)
    ]


def _ambiguous(message, day):
    if _IMPRECISE.search(message) or (
        not _CLOCK.search(message) and re.search(rf"\bpara as {_CARDINAL}\b", message, re.I)
    ):
        return True
    return _date_conflict(message, day)


def _date_conflict(message, day):
    if not day:
        return False
    expected = date.fromisoformat(day)
    message = visit_summary.numeric_dates(message)
    return (
        any(int(d) != expected.day for d in _DAY.findall(message))
        or any(d.casefold() != WEEKDAYS[expected.weekday()] for d in _WEEKDAY.findall(message))
        or any(
            int(d) != expected.day
            or int(m) != expected.month
            or (y and y != str(expected.year)[-len(y) :])
            for d, m, y in _DATE.findall(message)
        )
    )


def _clock_clauses(message):
    """Keep a date with its clock, whether the date comes before or after it."""
    clocks = list(_CLOCK.finditer(message))
    left = 0
    for first, second in zip(clocks, clocks[1:], strict=False):
        gap = message[first.end() : second.start()]
        boundary = re.search(r"\b(?:e|ou|para|pra)\b|[;.!?\n→]|->", gap, re.I)
        if boundary:
            middle = boundary.end()
        elif split := re.search(r",\s*(?=(?:em |no dia |dia )?\d{1,2}/\d{1,2}\b)", gap, re.I):
            middle = split.end()
        elif re.match(r"\s*(?:do dia|no dia|de |em |na |dia )", gap, re.I):
            middle = len(gap)
        else:
            middle = 0
        end = first.end() + middle
        yield message[left:end]
        left = end
    if clocks:
        yield message[left:]


def _dated_visits(message, visits):
    """Group consecutive clocks by their explicit date, in the author's order.

    Each visit can show its arrival or its entire verified itinerary. An
    ambiguous day or a later service by itself cannot establish a match.
    """
    blocks = {}
    current = None
    order = []
    for clause in _clock_clauses(message):
        if _DATE_LABEL.search(clause):
            candidates = [
                i
                for i, v in enumerate(visits)
                if v.get("day") and v.get("stages") and not _ambiguous(clause, v["day"])
            ]
            if len(candidates) != 1:
                return []
            current = candidates[0]
        if current is None or (current in blocks and order[-1] != current):
            return []
        blocks[current] = blocks.get(current, "") + clause
        order.append(current)
    for i, part in blocks.items():
        stages = visits[i]["stages"]
        times = _times(part)
        if len(times) == 1:
            if confirmation_error(part, visits[i]):
                return []
        elif not _stage_detail(part, times, stages, stages[0].get("at")):
            return []
    return order


def _move_clocks(message, option, data):
    visits = (data.get("agenda") or {}).get("visits", ())
    old = _original(option, None, visits)
    if not old or not _date_bindings(message, option["day"], old):
        return []
    source = next(v for v in visits if v.get("id") == option["visit"])
    order = _dated_visits(message, [source, option])
    if set(order) != {0, 1}:
        return []
    return ["previous" if i == 0 else "arrival" for i in order]


def _matches_visits(message, visits):
    """Bind each reported clock to a distinct visit, independently of display order."""
    if _ambiguous(message, None):
        return False
    if len(visits) > 1 and _dated_visits(message, visits):
        return True
    choices = []
    for clause in _clock_clauses(message):
        choices.append(
            {
                index
                for index, visit in enumerate(visits)
                if visit.get("stages") and not confirmation_error(clause, visit)
            }
        )
    if not choices:
        return all(
            any(not _ambiguous(label[0], visit.get("day")) for visit in visits)
            for label in _DATE_LABEL.finditer(message)
        )
    # Match explicit dates before bare times when several days share an arrival.
    used = set()
    for options in sorted(choices, key=len):
        if not (remaining := options - used):
            return False
        used.add(min(remaining))
    return True


def _interval(message, times, start, finish):
    # Two real endpoints are not proof of two arrivals. Only accept the
    # mathematical range, never two free-standing clock literals.
    if times != [start, finish]:
        return False
    first, last = _CLOCK.finditer(message)
    between = message[first.end() : last.start()].casefold().strip(" ,")
    return between in {"–", "—", "-", "até"} or (
        between == "às" and message[: first.start()].casefold().rstrip().endswith("das")
    )


def _words(text):
    return " ".join(re.findall(r"\w+", normalize("NFKC", text).casefold()))


def _labels(stages):
    labels = [_words(stage.get("service") or "") for stage in stages]
    if not all(labels):
        return [], {}
    # A short catalogue label is sufficient only if it identifies one service.
    heads = Counter(label.split()[0] for label in set(labels))
    aliases = {}
    for label in labels:
        head = label.split()[0]
        aliases[label] = head if len(head) >= 3 and heads[head] == 1 else label
    return labels, aliases


def _arrival_scope(message, stages):
    """A single arrival may name the visit or the group, but not a later stage alone."""
    if len(stages) < 2:
        return True
    labels, aliases = _labels(stages)
    if not labels:
        return True
    clock = _CLOCK.search(message)
    if not clock:
        return True
    before = re.split(r"[.!?;\n]", message[: clock.start()])[-1]
    after = re.split(
        r"[.!?;\n]|\b(?:depois|em seguida|na sequência)\b",
        message[clock.end() :],
        maxsplit=1,
        flags=re.I,
    )[0]
    for part in (before, after):
        text = f" {_words(part)} "
        if f" {aliases[labels[0]]} " in text:
            return True
        if any(f" {aliases[label]} " in text for label in labels[1:]):
            # An explicit enumeration can use nicknames unknown to the catalogue.
            # Leave its meaning to the two reviewers. A comma alone (e.g. after
            # a customer's name), or a conjunction across the clock, is no list.
            terms = re.split(r"\be\b|[+&]", part, flags=re.I)
            if len(terms) < 2:
                return False
            left, right = map(_words, terms[-2:])
            right = re.sub(r"^(?:a|o|as|os) ", "", right)
            right = re.sub(r" (?:(?:para|pra) )?(?:às|as|à|a)$", "", right)
            if not left or not right:
                return False
            # The final term must end at the clock or clause boundary. A
            # conjunction followed by a separate sentence is not evidence.
            names = {name for label in labels[1:] for name in (label, aliases[label])}
            return right in names or (
                right.isalpha() and any(f" {left}".endswith(" " + name) for name in names)
            )
    return True


def _professional_matches(suffix, stage):
    if not re.match(r"\s+com\s+", suffix, re.I):
        return True
    companion = re.split(r"[,.;!?\n]", suffix, maxsplit=1)[0]
    name = re.sub(r"^com (?:(?:a|o) )?", "", _words(companion))
    return name and (_words(stage.get("professional") or "") + " ").startswith(name + " ")


def _stage_detail(message, times, stages, start):
    """Match a complete visit with a distinct service label for every clock."""
    if len(times) < 2 or times[0] != start or times != [s.get("at") for s in stages]:
        return False
    labels, aliases = _labels(stages)
    if not labels:
        return False

    clocks = list(_CLOCK.finditer(message))
    suffix = message[clocks[-1].end() :]
    if not _professional_matches(suffix, stages[-1]):
        return False
    bounds = [0, *(m.end() for m in clocks)]
    ends = [*(m.start() for m in clocks), len(message)]
    fragments = [_words(message[a:b]) for a, b in zip(bounds, ends, strict=True)]
    if any("ou" in part.split() for part in fragments[1:-1]):
        return False

    # A whole label or its unique short form must end at a label boundary.
    # Matching the head anywhere also accepted another variant or added service.
    def labels_in(part, before_clock, stage):
        found = set()
        for label, short in aliases.items():
            padded = f" {part} "
            key = label if f" {label} " in padded else short
            _, token, after = padded.partition(f" {key} ")
            if not token:
                continue
            # Only the label boundary in the authored time statement is checked.
            # A qualifier is part of the name, never evidence for the short form.
            tail = after.split()
            # Remove only the actual professional attached to this exact
            # service, not arbitrary words between a label and its time.
            if before_clock and tail[:1] == ["com"]:
                if not stage or _words(stage.get("service") or "") != label:
                    return None
                staff = _words(stage.get("professional") or "").split()
                start_name = 2 if tail[1:2] in (["a"], ["o"]) else 1
                if not staff or tail[start_name : start_name + len(staff)] != staff:
                    return None
                tail = tail[start_name + len(staff) :]
                if tail not in ([], ["às"], ["as"], ["a"], ["à"]):
                    return None
            if before_clock and tail[:1] == ["e"]:
                tail = tail[1:]
                if len(tail) > 1 and tail[0] in {"a", "as"}:
                    return None
            # A complete temporal link between the name and its clock is not
            # a catalogue qualifier. Do not accept a bare preposition or any
            # extra words (a different variant, an added service, etc.).
            if (
                before_clock
                and tail
                and tail[-1] in {"às", "as", "à", "a"}
                and " ".join(tail[:-1]) in {"em seguida", "na sequência", "logo depois", "depois"}
            ):
                tail = tail[-1:]
            if tail and tail[0] not in {
                "às",
                "as",
                "à",
                "a",
                "e",
                "fica",
                "ficam",
                "começa",
                "começam",
                "será",
                "serão",
            }:
                return None
            found.add(label)
        return found

    mentions = [
        labels_in(part, i < len(clocks), stages[i] if i < len(stages) else None)
        for i, part in enumerate(fragments)
    ]
    expected = [{label} for label in labels]
    if mentions == [*expected, set()] or mentions == [set(), *expected]:
        return True

    # Clock A, label A; label B, clock B. Require a punctuation boundary
    # and consume both complete labels, without skipping any qualifiers.
    if len(clocks) != 2 or mentions[0] != set() or mentions[-1] != set():
        return False
    middle = message[clocks[0].end() : clocks[1].start()]
    pair = re.split(r"[;.,\n–—]", middle, maxsplit=1)
    if len(pair) != 2 or any(_ALTERNATIVES.intersection(part.split()) for part in fragments):
        return False
    left, right = map(_words, pair)
    left = re.sub(
        r"^(?:com )?(?:(?:começa|começam|fica|ficam|será|serão) )?(?:(?:o|a|os|as) )?", "", left
    )
    right = re.sub(r"^(?:e )?(?:(?:o|a|os|as) )?", "", right)
    right = re.sub(r" (?:às|as|à|a)$", "", right)
    right = re.sub(r" (?:começa|começam|fica|ficam|será|serão)$", "", right)
    return all(
        name in {label, aliases[label]} for name, label in zip((left, right), labels, strict=True)
    )


def _original(option, result, visits):
    """A receipt supersedes the owner's pre-write snapshot, even when incomplete."""
    if option.get("action") != "reschedule" or option.get("subject") == "other":
        return {}
    if result:
        if result.get("completed", "reschedule") != "reschedule":
            return {}
        return result.get("replaced_slot") or {}
    matches = [v for v in visits if option.get("visit") and v.get("id") == option["visit"]]
    if len(matches) != 1 or not matches[0].get("day") or not matches[0].get("stages"):
        return {}
    old = matches[0]
    for field in ("id", "staff"):
        before = [s.get(field) for s in old["stages"]]
        after = [s.get(field) for s in option.get("stages", ())]
        if after and all(before) and all(after) and before != after:
            return {}
    return dict(day=old["day"], start=old["stages"][0].get("at"))


def _date_bindings(text, day, original):
    """Keep one label per literal in a report, after validating the entire date."""
    return [
        (match[0], role)
        for label, role in _paired_dates(text, day, original)
        for match in _DATE_LABEL.finditer(label)
    ]


def _move_source(slots, data):
    """Every destination has to describe the same change to the same visit."""
    if not slots or len({(s.get("visit"), s.get("day")) for s in slots}) != 1:
        return {}
    visits = (data.get("agenda") or {}).get("visits", ())
    originals = [_original(s, None, visits) for s in slots]
    return originals[0] if all(originals) else {}


def _recorded_move(data):
    """An old date can explain a change only for the still-current receipt."""
    agenda = data.get("agenda") or {}
    last = agenda.get("last_operation") or {}
    original = last.get("replaced_slot") or {}
    result = data.get("result") or {}
    if (
        last.get("completed") != "reschedule"
        or last.get("status") != "confirmed"
        or not original.get("day")
        or last.get("cancelled")
        or (result and result.get("kind") != "list")
        or data.get("conditional")
    ):
        return None
    visits = (result or agenda).get("visits") or []
    slot = _receipt(last)
    if len(visits) != 1 or not slot["stages"] or not slot.get("day") or not slot.get("finish"):
        return None
    visit = visits[0]
    if not (
        visit.get("day") == slot.get("day")
        and visit.get("status") == "confirmed"
        and visit.get("finish") == slot.get("finish")
        and [p.get("at") for p in visit["stages"]] == [p["at"] for p in slot["stages"]]
        and all(
            not p.get("professional") or p["professional"] == v.get("professional")
            for p, v in zip(slot["stages"], visit["stages"], strict=True)
        )
    ):
        return None
    return original, visit


def review_stages(data):
    """Only ask for service attribution on a report of the moved itinerary."""
    proposal = data.get("proposal") or {}
    if proposal.get("shown") or not proposal.get("message"):
        return None
    if not (record := _recorded_move(data)):
        return None
    stages = record[1]["stages"]
    if len(stages) > 1 and len(review_clocks(proposal["message"])) == len(stages):
        return stages
    return None


def _attributed_stages(text, stages, vote):
    """The reader maps each spoken clock to a service, with full ordered evidence."""
    ids = [s["id"] for s in stages]
    if len(set(ids)) != len(ids) or vote.get("stage_ids") != ids:
        return False
    if _times(text) != [s["at"] for s in stages] or _ALTERNATIVES.intersection(
        _words(text).split()
    ):
        return False
    labels = [_words(s.get("service") or "") for s in stages]
    if not all(labels) or len(set(labels)) != len(labels):
        return False
    # Do not use the semantic reading to excuse a swapped literal name.
    words = f" {_words(text)} "
    names = [f" {label} " for label in labels]
    if not all(words.count(token) == 1 for token in names):
        return False
    positions = [words.index(token) for token in names]
    return positions == sorted(positions) and all(
        _professional_matches(clause.partition(match[0])[2], stage)
        for clause, match, stage in zip(
            _clock_clauses(text), _CLOCK.finditer(text), stages, strict=True
        )
    )


def _date_expressions(text):
    """Keep adjacent date components together, preserving the author's spelling."""
    start = end = None
    for match in _DATE_LABEL.finditer(text):
        if end is None or text[end : match.start()].strip(" ,()"):
            if end is not None:
                yield text[start:end]
            start = match.start()
        end = match.end()
        if text.startswith(")", end) and "(" in text[start:end]:
            end += 1
    if end is not None:
        yield text[start:end]


def _paired_dates(text, day, source):
    """A weekday shared by two dates needs its adjoining number to identify either."""
    before = source.get("day")
    if not before or not day or day == before or _ambiguous(text, None):
        return []
    result = []
    for label in _date_expressions(text):
        possible = [
            role
            for role, date_ in (("current", before), ("destination", day))
            if not _ambiguous(label, date_)
        ]
        if len(possible) != 1:
            return []
        result.append((label, possible[0]))
    return result if len({role for _, role in result}) == 2 else []


def _offer_dates(text, slots, data):
    """A move, a different booking, or a search that crossed a date boundary."""
    day = slots[0].get("day")
    if source := _move_source(slots, data):
        return _paired_dates(text, day, source)
    if not all(s.get("action") == "book" and s.get("subject") != "other" for s in slots):
        return []
    result = data.get("result") or {}
    job = (data.get("reading") or {}).get("agenda") or {}
    searched = result.get("requested_day")
    if (
        searched
        and searched != day
        and result.get("exact") is False
        and result.get("team_search_truncated") is False
        and job.get("op") == "slots"
        and job.get("day") == searched
        and job.get("start") == result.get("requested_start")
        and slot_facts.clock(job.get("start"))
        and not any(o.get("day") == searched for o in result.get("options", ()))
    ):
        labels = _paired_dates(text, day, {"day": searched})
        return [(label, "requested" if role == "current" else role) for label, role in labels]
    if searched != day:
        return []
    matching = [
        labels
        for v in (data.get("agenda") or {}).get("visits", ())
        if v.get("stages")
        and v.get("id")
        and v.get("status") != "cancelled"
        and (labels := _paired_dates(text, day, v))
    ]
    return matching[0] if len(matching) == 1 else []


def _two_visits(text, option, data, roles=None):
    visits = (data.get("agenda") or {}).get("visits") or []
    if (
        len(visits) != 1
        or has_marker(text)
        or _ALTERNATIVES.intersection(_words(text).split())
        or _ambiguous(text, None)
    ):
        return None
    previous = visits[0]
    stages = previous.get("stages") or []
    clauses = list(_clock_clauses(text))
    count = len(clauses)
    if not stages or (roles is not None and len(roles) != count):
        return None

    # A conditional confirmation can repeat the same complete choice in the
    # summary. The earlier visit remains a single block, in either position.
    for copies in (1, 2) if roles is not None else (1,):
        size = count - copies
        if size not in (1, len(stages)):
            continue
        for first in range(copies + 1):
            end = first + size
            old = "".join(clauses[first:end])
            new = clauses[:first] + clauses[end:]
            if len(_DATE.findall(old)) != 1 or _ambiguous(old, previous.get("day")):
                continue
            if any(
                len(_DATE.findall(part)) != 1 or _ambiguous(part, option.get("day")) for part in new
            ):
                continue
            if roles is not None:
                # The reviewer may label an existing visit outside a transfer
                # as context. Only its fully matched block can have that role.
                allowed = {"arrival", "previous", "other"}
                if roles[:first] + roles[end:] != ["arrival"] * copies:
                    continue
                if not set(roles[first:end]) <= allowed:
                    continue
            if visit_summary.matches([old, *new], data, option):
                return previous
    return None


def booking_reminder(error, vote, data):
    """The single-date check can only be replaced by a fully checked pair."""
    if vote.get("visit_readback") is not None:
        return visit_summary.readback(vote, data)
    if not visit_summary.reviewed(vote, data) or not vote.get("clock_roles"):
        return None
    original = normalize("NFKC", data["proposal"]["message"])
    text = visit_summary.numeric_dates(original)
    if error != _DATE_ERROR and (
        not error
        or text == original
        or error != confirmation_error(original, data["conditional"])
        or confirmation_error(text, data["conditional"]) != _DATE_ERROR
    ):
        return None
    return _two_visits(text, data["conditional"], data, vote["clock_roles"])


def _dated_offer(text, slots, data):
    """Check the clocks tied to each date before asking about their meaning."""
    if has_marker(text) or _ambiguous(text, None):
        return []
    dates = _offer_dates(text, slots, data)
    if len(dates) != 2:
        return []
    if (
        len(slots) == 1
        and any(role == "current" for _, role in dates)
        and ((data.get("reading") or {}).get("agenda") or {}).get("subject") == "self"
        and _two_visits(visit_summary.numeric_dates(text), slots[0], data)
    ):
        prior = ["previous"] * (len(_times(text)) - 1)
        return prior + ["arrival"] if dates[0][1] == "current" else ["arrival", *prior]
    boundary = text.find(dates[1][0], text.index(dates[0][0]) + len(dates[0][0]))
    leading = _times(text[: text.index(dates[0][0])])
    if boundary < 0 or (
        leading
        and (dates[0][1] != "requested" or leading != [data["result"].get("requested_start")])
    ):
        return []
    starts = [o.get("arrival") for o in slots]
    roles = []
    for part, (_, role) in zip((text[:boundary], text[boundary:]), dates, strict=True):
        clocks = _times(part)
        if role == "destination":
            if clocks != starts or not _arrival_scope(part, slots[0]["stages"]):
                return []
            roles += ["arrival"] * len(starts)
        elif role == "requested":
            if clocks and clocks != [data["result"]["requested_start"]]:
                return []
            roles += ["unmatched"] * len(clocks)
        elif clocks:
            return []
    return roles


def move_labels(data):
    result = data.get("result") or {}
    proposal = data.get("proposal") or {}
    shown = proposal.get("shown") or []
    if not shown and proposal.get("message") and (record := _recorded_move(data)):
        original, visit = record
        return _date_bindings(normalize("NFKC", proposal["message"]), visit["day"], original)
    if result.get("kind") != "options" or not shown:
        return []
    candidates = [o for o in result.get("options", []) if o.get("id") in shown]
    if len(candidates) != len(shown):
        return []
    return _offer_dates(normalize("NFKC", proposal["message"]), candidates, data)


def _render(
    message,
    slots,
    *,
    original,
    limits=None,
    offer=False,
    require_arrival=False,
    partial=False,
    structured_stages=False,
):
    """Bind one calendar assertion and verify the complete, visible result."""
    normalized = normalize("NFKC", message)
    literal = _times(normalized)
    stages = slots[0].get("stages", [])
    if literal:
        # Only the previous structured fallback explicitly allows the arrival
        # to be repeated before the complete, selected itinerary.
        intro, token, rest = normalized.partition(_STEPS)
        if not (
            structured_stages
            and token
            and not has_marker(intro + rest)
            and stages
            and literal == _times(intro) == [stages[0].get("at")]
            and _arrival_scope(intro, stages)
        ):
            return message, _TIME_ERROR
    mixed = offer and _date_bindings(normalized, slots[0].get("day"), original)
    if not mixed and _ambiguous(normalized, slots[0].get("day")):
        return message, _DATE_ERROR
    rendered = slot_facts.expand(
        message,
        slots,
        original=original,
        limits=limits or {},
        offer=offer,
        require_arrival=require_arrival,
        partial=partial,
    )
    if not rendered:
        return message, _TIME_ERROR
    expanded, evidence = rendered
    visible = normalize("NFKC", expanded)
    expected = [*literal, *(t for t, _ in evidence)]
    if has_marker(visible) or _times(visible) != expected or _ambiguous(visible, None):
        return expanded, _TIME_ERROR
    if "[[anterior]]" in message:
        for clause, (_, day) in zip(_clock_clauses(visible), evidence, strict=True):
            if _ambiguous(clause, day):
                return expanded, _DATE_ERROR
    elif not mixed and _ambiguous(visible, slots[0].get("day")):
        return expanded, _DATE_ERROR
    # Separate clocks must not suggest a choice between parts of one visit.
    between = message[message.index("[[") : message.rindex("]]")]
    if len(evidence) > 1 and _ALTERNATIVES.intersection(_words(between).split()):
        return expanded, _SCOPE_ERROR
    for token in ("[[inicio]]", "[[anterior]]", _TOKEN):
        if token not in message:
            continue
        start = original["start"] if token == "[[anterior]]" else stages[0]["at"]
        if not _arrival_scope(normalized.replace(token, start), stages):
            return expanded, _SCOPE_ERROR
    for index, stage in enumerate(stages, 1):
        token = _STEPS if _STEPS in normalized and index == len(stages) else f"[[etapa:{index}]]"
        _, found, suffix = normalized.partition(token)
        if found and not _professional_matches(suffix.partition("[[")[0].rstrip(), stage):
            return expanded, _SCOPE_ERROR
    return expanded, None


def bind_confirmation(message, option, result=None, *, visits=()):
    """Return the pre-write or receipt message to review, never an unbound reference."""
    if has_marker(message):
        return _render(message, [option], original=_original(option, result, visits))
    return message, confirmation_error(message, option, result, visits=visits)


def confirmation_error(message, option, result=None, *, visits=(), authored=None):
    """Pre-write confirmation, or post-write report of the same transaction."""
    if authored and has_marker(authored):
        # Rebuild from the independent review's source. Never infer a role
        # from a matching number in the already rendered customer message.
        bound, error = bind_confirmation(authored, option, result, visits=visits)
        return error or (_TIME_ERROR if bound != message else None)
    message = normalize("NFKC", message)
    if has_marker(message):
        return _DATE_ERROR
    times = _times(message)
    stages = option.get("stages", [])
    start = option.get("arrival") or (stages and stages[0].get("at"))
    old = _original(option, result, visits)
    if option.get("action") == "reschedule" and times == [old.get("start"), start]:
        origin, destination = _clock_clauses(message)
        if _ambiguous(origin, old.get("day")) or _ambiguous(destination, option.get("day")):
            return _DATE_ERROR
        if not _arrival_scope(origin, stages) or not _arrival_scope(destination, stages):
            return _SCOPE_ERROR
        return None
    if _ambiguous(message, option.get("day")):
        return _DATE_ERROR
    if not times:
        return None
    if times == [start] or _interval(message, times, start, option.get("finish")):
        return None if _arrival_scope(message, stages) else _SCOPE_ERROR
    if _stage_detail(message, times, stages, start):
        return None
    return "A hora comunicada não confere com a visita escolhida."


def _receipt(last):
    slot = last.get("slot") or {}
    items = last.get("remaining_stages") or slot.get("stages", ())
    stages = [dict(stage, at=slot_facts.clock(stage.get("at"))) for stage in items]
    return dict(slot, stages=stages, finish=last.get("finish"), action=last.get("completed"))


def _list_times(message, visits):
    """One explicit arrival per record. Dates can identify records in any order."""
    markers = list(re.finditer(r"\[\[inicio(?::([1-9]\d?))?\]\]", message))
    if len(markers) != len(visits) or _times(message) or len(visits) < 2:
        return message, _TIME_ERROR
    # Probe with neutral clocks so dates can be checked in their local clauses.
    pieces = []
    at = 0
    for marker in markers:
        pieces.append(message[at : marker.start()])
        at = marker.end()
    pieces.append(message[at:])
    probe = "00h".join(pieces)
    if has_marker(probe) or len(_times(probe)) != len(markers):
        return message, _TIME_ERROR
    used = set()
    text = pieces[0]
    for i, (marker, clause) in enumerate(zip(markers, _clock_clauses(probe), strict=True)):
        index = marker[1]
        candidates = [
            j
            for j, visit in enumerate(visits)
            if (not index or int(index) == j + 1)
            and visit.get("day")
            and visit.get("stages")
            and not _ambiguous(clause, visit["day"])
        ]
        if len(candidates) != 1 or candidates[0] in used:
            return message, _TIME_ERROR
        picked = candidates[0]
        used.add(picked)
        at = slot_facts.clock(visits[picked]["stages"][0].get("at"))
        if not at or confirmation_error(clause.replace("00h", at), visits[picked]):
            return message, _TIME_ERROR
        text += slot_facts.hour(at) + pieces[i + 1]
    if not _matches_visits(normalize("NFKC", text), visits):
        return message, _TIME_ERROR
    return text, None


def _itinerary_parts(message, old, visit, *, marker):
    """Only a separately dated sentence can describe the replaced visit."""
    for boundary in re.finditer(r"[.!?;\n]", message):
        left, right = message[: boundary.end()], message[boundary.end() :]
        for previous, current, first in ((left, right, False), (right, left, True)):
            if (
                _times(previous)
                or has_marker(previous)
                or not _DATE_LABEL.search(previous)
                or _ambiguous(previous, old["day"])
                or _ambiguous(current, visit["day"])
            ):
                continue
            if marker:
                if not _DATE_LABEL.search(current):
                    label = date.fromisoformat(visit["day"]).strftime("%d/%m/%Y")
                    current = current.replace(_STEPS, label + ", " + _STEPS)
                current, error = bind_confirmation(current, visit)
                if error:
                    continue
            if not _date_bindings(previous + " " + current, visit["day"], old):
                continue
            return (current + previous if first else previous + current), current
    return None


def _move_details(message, result, agenda):
    """Bind a separate explanation of the old date to the current itinerary."""
    if slot_facts.references(message) != ["etapas"] or _times(message):
        return None
    record = _recorded_move(dict(result=result, agenda=agenda))
    if not record:
        return None
    parts = _itinerary_parts(message, *record, marker=True)
    return parts[0] if parts else None


def _bind_report(message, shown, result, agenda):
    """An explicit check, a live receipt, or a single visit. Never guess among visits."""
    kind = result.get("kind")
    if kind == "check":
        options = result.get("options") or []
        if len(options) == 1 and shown == [options[0]["id"]]:
            return bind_confirmation(message, options[0])
    elif not shown:
        if kind == "receipt":
            return bind_confirmation(message, _receipt(result), result)
        if not result or kind == "list":
            visits = (result or agenda).get("visits") or []
            last = None if result else agenda.get("last_operation")
            if last and ("[[anterior]]" in message or last.get("receipt_reported") is False):
                return bind_confirmation(message, _receipt(last), last)
            if len(visits) > 1:
                return _list_times(message, visits)
            if len(visits) == 1:
                if expanded := _move_details(message, result, agenda):
                    return expanded, None
                return bind_confirmation(message, visits[0])
            if last and not visits:
                return bind_confirmation(message, _receipt(last), last)
    return message, _TIME_ERROR


def _comparison(groups, ids):
    # Separate explanatory calculations from the actual request. The
    # reviewer must still identify exactly which amount was communicated.
    matches = [i for i, g in enumerate(groups) if [x.split(":")[0] for x in g] == ids]
    if len(groups) > 1 and len(matches) == 1:
        return matches[0]
    return None


def _scoped_quote(data, slots, groups):
    ids = [part["id"] for part in slots[0].get("stages", ())]
    job = (data.get("reading") or {}).get("agenda") or {}
    if not ids or job.get("op") != "slots" or job.get("services") != ids:
        return None
    prices = data.get("calculations", data.get("prices")) or []
    target = _comparison(groups, ids)
    if target is None or len(prices) != len(groups):
        return None
    parts = [
        part["service"].removeprefix("service:")
        for part in prices[target].get("parts", ())
        for _ in range(part.get("qty", 1))
    ]
    if parts != ids:
        return None
    return target


def _missed_start(data, slots):
    """A requested start without a match is distinct from an offered arrival."""
    result = data.get("result") or {}
    job = (data.get("reading") or {}).get("agenda") or {}
    start = slot_facts.clock(result.get("requested_start"))
    if (
        result.get("kind") != "options"
        or result.get("exact") is not False
        or not start
        or result.get("team_search_truncated") is not False
        or job.get("op") != "slots"
        or job.get("start") != start
        or not job.get("day")
        or result.get("requested_day") != job["day"]
        or not slots
        or any(s.get("day") != job["day"] for s in slots)
        or any(o.get("arrival") == start for o in result.get("options", ()))
    ):
        return None
    return start


def _withdrawn_mentions(data, times):
    job = (data.get("reading") or {}).get("agenda") or {}
    return [
        start
        for old in (data.get("agenda") or {}).get("unavailable_offers") or ()
        if old.get("day") == job.get("day")
        and old.get("services") == job.get("services")
        and (start := slot_facts.clock(old.get("arrival"))) in times
    ]


def withdrawn_start(data, message=None, slots=None):
    """A previously delivered option can disappear before a fresh, untimed search.

    Only the rechecked agenda proves the loss. Absence from a shortlist proves nothing.
    """
    agenda = data.get("agenda") or {}
    if (
        not agenda.get("unavailable_offers")
        or data.get("effects_denied")
        or data.get("conditional")
    ):
        return None
    result = data.get("result") or {}
    job = (data.get("reading") or {}).get("agenda") or {}
    day, services = job.get("day"), job.get("services")
    if (
        job.get("op") != "slots"
        or job.get("subject") != "self"
        or not day
        or not services
        or job.get("start") is not None
        or result.get("kind") != "options"
        or result.get("requested_day") != day
        or result.get("requested_start") is not None
        or result.get("exact") is not None
        or result.get("team_search_truncated") is not False
    ):
        return None
    options = result.get("options") or []
    if slots is None:
        proposal = data.get("proposal") or {}
        shown = proposal.get("shown") or []
        message = proposal.get("message") or ""
        slots = [s for s in options if s.get("id") in shown]
        if len(slots) != len(shown):
            return None
    text = normalize("NFKC", message)
    if (
        not slots
        or _ambiguous(text, day)
        or any(
            s.get("day") != day
            or s.get("subject") != "self"
            or s.get("action") not in {"book", "reschedule"}
            or [stage.get("id") for stage in s.get("stages", ())] != services
            for s in slots
        )
    ):
        return None
    times = _times(text)
    matches = _withdrawn_mentions(data, times)
    if len(matches) != 1 or times.count(matches[0]) != 1:
        return None
    if any(
        s.get("day") == day and s.get("arrival") == matches[0]
        for s in [*options, *agenda.get("offers", ())]
    ):
        return None
    return matches[0]


def _common_duration(message, slots, roles, vote):
    """Cross-check duration against each offered service and its independent citation."""
    stage = slots[0]["stages"][0]
    if not any(
        c["category"] == "fact" and "service:" + stage["id"] in c["references"]
        for c in vote.get("claims", ())
    ):
        return False
    # An alternative connector must separate arrivals, never turn the
    # duration into a selectable time.
    clock = list(_CLOCK.finditer(message))
    outside = message[: clock[1].start()] if roles[0] == "duration" else message[clock[-2].end() :]
    return "ou" not in _words(outside).split()


def _separate_request(message, starts, data, slots):
    """Remove only proven context, retaining the exact ordered offer."""
    times = _times(message)
    missed = _missed_start(data, slots) or withdrawn_start(data, message, slots)
    roles = ["arrival"] * len(times)
    if missed and times.count(missed) == 1:
        roles[times.index(missed)] = "unmatched"
        limits = data["result"].get("search_limits") or {}
        deadline = slot_facts.clock(limits.get("departure"))
        if (
            deadline
            and deadline != missed
            and deadline not in starts
            and times.count(deadline) == 1
            and data["reading"]["agenda"].get("departure") == deadline
            and all(slot_facts.within_window(slot, limits) for slot in slots)
        ):
            roles[times.index(deadline)] = "limit"
    old = _move_source(slots, data)
    if old and _date_bindings(message, slots[0]["day"], old):
        previous = old["start"]
        if (
            previous != missed
            and previous not in starts
            and times.count(previous) == 1
            and roles[times.index(previous)] == "arrival"
        ):
            i = times.index(previous)
            if _ambiguous(list(_clock_clauses(message))[i], old["day"]):
                return None
            roles[i] = "previous"
    # One catalogue duration can be stated once across a list of
    # alternatives. Each option must independently have that duration.
    durations = {
        _elapsed(slot_facts.clock(s.get("arrival")), slot_facts.clock(s.get("finish")))
        for s in slots
        if len(s.get("stages", ())) == 1
    }
    if (
        (len(starts) > 1 or "unmatched" in roles)
        and len(durations) == 1
        and all(len(s.get("stages", ())) == 1 for s in slots)
        and (duration := next(iter(durations)))
        and duration not in starts
        and times.count(duration) == 1
        and roles[times.index(duration)] == "arrival"
        and times.index(duration) in (0, len(times) - 1)
    ):
        roles[times.index(duration)] = "duration"
    if not ({"unmatched", "duration"} & set(roles)) and not (
        len(starts) > 1 and "previous" in roles
    ):
        return None
    if [t for t, role in zip(times, roles, strict=True) if role == "arrival"] == starts:
        return roles
    return None


def display_ids(message, data):
    """Recover missing display links before review, never pick between matching offers."""
    result = data.get("result") or {}
    if (
        result.get("kind") != "options"
        or result.get("team_search_truncated") is not False
        or ((data.get("reading") or {}).get("agenda") or {}).get("op") != "slots"
        or data.get("effects_denied")
        or has_marker(message)
    ):
        return []
    slots = result.get("options") or []
    times = _times(normalize("NFKC", message))
    if not slots or not times or len({s.get("day") for s in slots}) != 1:
        return []
    if any(s.get("action") != "book" or s.get("subject") != "self" for s in slots):
        return []
    offered = {s.get("arrival"): s["id"] for s in slots}
    if len(offered) != len(slots) or None in offered:
        return []
    missed = (
        result.get("requested_start")
        if result.get("exact") is False
        else withdrawn_start(data, message, slots)
    )
    # A fresh result at the same clock as a withdrawn choice is ambiguous.
    # The author must choose the live ID explicitly in that case.
    if missed in offered or (
        result.get("exact") is None
        and slots[0].get("day") == result.get("requested_day")
        and offered.keys() & set(_withdrawn_mentions(data, times))
    ):
        return []
    ids = [offered[t] for t in times if t in offered]
    if not ids or len(set(ids)) != len(ids):
        return []
    # Unknown literals are never ignored. Require the same separate proof
    # for a duration or an unavailable start as with explicit IDs.
    if any(t != missed and t not in offered for t in times):
        subset = [s for s in slots if s["id"] in ids]
        roles = _separate_request(message, [t for t in times if t in offered], data, subset)
        if not roles or "duration" not in roles:
            return []
    # Reuse the ordinary display check, including the stricter mixed-date review.
    _, error = bind(message, ids, data)
    if error not in (None, _DATES_REVIEW, _REQUEST_REVIEW):
        return []
    return ids


def one_displayed(agenda, shown, message):
    """A follow-up can explicitly select one of several delivered arrivals."""
    previous = agenda.get("last_shown") or []
    if not shown or len(shown) != 1 or shown[0] not in previous:
        return False
    if previous == shown:
        return True
    offered = [o for o in agenda.get("offers", ()) if o.get("id") in previous]
    if len(offered) != len(previous):
        return False
    clocks = review_clocks(message)
    return [o["id"] for o in offered if o.get("arrival") in clocks] == shown


def bind(message, shown, data, *, structured_stages=False):
    """Return exactly the text to audit and a non-overridable problem, if any."""
    result = data.get("result")
    fresh = result is not None and result.get("kind") == "options"
    options = (
        result.get("options", [])
        if result is not None
        else (data.get("agenda") or {}).get("offers", [])
    )
    pool = {o["id"]: o for o in options if o.get("action") in ("book", "reschedule")}
    normalized = normalize("NFKC", message)
    times = _times(normalized)
    markers = has_marker(normalized)
    pending_name = (result or {}).get("kind") == "need_name"
    if not shown or not pool:
        if markers or ((result or {}).get("kind") == "receipt" and result.get("slot")):
            return _bind_report(message, shown, result or {}, data.get("agenda") or {})
        if (fresh or pending_name) and pool and (times or _IMPRECISE.search(normalized)):
            return message, _TIME_ERROR
        return message, None
    if not set(shown) <= pool.keys() or len(set(shown)) != len(shown):
        return message, _TIME_ERROR
    slots = [pool[key] for key in shown]
    mixed = _ambiguous(normalized, slots[0].get("day"))
    if mixed and not (fresh and _offer_dates(normalized, slots, data)):
        # An imprecise time invalidates this draft. It need not veto a separate
        # clock-free alternative for the same options. Never recover a bad date.
        if fresh and not _date_conflict(normalized, slots[0].get("day")):
            return message, _TIME_ERROR
        return message, _DATE_ERROR
    reading = data.get("reading") or {}
    job = reading.get("agenda") or {}
    groups = reading.get("groups") or [
        [
            part["service"].removeprefix("service:")
            for part in price["parts"]
            for _ in range(part.get("qty", 1))
        ]
        for price in data.get("prices") or []
        if price.get("parts")
    ]
    if not fresh and not times and not markers and not groups:
        # A reference to an already delivered choice need not repeat a time.
        return message, None
    stages = slots[0].get("stages", [])
    ids = [s["id"] for s in stages]
    starts = []
    limits = (result or {}).get("search_limits") or {}
    if any(job.get(k) and job[k] != value for k, value in limits.items()):
        return message, _TIME_ERROR
    for slot in slots:
        parts = slot.get("stages", [])
        if (
            not parts
            or [s["id"] for s in parts] != ids
            or slot.get("day") != slots[0].get("day")
            or (fresh and job.get("services") and job["services"] != ids)
        ):
            return message, _SCOPE_ERROR
        start = slot.get("arrival") or parts[0].get("at")
        if not start or parts[0].get("at") != start:
            return message, _TIME_ERROR
        if limits and not slot_facts.within_window(slot, limits):
            return message, _TIME_ERROR
        starts.append(start)

    # A price comparison is not an instruction to reserve every quoted item.
    # A narrower offer has its own explicit line, with no authored scope label.
    partial = any(Counter(k.split(":")[0] for k in group) != Counter(ids) for group in groups)
    if (
        partial
        and fresh
        and reading.get("groups")
        and _TOKEN not in message.splitlines()
        and _scoped_quote(data, slots, groups) is not None
    ):
        partial = False
    if mixed and not _move_source(slots, data):
        if markers and not partial and slot_facts.references(message) == ["vaga"]:
            visible = slot_facts.expand(
                message,
                slots,
                original={},
                limits=limits,
                offer=True,
                require_arrival=True,
                partial=False,
            )
            if not visible:
                return message, _DATE_ERROR
            message = visible[0]
        if not partial and _dated_offer(normalize("NFKC", message), slots, data):
            return message, _DATES_REVIEW
        return message, _DATE_ERROR
    if (
        pending_name
        and len(pool) == 1
        and not times
        and not markers
        and (not reading.get("groups") or not partial)
    ):
        # Revalidating an already chosen slot only to ask for identification.
        # Automatic pricing of its stages is not a new offer.
        return message, None
    if markers:
        # A spare placeholder after a complete sentence adds no slot when
        # the sole visit was already timed. Re-validate the entire visible
        # proposal before audit, including stage labels and service scope.
        if times and len(slots) == 1 and not partial:
            body, token, rest = message.partition(_TOKEN)
            if (
                token
                and not has_marker(body)
                and not rest.strip()
                and body[-1:].isspace()
                and body.rstrip().endswith((".", "?", "!"))
            ):
                return bind(body.rstrip(), shown, data)
        # Expand references first, then apply the complete literal check.
        # The author can mix inserted endpoints and typed facts. Neither
        # inserting a valid time nor a matching duration certifies the rest.
        if (
            times
            and not partial
            and (len(slots) == 1 or slot_facts.references(message) == ["vaga"])
            and set(slot_facts.references(message)) <= {"inicio", "vaga", "saida"}
        ):
            rendered = slot_facts.expand(
                message,
                slots,
                original={},
                limits=limits,
                offer=True,
                require_arrival=True,
                partial=False,
            )
            if rendered and not has_marker(rendered[0]):
                visible, inserted = rendered
                if Counter(review_clocks(visible)) != Counter(times) + Counter(
                    t for t, _ in inserted
                ):
                    return visible, _TIME_ERROR
                return bind(visible, shown, data)
        first = slots[0]
        named = [
            dict(s, service=s.get("service") or (data.get("service:" + s["id"]) or {}).get("name"))
            for s in stages
        ]
        return _render(
            message,
            [dict(first, stages=named), *slots[1:]],
            original=_original(first, None, (data.get("agenda") or {}).get("visits", ())),
            limits=limits,
            offer=True,
            require_arrival=fresh or pending_name,
            partial=partial,
            structured_stages=structured_stages,
        )
    if partial:
        return message, "A cotação e a vaga são diferentes. Use [[vaga]] em linha própria."
    if (
        not fresh
        and not times
        and not markers
        and len(slots) == 1
        and not job
        and shown == (data.get("agenda") or {}).get("last_shown")
    ):
        # A follow-up about price or available time need not repeat the arrival.
        return message, None
    # A direct answer can refer to the customer's one exact request.
    # Selection, date, scope and all clock checks above still apply.
    if fresh and not times and len(slots) == len(pool) == 1:
        customer = data.get("customer") or ""
        day = slots[0].get("day")
        if (
            day
            and job.get("op") == "slots"
            and job.get("subject") == "self"
            and slots[0].get("action") == "book"
            and slots[0].get("subject") == "self"
            and job.get("services") == ids
            and result.get("exact") is True
            and job.get("day") == day == result.get("requested_day")
            and job.get("start") == starts[0] == result.get("requested_start")
            and review_clocks(customer) == starts
            and not _ambiguous(customer, day)
        ):
            return message, _EXACT_REVIEW
    if times == starts or (
        len(slots) == 1 and _interval(normalized, times, starts[0], slots[0].get("finish"))
    ):
        return message, None if _arrival_scope(normalized, stages) else _SCOPE_ERROR
    if (
        not fresh
        and not job
        and result is None
        and len(slots) == 1
        and _first_pair(normalized, slots[0])
    ):
        return message, _FIRST_REVIEW
    if fresh and _separate_request(normalized, starts, data, slots):
        return message, _REQUEST_REVIEW
    # Reporting a previously offered finish is not a new search. Approval
    # depends on the auditor independently confirming the customer's request.
    if (
        result is None
        and not job
        and len(slots) == 1
        and one_displayed(data.get("agenda") or {}, shown, normalized)
        and times
        and len(times) <= 3
    ):
        if slots[0].get("finish") in times:
            return message, _FINISH_REVIEW
        if len(times) <= 2 and set(times).intersection(_limits(data, slots)):
            return message, _LIMIT_REVIEW
    # One complete itinerary can be explained on first display or later.
    # The second stage is never a separate selectable arrival.
    complete_search = fresh and job.get("op") == "slots" and job.get("services") == ids
    followup = result is None and not job
    if (
        (complete_search or followup)
        and len(slots) == 1
        and _stage_detail(normalized, times, stages, starts[0])
    ):
        return message, None
    # A duration, deadline and end are distinct facts even if they use
    # the same notation as an arrival. The auditor must explain every one.
    if fresh and len(times) > len(starts) and all(t in times for t in starts):
        extra = Counter(times) - Counter(starts)
        facts = _endpoints(slots, starts, limits)
        if len(slots) == 1:
            original = _original(slots[0], None, (data.get("agenda") or {}).get("visits", ()))
            facts["previous"] = original.get("start")
        if not facts.get("limit"):
            possible = _limits(data, slots)
            if len(possible) == 1:
                facts["limit"] = next(iter(possible))
            elif len(set(extra).intersection(possible)) == 1:
                facts["limit"] = next(iter(set(extra).intersection(possible)))
        if len(slots) == 1:
            # A single repeated arrival can frame a detailed answer, not
            # create another opening. Keep all clock positions for review.
            facts["restatement"] = starts[0]
            if _move_clocks(normalized, slots[0], data):
                return message, _WINDOW_REVIEW
        if extra <= Counter(facts.values()):
            return message, _WINDOW_REVIEW
    return message, _TIME_ERROR


def deadline_margins(result):
    """Minutes left at the requested deadline, including zero for an exact finish."""
    deadline = slot_facts.clock((result.get("search_limits") or {}).get("departure"))
    if result.get("kind") != "options" or not deadline:
        return {}

    def minutes(clock):
        return int(clock[:2]) * 60 + int(clock[3:])

    return {
        o["id"]: minutes(deadline) - minutes(end)
        for o in result.get("options", ())
        if (end := slot_facts.clock(o.get("finish")))
    }


def weekdays(options):
    """Give both speakers the calendar, including dates outside the current week."""
    return {
        o["day"]: WEEKDAYS[date.fromisoformat(o["day"]).weekday()] for o in options if o.get("day")
    }


def itinerary(parts, shown, data):
    """A fallback with the author's own service labels and verified clocks only."""
    result = (data or {}).get("result") or {}
    options = [o for o in result.get("options", ()) if o.get("id") in shown]
    if result.get("kind") != "options" or len(options) != 1 or len(shown) != 1:
        return ""
    stages = options[0].get("stages") or []
    if len(stages) < 2 or len(parts) != len(stages) + 1:
        return ""
    fragments = [part.strip() for part in parts]
    if any(has_marker(s) or review_clocks(s) for s in fragments):
        return ""
    text = fragments[0]
    for stage, following in zip(stages, fragments[1:], strict=True):
        time = slot_facts.clock(stage.get("at"))
        if not time or following[:1].isdigit():
            return ""
        text = (text + " " + slot_facts.hour(time)).lstrip()
        if following:
            text += ("" if following[0] in ".,?!…" else " ") + following
    if not _stage_detail(text, _times(text), stages, stages[0]["at"]):
        return ""
    return text


def alternative(text, shown, data, problem):
    """Before review only, try another wording by the same author for the same slots."""
    if (
        problem not in (_TIME_ERROR, _SCOPE_ERROR)
        or not shown
        or (data.get("result") or {}).get("kind") != "options"
        or (has_marker(text) and text.count(_TOKEN) + text.count(_STEPS) != 1)
        or (not has_marker(text) and not _times(text))
        or (_TOKEN in text and _times(normalize("NFKC", text)))
    ):
        return None
    bound, error = bind(text, shown, data, structured_stages=_STEPS in text)
    if not error and "[[" not in bound and "]]" not in bound:
        return bound


_FIRST_REVIEW = "Confira o início pedido e a primeira chegada comprovada depois dele."
_EXACT_REVIEW = "Confira se a fala oferece a única opção exata pedida pela cliente."
_DATES_REVIEW = "Confira as duas datas e a função de cada horário na consulta."
_LIMIT_REVIEW = "Confira a margem da opção entregue em relação ao compromisso citado."
_UNASKED_END = (
    "A cliente não pediu o horário de término. Se quer saber se dá tempo, "
    "compare o fim com o compromisso e responda diretamente sem informar a hora "
    "exata da saída. Ao retomar a oferta use seu ID em shown."
)
_FINISH_REVIEW = "Confira o término pedido para a única opção apresentada."
_REQUEST_REVIEW = "Confira a chegada sem encaixe e as alternativas encontradas."
_WINDOW_REVIEW = "Confira início, duração, término e prazo da cliente."


def _elapsed(start, finish):
    if not start or not finish or finish <= start:
        return None

    def minutes(t):
        return int(t[:2]) * 60 + int(t[3:])

    h, m = divmod(minutes(finish) - minutes(start), 60)
    return f"{h:02}:{m:02}"


def _endpoints(slots, starts, limits):
    deadline = limits.get("departure")
    endpoints = {"limit": deadline}
    if len(slots) == 1:
        finish = slot_facts.clock(slots[0].get("finish"))
        endpoints.update(departure=finish, duration=_elapsed(starts[0], finish))
    return endpoints


def _limits(evidence, slots):
    """A user clock is only a candidate. It still needs an independent role and citation."""
    if not slots or not all(slot_facts.clock(s.get("finish")) for s in slots):
        return {}
    latest = max(s["finish"] for s in slots)
    sources = {}
    for key, value in evidence.items():
        if key == "customer" and isinstance(value, str):
            text = value
        elif re.fullmatch(r"h\d+", key) and isinstance(value, dict) and value.get("role") == "user":
            text = value.get("content") or ""
        else:
            continue
        for t in review_clocks(text):
            if slot_facts.clock(t) and t >= latest:
                sources.setdefault(t, set()).add(key)
    return sources


def _offer_scope(vote, evidence):
    shown = (evidence.get("proposal") or {}).get("shown") or []
    result = evidence.get("result") or {}
    groups = (evidence.get("reading") or {}).get("groups") or []
    if result.get("kind") != "options" or not shown or len(groups) < 2:
        return None
    if _TOKEN in (evidence.get("authored") or "").splitlines():
        return None
    slots = [s for s in result.get("options", []) if s.get("id") in shown]
    if not slots:
        return None
    idx = _scoped_quote(evidence, slots, groups)
    if idx is None:
        return None
    if vote.get("quoted") != [idx] or not any(
        c["category"] == "price" and "prices" in c["references"] for c in vote.get("claims", ())
    ):
        return _SCOPE_ERROR
    return None


def _separate_limit(text, roles, shown, result):
    """An alternative must connect two actual arrivals, never the customer's limit."""
    # A question in a separate sentence without any time cannot
    # turn a departure or a deadline into an alternative arrival.
    clocks = list(_CLOCK.finditer(text))
    if not clocks:
        return False
    end = re.search(r"[.!?;\n]", text[clocks[-1].end() :])
    if end:
        text = text[: clocks[-1].end() + end.start()]
    if not _ALTERNATIVES.intersection(_words(text).split()):
        return True
    arrivals = ["arrival"] * len(shown)
    margins = deadline_margins(result)
    contextual = [role for role in roles if role != "unmatched"]
    if (
        len(shown) < 2
        or contextual not in ([*arrivals, "limit"], ["limit", *arrivals])
        or not all(key in margins and margins[key] >= 0 for key in shown)
    ):
        return False
    first = roles.index("arrival")
    last = first + len(shown) - 1
    if roles[first : last + 1] != arrivals:
        return False
    outside = text[: clocks[first].start()] + " " + text[clocks[last].end() :]
    return "ou" not in _words(outside).split()


def _first_pair(text, slot):
    start = slot_facts.clock(slot.get("arrival"))
    before = slot_facts.clock(slot.get("first_after"))
    return (
        before
        and start
        and before < start
        and sorted(_times(text)) == [before, start]
        and not _ALTERNATIVES.intersection(_words(text).split())
        and not _ambiguous(text, slot.get("day"))
    )


def _withdrawal_cited(vote):
    claims = vote.get("claims", ())
    return (
        not vote.get("booking_claim")
        and any(c["category"] == "search_result" and "agenda" in c["references"] for c in claims)
        and any(c["category"] == "appointment_slot" and "result" in c["references"] for c in claims)
    )


def prior_search(vote, data, refs):
    """An agenda citation can prove a withdrawn option or an earlier search bound."""
    if "agenda" not in refs or data.get("effects_denied"):
        return False
    if data.get("result"):
        # A withdrawal may cite agenda alone. The alternatives still need their
        # own proof from result, and every clock must pass the ordinary review.
        start = withdrawn_start(data)
        if not start or not _withdrawal_cited(vote):
            return False
        roles = vote.get("clock_roles") or []
        times = review_clocks(data["proposal"]["message"])
        return len(roles) == len(times) and roles[times.index(start)] == "unmatched"
    proposal = data["proposal"]
    agenda = data.get("agenda") or {}
    choices = [o for o in agenda.get("offers", ()) if [o["id"]] == proposal["shown"]]
    if len(choices) != 1 or not any(
        c["category"] == "appointment_slot" and "agenda" in c["references"]
        for c in vote.get("claims", ())
    ):
        return False
    slot = choices[0]
    if slot.get("id") not in (agenda.get("last_shown") or agenda.get("prior_display") or ()):
        return False
    text = normalize("NFKC", proposal["message"])
    if _first_pair(text, slot):
        roles = ["arrival" if t == slot["arrival"] else "limit" for t in _times(text)]
        return (
            roles == vote.get("clock_roles")
            and slot["first_after"] in review_clocks(data.get("customer") or "")
            and "customer" in vote.get("references", ())
        )
    return (
        bool(slot.get("first_after") or slot.get("last_of_day") or slot.get("last_in_window"))
        and _times(text) == [slot.get("arrival")]
        and vote.get("clock_roles") == ["arrival"]
    )


_MINUTES = re.compile(r"(?<![\d:h])\b(\d{1,4})\s*min(?:uto)?s?\b", re.I)


def minute_labels(data):
    """Index standalone minute quantities for one proposed visit, not parts of 1h30."""
    option = data.get("conditional") or {}
    if option.get("action") != "book" or len(option.get("stages", [])) != 1:
        return []
    text = normalize("NFKC", (data.get("proposal") or {}).get("message") or "")
    return [m[0] for m in _MINUTES.finditer(_CLOCK.sub(" ", text))]


def _check_minutes(data, vote):
    labels = minute_labels(data)
    if not labels:
        return True
    roles = vote.get("minute_roles") or []
    if len(labels) != len(roles):
        return False
    option = data["conditional"]
    elapsed = _elapsed(
        slot_facts.clock(option.get("arrival")), slot_facts.clock(option.get("finish"))
    )
    for label, role in zip(labels, roles, strict=True):
        if role == "other":
            continue
        if role != "duration" or not elapsed:
            return False
        hours, minutes = divmod(int(_MINUTES.fullmatch(label)[1]), 60)
        if elapsed != f"{hours:02}:{minutes:02}":
            return False
    return True


def _duration_confirmation(error, vote, evidence):
    selected = evidence.get("conditional") or {}
    if not selected or selected.get("action") != "book" or len(selected.get("stages", ())) != 1:
        return False
    roles = vote.get("clock_roles") or []
    if sorted(roles) != ["arrival", "duration"] or vote.get("booking_claim") != "book":
        return False
    text = normalize("NFKC", evidence["proposal"]["message"])
    times = _times(text)
    start = slot_facts.clock(selected.get("arrival"))
    finish = slot_facts.clock(selected.get("finish"))
    stage = selected["stages"][0]
    return (
        error == confirmation_error(text, selected)
        and not has_marker(text)
        and not _ambiguous(visit_summary.numeric_dates(text), selected.get("day"))
        and not _ALTERNATIVES.intersection(_words(text).split())
        and len(times) == 2
        and start
        and start == stage.get("at")
        and times[roles.index("arrival")] == start
        and times[roles.index("duration")] == _elapsed(start, finish)
        and any(
            "service:" + stage["id"] in c["references"]
            for c in vote["claims"]
            if c["category"] == "fact"
        )
        and any(
            c["category"] == "operation" and "conditional" in c["references"]
            for c in vote["claims"]
        )
    )


def review_offer(error, vote, evidence):
    """Verify the reviewer's semantic labels against facts from the selected results."""
    if scope_error := _offer_scope(vote, evidence):
        return scope_error
    dates = move_labels(evidence)
    if dates and vote.get("date_roles") != [role for _, role in dates]:
        # Existing records can carry one vote per literal rather than per
        # expression. All of the weekday/date components must still agree.
        expanded = [role for literal, role in dates for _ in _DATE_LABEL.finditer(literal)]
        if vote.get("date_roles") != expanded:
            return _DATE_ERROR
    if vote.get("finish_requested") is False and "departure" in (vote.get("clock_roles") or []):
        return _UNASKED_END
    if not _check_minutes(evidence, vote):
        return _WINDOW_REVIEW
    if error and _duration_confirmation(error, vote, evidence):
        return None
    if error == _EXACT_REVIEW:
        if "customer" in vote.get("references", ()) and any(
            c["category"] == "appointment_slot" and "result" in c["references"]
            for c in vote.get("claims", ())
        ):
            return None
        return error
    if error == _FIRST_REVIEW:
        return None if prior_search(vote, evidence, vote.get("references", ())) else error
    if error in (_FINISH_REVIEW, _LIMIT_REVIEW):
        agenda = evidence.get("agenda") or {}
        proposal = evidence["proposal"]
        options = [o for o in agenda.get("offers", ()) if o.get("id") in proposal["shown"]]
        if (
            not evidence.get("result")
            and len(options) == 1
            and one_displayed(agenda, proposal["shown"], proposal["message"])
            and any(
                c["category"] == "appointment_slot" and "agenda" in c["references"]
                for c in vote.get("claims", ())
            )
            and _verified_report(proposal["message"], options[0], vote, evidence)
        ):
            return None
        return error
    if error not in (_WINDOW_REVIEW, _REQUEST_REVIEW, _DATES_REVIEW):
        return error
    result = evidence.get("result") or {}
    proposal = evidence["proposal"]
    text = normalize("NFKC", proposal["message"])
    clocks = _times(text)
    roles = vote.get("clock_roles") or []
    pool = {o["id"]: o for o in result.get("options", [])}
    shown = proposal.get("shown") or []
    if (
        result.get("kind") != "options"
        or not shown
        or not set(shown) <= pool.keys()
        or len(clocks) != len(roles)
        or (error == _WINDOW_REVIEW and not _separate_limit(text, roles, shown, result))
        or not any(
            c["category"] in {"availability", "appointment_slot"} and "result" in c["references"]
            for c in vote.get("claims", ())
        )
    ):
        return error
    slots = [pool[k] for k in shown]
    starts = [s.get("arrival") or s["stages"][0]["at"] for s in slots]
    if error == _DATES_REVIEW:
        expected = _dated_offer(text, slots, evidence)
        # Prior recordings label the start of either visit as an arrival.
        # _dated_offer has already paired each clock with its verified visit.
        legacy = ["arrival" if role == "previous" else role for role in expected]
        if not dates or not roles or roles not in (expected, legacy):
            return error
        context = "requested" in (r for _, r in dates)
        categories = {"search_result"} if context else {"continuity", "visit_status"}
        key = "result" if context else "agenda"
        if not context and len(roles) > len(slots):
            categories = {"visit_status"}
        if not any(
            c["category"] in categories and key in c["references"] for c in vote.get("claims", ())
        ):
            return error
        return None
    if error == _REQUEST_REVIEW:
        if "unmatched" in roles:
            if result.get("exact") is None:
                if not _withdrawal_cited(vote):
                    return error
            elif not any(
                c["category"] == "search_result" and "result" in c["references"]
                for c in vote.get("claims", ())
            ):
                return error
        if (
            roles != _separate_request(text, starts, evidence, slots)
            or ("limit" in roles and not _separate_limit(text, roles, shown, result))
            or ("previous" in roles and "agenda" not in vote.get("references", ()))
            or ("duration" in roles and not _common_duration(text, slots, roles, vote))
            or any(
                role == "arrival" and not _arrival_scope(clause, slots[0]["stages"])
                for role, clause in zip(roles, _clock_clauses(text), strict=True)
            )
        ):
            return error
        return None
    endpoints = _endpoints(slots, starts, result.get("search_limits") or {})
    references = set(vote.get("references") or [])
    if not endpoints.get("limit") and roles.count("limit") == 1:
        t = clocks[roles.index("limit")]
        if _limits(evidence, slots).get(t, set()) & references:
            endpoints["limit"] = t
    old = _original(slots[0], None, (evidence.get("agenda") or {}).get("visits", ()))
    if len(slots) == 1 and old and "agenda" in references:
        if dates and roles:
            bound = _move_clocks(text, slots[0], evidence)
            if roles == bound:
                return None
            # A move that keeps the same arrival has two true arrivals. Both
            # dates and the old/new clock positions must be independently proven.
            if (
                roles == ["arrival", "arrival"]
                and sorted(bound) == ["arrival", "previous"]
                and starts[0] == old["start"]
                and clocks == starts * 2
                and any(
                    c["category"] == "visit_status" and "agenda" in c["references"]
                    for c in vote.get("claims", ())
                )
            ):
                return None
        endpoints["previous"] = old["start"]
    arrivals = []
    for t, role, clause in zip(clocks, roles, _clock_clauses(text), strict=True):
        if role == "previous" and (not old or _ambiguous(clause, old["day"])):
            return error
        if dates and role == "arrival" and _ambiguous(clause, slots[0].get("day")):
            return error
        if role == "arrival":
            if not _arrival_scope(clause, slots[0]["stages"]):
                return error
            arrivals.append(t)
        elif t != endpoints.pop(role, None):
            return error
    if len(starts) == 1 and arrivals == starts * 2:
        return None
    return None if starts == arrivals else error


def clock_labels(message):
    return [m[0] for m in _CLOCK.finditer(normalize("NFKC", message))]


def review_clocks(message):
    return _times(normalize("NFKC", message))


def departure_error(authored, vote):
    if "[[saida]]" not in authored:
        if (
            slot_facts.references(authored) in (["inicio"], ["vaga"])
            and not review_clocks(authored)
            and "departure" in (vote.get("clock_roles") or [])
        ):
            return _TIME_ERROR
        return None
    # Only endpoint markers may accompany [[saida]]. The literal check
    # accounts for the typed clocks. Check the positions of inserted ones.
    roles = vote.get("clock_roles") or []
    remaining = authored
    index = 0
    for part in slot_facts.references(authored):
        before, _, remaining = remaining.partition(f"[[{part}]]")
        index += len(review_clocks(before))
        expected = "departure" if part == "saida" else "arrival"
        if index >= len(roles) or roles[index] != expected:
            return _TIME_ERROR
        index += 1
    if index + len(review_clocks(remaining)) != len(roles):
        return "Distinga o início do término solicitado no texto final."
    return None


def _verified_report(message, visit, vote, evidence=None):
    """A single live visit. Let the reviewer interpret the roles, not a phrase list."""
    roles = vote.get("clock_roles")
    clocks = _times(normalize("NFKC", message))
    if not roles or len(roles) != len(clocks):
        return False
    endpoints = [role for role in roles if role != "limit"]
    if evidence and "departure" not in roles:
        # A deadline may coincide with the finish. Its meaning comes from
        # the reviewer, its value from the customer's own cited words.
        if "limit" not in roles or endpoints not in ([], ["arrival"]):
            return False
    elif (
        endpoints not in (["departure"], ["departure", "arrival"], ["arrival", "departure"])
        or evidence
        and vote.get("finish_requested") is not True
    ):
        return False
    if "limit" in roles:
        if not evidence or roles.count("limit") != 1:
            return False
        deadline = clocks[roles.index("limit")]
        if (
            not _limits(evidence, [visit])
            .get(deadline, set())
            .intersection(vote.get("references") or ())
        ):
            return False
    stages = visit.get("stages") or []
    start = stages and slot_facts.clock(stages[0].get("at"))
    end = slot_facts.clock(visit.get("finish"))
    if not start or not end or start >= end or not visit.get("day"):
        return False
    text = normalize("NFKC", message)
    if _ambiguous(text, visit["day"]) or _ALTERNATIVES.intersection(_words(text).split()):
        return False
    if [t for t, r in zip(clocks, roles, strict=True) if r != "limit"] != [
        start if r == "arrival" else end for r in endpoints
    ]:
        return False
    return all(
        role != "arrival" or _arrival_scope(clause, stages)
        for role, clause in zip(roles, _clock_clauses(text), strict=True)
    )


def _move_report(text, vote, evidence):
    record = _recorded_move(evidence)
    if not record or has_marker(text):
        return False
    old, current = record
    dates = _date_bindings(text, current["day"], old)
    if not dates or vote.get("date_roles") != [role for _, role in dates]:
        return False
    claims = vote.get("claims", ())
    if not (
        any(c["category"] == "operation" and "agenda" in c["references"] for c in claims)
        and any(
            c["category"] == "visit_status"
            and ("result" if evidence.get("result") else "agenda") in c["references"]
            for c in claims
        )
    ):
        return False
    # Assign each time to its own dated sentence. The earlier date is
    # allowed to appear alone when the customer asks if it was replaced.
    roles = vote.get("clock_roles") or []
    authored = evidence.get("authored")
    if (
        authored
        and has_marker(authored)
        and _move_details(authored, evidence.get("result") or {}, evidence["agenda"]) != text
    ):
        return False
    stages = current["stages"]
    if len(stages) > 1 and roles == ["arrival"] * len(stages):
        parts = _itinerary_parts(text, old, current, marker=False)
        if not parts:
            return False
        if vote.get("stage_ids") is not None:
            return _attributed_stages(parts[1], stages, vote)
        return _stage_detail(parts[1], _times(text), stages, stages[0]["at"])
    if roles not in ([], ["arrival"], ["previous", "arrival"], ["arrival", "previous"]):
        return False
    clauses = list(_clock_clauses(text))
    if len(clauses) != len(roles):
        return False
    for part, role in zip(clauses, roles, strict=True):
        before = role == "previous"
        day = old["day"] if before else current["day"]
        clock = old.get("start") if before else current["stages"][0]["at"]
        if _times(part) != [clock] or not _arrival_scope(part, current["stages"]):
            return False
        local = next(t for t in re.split(r"[.!?;\n]", part) if _times(t))
        if _ambiguous(local, day) or not _DATE_LABEL.search(local):
            return False
    return True


def report_error(message, vote, evidence):
    """Compare read-only reports to current visits, not to previous chat text."""
    if evidence.get("conditional") or evidence["proposal"]["shown"]:
        return None
    result = evidence.get("result") or {}
    agenda = evidence.get("agenda") or {}
    source = result if result.get("kind") == "list" else agenda
    authored = evidence.get("authored")
    if result.get("kind") == "receipt":
        # Same-turn references were already bound to the selected offer or
        # the receipt itself. A display-only receipt can omit service names.
        return None
    if (
        "departure" in (vote.get("clock_roles") or [])
        and len(review_clocks(message)) == 1
        and not (authored and any(k in authored for k in ("[[saida]]", "[[fim]]")))
    ):
        visits = source.get("visits") or []
        if len(visits) != 1 or not _verified_report(message, visits[0], vote):
            return _TIME_ERROR
    if vote.get("booking_claim") in (None, "reschedule") and _move_report(
        normalize("NFKC", message), vote, evidence
    ):
        return None
    if vote.get("booking_claim") and (last := agenda.get("last_operation")):
        slot = _receipt(last)
        if slot["stages"]:
            return confirmation_error(message, slot, last, authored=authored)
    if source is agenda and not any(
        c["category"] in {"visit_status", "operation"} and "agenda" in c["references"]
        for c in vote.get("claims", ())
    ):
        return _TIME_ERROR if authored and has_marker(authored) else None
    visits = source.get("visits") or []
    if len(visits) == 1:
        if (
            not (authored and has_marker(authored))
            and not vote.get("booking_claim")
            and any(
                c["category"] == "visit_status"
                and ("agenda" if source is agenda else "result") in c["references"]
                for c in vote.get("claims", ())
            )
            and _verified_report(message, visits[0], vote)
        ):
            return None
        return confirmation_error(message, visits[0], authored=authored)
    if authored and has_marker(authored):
        bound, error = _list_times(authored, visits)
        if error or bound != message:
            return _TIME_ERROR
    if visits and not _matches_visits(normalize("NFKC", message), visits):
        return _TIME_ERROR
    return None
