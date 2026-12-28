"""Calendar literals in an outbound proposal. No routing or customer-intent detection."""

import re
from collections import Counter
from datetime import date
from unicodedata import normalize

_CLOCK = re.compile(
    r"(?<!\d)(\d{1,2})\s*(?::\s*(\d{2})h?|h(?:oras?|s)?(?:\s*(\d{2})(?:min)?)?)(?!\w)",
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
    rf"|\b(?:h|horas?)\s+e\s+meia\b|\d(?:h|:\d\d)\s+e\s+(?:meia|{_CARDINAL}|\d+(?![:/]))\b",
    re.I,
)
_DATE = re.compile(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{4}|\d{2}))?\b")
_DAY = re.compile(r"\bdia\s+(\d{1,2})\b", re.I)
_WEEKDAY = re.compile(
    r"\b(segunda|terça|quarta|quinta|sexta|sábado|domingo)\b"
    r"(?:-feira\b|(?=\s*(?:às\b|dia\b|,?\s*\d|[,.!?]|$)))",
    re.I,
)
_WEEK = ("segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo")
_DATE_LABEL = re.compile(rf"{_WEEKDAY.pattern}|(?:\bdia\s+)?{_DATE.pattern}|{_DAY.pattern}", re.I)
_TOKEN = "[[vaga]]"
_STEPS = "[[etapas]]"
_TIME_ERROR = (
    "Confira os inícios em shown, na ordem da fala. Use [[vaga]] uma única vez "
    "para inserir os horários verificados sem repeti-los."
)
_SCOPE_ERROR = "A composição da vaga difere da consulta. Não anuncie esse encaixe."
_DATE_ERROR = "Confira a data e o horário da opção. Use horas em algarismos no formato 24h."


def _times(message):
    return [f"{int(h):02}:{m or other or '00'}" for h, m, other in _CLOCK.findall(message)]


