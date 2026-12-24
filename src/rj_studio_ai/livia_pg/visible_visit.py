"""Compare facts that can confer scheduling authority without comparing prose."""

import re
from datetime import date, timedelta

from .crm_values import _plain

TIME = re.compile(r"\b([01]?\d|2[0-3])(?:h(?:\s*(\d{2}))?|:(\d{2})| horas?)\b")
DAY = re.compile(
    r"\b(?:depois de amanha|amanha|hoje|\d{1,2}/\d{1,2}(?:/\d{4})?|"
    r"segunda|terca|quarta|quinta|sexta|sabado|domingo)\b"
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
        elif word in WEEK:
            yield word
        else:
            yield (
                today + timedelta(days=["hoje", "amanha", "depois de amanha"].index(word))
            ).isoformat()


def visible(text, today, service, options):
    """Compare ordered slots, allowing a common date or stylist to be said once."""
    stages = [stage for slot in options for stage in slot["stages"]]
    times = [f"{int(m[1]):02}h{m[2] or m[3] or '00'}" for m in TIME.finditer(text)]
    if times != [stage["at"] for stage in stages]:
        return False
    for name in _plain(service).split(" + "):
        term = r"(?<!\w)" + re.escape(name) + r"(?!\w)"
        if not re.search(term, text):
            return False
        text = re.sub(term, " ", text)
    try:
        days = list(_days(text, date.fromisoformat(today)))
        dates = [slot["day"] for slot in options for _ in slot["stages"]]
        if not days:
            return False
        if len(set(dates)) == 1:
            dates = dates[:1] * len(days)
        if len(days) != len(dates) or any(
            word not in (iso, iso[5:], WEEK[date.fromisoformat(iso).weekday()])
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
    if seen != names and not (len(set(names)) == 1 and seen == names[:1]):
        return False
    rest = DAY.sub(" ", TIME.sub(" ", text))
    return not re.search(r"\d|\b(?:meio[- ]dia|meia[- ]noite|horas?)\b", rest)
