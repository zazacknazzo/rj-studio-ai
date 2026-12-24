"""Compare facts that can confer scheduling authority without comparing prose."""

import re
import unicodedata
from datetime import date, timedelta

from .agenda_catalog import mentions
from .crm_values import _plain
from .money import money

TIME = re.compile(r"\b([01]?\d|2[0-3])(?:h(?:\s*(\d{2}))?|:(\d{2})| horas?)\b")
DAY = re.compile(
    r"\b(?:depois de amanha|amanha|hoje|\d{1,2}/\d{1,2}(?:/\d{4})?|"
    r"dia \d{1,2}|segunda|terca|quarta|quinta|sexta|sabado|domingo)\b"
)
WEEK = ["segunda", "terca", "quarta", "quinta", "sexta", "sabado", "domingo"]


def _days(text, today):
    for m in DAY.finditer(text):
        word = m[0]
        if "/" in word:
            d, month, *year = map(int, word.split("/"))
            yield (
                date(year[0] if year else today.year, month, d).isoformat()
                if year
                else f"{month:02}-{d:02}"
            )
        elif word.startswith("dia "):
            yield f"dia {int(word.split()[1])}"
        elif word in WEEK:
            yield word
        else:
            yield (
                today + timedelta(days=["hoje", "amanha", "depois de amanha"].index(word))
            ).isoformat()


def _denied_request(text, today, not_found):
    """An explicitly unavailable time can be mentioned, never selected."""
    first = re.match(r"[^.!?\n]*[.!?\n]", text)
    if not first or not re.search(r"\b(?:nao|sem vaga|indisponivel)\b", first[0]):
        return text
    clause = first[0]
    times = list(TIME.finditer(clause))
    if len(times) != 1:
        return text
    t = times[0]
    if f"{int(t[1]):02}h{t[2] or t[3] or '00'}" != not_found["at"]:
        return text
    day = not_found["day"]
    try:
        if any(
            v
            not in (
                day,
                day[5:],
                WEEK[date.fromisoformat(day).weekday()],
                "dia " + str(int(day[-2:])),
            )
            for v in _days(clause, date.fromisoformat(today))
        ):
            return text
    except (ValueError, OverflowError):
        return text
    return DAY.sub(" ", TIME.sub(" ", clause)) + text[first.end() :]


def _direct_service(sources, service, text):
    """A direct answer may inherit one unambiguous service from the current question."""
    catalog = [
        dict(
            name=item["name"],
            aliases=[
                alias.strip()
                for alias in re.split("[,;/|\n]", item.get("synonyms", ""))
                if alias.strip()
            ],
        )
        for key, item in sources.items()
        if key.startswith("service:") and isinstance(item, dict) and item.get("name")
    ]
    requested = [item for _, item in mentions(_plain(sources.get("customer", "")), catalog)]
    if len(requested) != 1 or not requested[0] or requested[0]["name"] != service:
        return None
    # Identity matters. Shared aliases resolve to None, never to the first service.
    return all(item is requested[0] for _, item in mentions(text, catalog))