def _ambiguous(message, day):
    if _IMPRECISE.search(message) or (
        not _CLOCK.search(message) and re.search(rf"\bpara as {_CARDINAL}\b", message, re.I)
    ):
        return True
    if not day:
        return False
    expected = date.fromisoformat(day)
    return (
        any(int(d) != expected.day for d in _DAY.findall(message))
        or any(d.casefold() != _WEEK[expected.weekday()] for d in _WEEKDAY.findall(message))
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
        elif re.match(r"\s*(?:do dia|no dia|de |em |na |dia )", gap, re.I):
            middle = len(gap)
        else:
            middle = 0
        end = first.end() + middle
        yield message[left:end]
        left = end
    if clocks:
        yield message[left:]


def _matches_visits(message, visits):
    """Bind each reported clock to a distinct visit, independently of display order."""
    if _ambiguous(message, None):
        return False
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


def _join(values, word):
    return ", ".join(values[:-1]) + f" {word} " + values[-1] if len(values) > 1 else values[0]


def _format(hour):
    h, m = hour.split(":")
    return f"{int(h)}h{m if m != '00' else ''}"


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


def _stage_detail(message, times, stages, start):
    """Match a complete visit with a distinct service label for every clock."""
    if len(times) < 2 or times[0] != start or times != [s.get("at") for s in stages]:
        return False
    labels, aliases = _labels(stages)
    if not labels:
        return False

    clocks = list(_CLOCK.finditer(message))
    suffix = message[clocks[-1].end() :]
    if re.match(r"\s+com\s+", suffix, re.I):
        companion = re.split(r"[,.;!?\n]", suffix, maxsplit=1)[0]
        name = re.sub(r"^com (?:(?:a|o) )?", "", _words(companion))
        if not name or not (_words(stages[-1].get("professional") or "") + " ").startswith(
            name + " "
        ):
            return False
    bounds = [0, *(m.end() for m in clocks)]
    ends = [*(m.start() for m in clocks), len(message)]
    fragments = [_words(message[a:b]) for a, b in zip(bounds, ends, strict=True)]
    if any("ou" in part.split() for part in fragments[1:-1]):
        return False

    # A whole label or its unique short form must end at a label boundary.
    # Matching the head anywhere also accepted another variant or added service.
    def labels_in(part, before_clock):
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

    mentions = [labels_in(part, i < len(clocks)) for i, part in enumerate(fragments)]
    expected = [{label} for label in labels]
    if mentions == [*expected, set()] or mentions == [set(), *expected]:
        return True

    # Clock A, label A; label B, clock B. Require a punctuation boundary
    # and consume both complete labels, without skipping any qualifiers.
    if len(clocks) != 2 or mentions[0] != set() or mentions[-1] != set():
        return False
    middle = message[clocks[0].end() : clocks[1].start()]
    pair = re.split(r"[;.,\n–—]", middle, maxsplit=1)
    alternatives = {"ou", "alternativas", "opções"}
    if len(pair) != 2 or any(alternatives.intersection(part.split()) for part in fragments):
        return False
    left, right = map(_words, pair)
    left = re.sub(r"^(?:(?:começa|começam|fica|ficam|será|serão) )?(?:(?:o|a|os|as) )?", "", left)
    right = re.sub(r"^(?:e )?(?:(?:o|a|os|as) )?", "", right)
    right = re.sub(r" (?:às|as|à|a)$", "", right)
    right = re.sub(r" (?:começa|começam|fica|ficam|será|serão)$", "", right)
    return all(
        name in {label, aliases[label]} for name, label in zip((left, right), labels, strict=True)
    )


def confirmation_error(message, option, result=None, *, visits=()):
    """Pre-write confirmation, or post-write report of the same transaction."""
    message = normalize("NFKC", message)
    if _TOKEN in message or _STEPS in message:
        return _DATE_ERROR
    times = _times(message)
    stages = option.get("stages", [])
    start = option.get("arrival") or (stages and stages[0].get("at"))
    old = (result or {}).get("replaced_slot") or {}
    if not result and option.get("action") == "reschedule" and option.get("visit"):
        # Conditional wording precedes the receipt. Only the exact, versioned
        # source in this owner's calendar can support the original start.
        matches = [v for v in visits if v.get("id") == option["visit"]]
        if len(matches) == 1 and matches[0].get("day") and matches[0].get("stages"):
            old = dict(day=matches[0]["day"], start=matches[0]["stages"][0]["at"])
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
    markers = message.count(_TOKEN) + message.count(_STEPS)
    pending_name = (result or {}).get("kind") == "need_name"
    if not shown or not pool:
        if markers or (
            (fresh or pending_name) and pool and (times or _IMPRECISE.search(normalized))
        ):
            return message, _TIME_ERROR
        return message, None
    if not set(shown) <= pool.keys() or len(set(shown)) != len(shown):
        return message, _TIME_ERROR
    slots = [pool[key] for key in shown]
    if _ambiguous(normalized, slots[0].get("day")):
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
        starts.append(start)

    # A price comparison is not an instruction to reserve every quoted item.
    # A narrower offer has its own explicit line, with no authored scope label.
    partial = any(Counter(k.split(":")[0] for k in group) != Counter(ids) for group in groups)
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
        if markers == 1 and times and len(slots) == 1 and not partial:
            body, token, rest = message.partition(_TOKEN)
            if (
                token
                and not rest.strip()
                and body[-1:].isspace()
                and body.rstrip().endswith((".", "?", "!"))
            ):
                return bind(body.rstrip(), shown, data)
        if markers != 1 or (times and not (structured_stages and _STEPS in message)):
            return message, _TIME_ERROR
        names = [
            s.get("service") or (data.get("service:" + s["id"]) or {}).get("name") for s in stages
        ]
        if _STEPS in message:
            if len(slots) != 1 or not all(names) or partial:
                return message, _SCOPE_ERROR
            # Only the author's separate structured choice of stage detail
            # permits an introduction that repeats the exact arrival.
            if times:
                intro = normalized.partition(_STEPS)[0]
                if times != starts or _times(intro) != starts:
                    return message, _TIME_ERROR
                if not _arrival_scope(intro, stages):
                    return message, _SCOPE_ERROR
            detail = [f"{n} às {_format(s['at'])}" for n, s in zip(names, stages, strict=True)]
            expanded = message.replace(_STEPS, _join(detail, "e"))
            expected = [*times, *(s["at"] for s in stages)]
        else:
            literal = _join([_format(h) for h in starts], "ou")
            if partial:
                if not all(names) or _TOKEN not in message.splitlines():
                    return message, _SCOPE_ERROR
                literal += " só para " + _join(names, "e")
            expanded = message.replace(_TOKEN, literal)
            expected = starts
        # Authored text next to a fragment can change the rendered time.
        # Check every clock in the actual message, including the last stage.
        visible = normalize("NFKC", expanded)
        if _times(visible) != expected or _ambiguous(visible, slots[0].get("day")):
            return expanded, _TIME_ERROR
        if _TOKEN in message and not _arrival_scope(expanded, stages):
            return expanded, _SCOPE_ERROR
        return expanded, None
    if partial:
        return message, "A cotação e a vaga são diferentes. Use [[vaga]] em linha própria."
    if times == starts or (
        len(slots) == 1 and _interval(normalized, times, starts[0], slots[0].get("finish"))
    ):
        return message, None if _arrival_scope(normalized, stages) else _SCOPE_ERROR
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
    return message, _TIME_ERROR


def weekdays(options):
    """Give both speakers the calendar, including dates outside the current week."""
    return {
        o["day"]: _WEEK[date.fromisoformat(o["day"]).weekday()] for o in options if o.get("day")
    }


def alternative(text, shown, data, problem):
    """Before review only, try another wording by the same author for the same slots."""
    if (
        problem not in (_TIME_ERROR, _SCOPE_ERROR)
        or not shown
        or (data.get("result") or {}).get("kind") != "options"
        or text.count(_TOKEN) + text.count(_STEPS) != 1
        or (_TOKEN in text and _times(normalize("NFKC", text)))
    ):
        return None
    bound, error = bind(text, shown, data, structured_stages=_STEPS in text)
    if not error and "[[" not in bound and "]]" not in bound:
        return bound


def report_error(message, vote, evidence):
    """Compare read-only reports to current visits, not to previous chat text."""
    if evidence.get("conditional") or evidence["proposal"]["shown"]:
        return None
    result = evidence.get("result") or {}
    agenda = evidence.get("agenda") or {}
    source = result if result.get("kind") == "list" else agenda
    if result.get("kind") == "receipt":
        return None  # Same-turn writes have already checked their actual selection.
    if vote.get("booking_claim") and (last := agenda.get("last_operation")):
        slot = last.get("slot") or {}
        if slot.get("stages"):
            start = _times(slot["stages"][0]["at"])
            if start:
                return confirmation_error(
                    message,
                    dict(
                        slot,
                        arrival=start[0],
                        finish=last.get("finish"),
                        action=last.get("completed"),
                    ),
                    last,
                )
    if source is agenda and not any(
        c["category"] in {"visit_status", "operation"} and "agenda" in c["references"]
        for c in vote["claims"]
    ):
        return None
    visits = source.get("visits") or []
    if len(visits) == 1:
        return confirmation_error(message, visits[0])
    if visits and not _matches_visits(normalize("NFKC", message), visits):
        return _TIME_ERROR
    return None