def visible(
    text, today, service, options, *, clarification=False, unavailable=None, direct_sources=None
):
    """Compare ordered slots, allowing a common date or stylist to be said once."""
    original = text
    text = _plain(text)
    # Monetary spans have their own publication/cent check in run_turn.
    # They must neither veto a valid time nor become selectable as a time.
    for value in reversed(money(text) or []):
        text = text[: value.start] + " " + text[value.end :]
    if unavailable:
        text = _denied_request(text, today, unavailable)
    stages = [stage for slot in options for stage in slot["stages"]]
    times = [f"{int(m[1]):02}h{m[2] or m[3] or '00'}" for m in TIME.finditer(text)]
    expected = [stage["at"] for stage in stages]
    # Only a single *already delivered* itinerary can be referred to by
    # its arrival alone. There is no new choice or authorization here.
    reminder = clarification and len(options) == 1 and len(expected) > 1
    if reminder and times == [min(expected)]:
        expected = times
    # A reminder of arrival may precede or follow the itinerary.
    if (
        clarification
        and len(options) == 1
        and len(expected) > 1
        and times in ([min(expected), *expected], [*expected, min(expected)])
    ):
        times = expected
    if len(options) > 1 and len(set(expected)) == 1 and times == expected[:1]:
        # Same time, distinct professionals, all of whom must be named.
        times = expected
    if times != expected:
        return False
    inherited = None
    if direct_sources and len(options) == len(stages) == 1 and " + " not in service:
        inherited = _direct_service(direct_sources, service, text)
        if inherited is False:
            return False
    first_mentions = []
    for name in _plain(service).split(" + "):
        term = r"(?<!\w)" + re.escape(name) + r"(?!\w)"
        if not (hit := re.search(term, text)):
            if reminder or inherited:
                continue
            return False
        first_mentions.append(hit.start())
        text = re.sub(term, lambda m: " " * len(m[0]), text)
    if first_mentions != sorted(first_mentions):
        return False
    try:
        days = list(_days(text, date.fromisoformat(today)))
        dates = [slot["day"] for slot in options for _ in slot["stages"]]
        if not days and not (clarification and len(options) == 1):
            return False
        if len(set(dates)) == 1:
            dates = dates[:1] * len(days)
        if len(days) != len(dates) or any(
            word
            not in (
                iso,
                iso[5:],
                WEEK[date.fromisoformat(iso).weekday()],
                "dia " + str(int(iso[-2:])),
            )
            for word, iso in zip(days, dates, strict=True)
        ):
            return False
    except (ValueError, OverflowError):
        return False
    names = [_plain(stage["professional"]) for stage in stages]
    labels = {}
    for name in names:
        first = name.split()[0]
        labels[name] = name
        if len({n for n in names if n.split()[0] == first}) == 1:
            labels[first] = name
    pattern = (
        r"\b(?:" + "|".join(re.escape(k) for k in sorted(labels, key=len, reverse=True)) + r")\b"
    )
    seen = [labels[m[0]] for m in re.finditer(pattern, text)]
    # A matching first name cannot absorb a contradictory surname or
    # another professional. Keep capitalization for proper noun boundaries.
    # Preserve the distinction between "é o horário" (new question)
    # and "e a Bruna" (an additional professional) across accent folding.
    original = re.sub(r"\bé\b", "•", original, flags=re.I)
    words = "".join(
        ch for ch in unicodedata.normalize("NFD", original) if not unicodedata.combining(ch)
    )
    words = re.sub(pattern, "◆", words, flags=re.I)
    for label in _plain(service).split(" + "):
        words = re.sub(r"\b" + re.escape(label) + r"\b", "•", words, flags=re.I)
    words = re.sub(DAY.pattern, "•", words, flags=re.I)
    if re.search(
        r"(?:◆[ \t]+|(?:\b[Cc]om|◆\s*(?:,|[eo]u?|/))\s+(?:[ao]\s+)?)"
        r"(?!(?:As?|Ou|E|Em|No|Na|Para|Pra|Das?|Dos?)\b)[A-Z][a-zA-Z]+",
        words,
    ):
        return False
    if re.search(
        r"\bcom (?:[ao] )?◆[ \t]+(?!(?:as?|e|ou|em|no|na|pra|para|por|das|dos|com)\b)[a-z]+"
        r"|◆\s*(?:e|ou|/)\s+(?:com\s+)?[ao]\s+[a-z]+",
        words.casefold(),
    ):
        return False
    if (
        seen != names
        and not (len(set(names)) == 1 and seen == names[:1])
        and not (reminder and not seen)
    ):
        return False
    rest = DAY.sub(" ", TIME.sub(" ", text))
    return not re.search(r"\d|\b(?:meio[- ]dia|meia[- ]noite|horas?)\b", rest)
