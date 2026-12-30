"""One current visit and one independent booking. Neither can stand in for the other."""

import re
from collections import Counter
from datetime import date

from .agenda52 import _ref
from .agenda_catalog import mentions
from .cancel_visit import _MONTHS
from .crm_values import _plain
from .slot_facts import clock

_WRITTEN = re.compile(
    # NFKC normalizes the Portuguese ordinal sign to a letter o.
    r"(?<![\w/])(\d{1,2}|primeiro)(?:[º°o])?\s+(?:de\s+)?("
    + "|".join(_MONTHS)
    + r")(?:\s+(?:de\s+)?(\d{4}))?(?![\w/])",
    re.I,
)


def numeric_dates(text):
    """Normalize explicit month names only in the evidence, never in the reply."""

    def numeric(match):
        day, month, year = match.groups()
        if day.casefold() == "primeiro":
            day = "1"
        value = f"{day}/{_MONTHS.index(month.casefold()) + 1:02}"
        return value + ("/" + year if year else "")

    text = re.sub(r"(?<![\w/])(\d{1,2})[º°o](?=/\d{1,2}\b)", r"\1", text, flags=re.I)
    return _WRITTEN.sub(numeric, text)


def _slot(visit):
    return dict(
        day=visit["day"],
        stages=[
            dict(at=stage["at"].replace(":", "h"), professional=stage["professional"])
            for stage in visit["stages"]
        ],
    )


def _catalog(data, pair):
    """Use longest published names and aliases, including services outside the pair."""
    from .quote_proof import _names

    labels = _names(data)
    published = [(name, key) for name, keys in labels.items() for key in keys]
    for name, key in published:
        for variant in (data[key].get("price") or {}).get("variants", ()):
            for separator in (" ", " · "):
                title = name + separator + _plain(variant["name"])
                labels.setdefault(title, set()).add(key + ":" + variant["id"])
    for visit in pair:
        for stage in visit["stages"]:
            labels.setdefault(_plain(stage["service"]), set()).add("service:" + stage["id"])
    # The customer can refer to a published service by its short name.
    # Keep the longest match and never collapse different catalogue entries.
    history = [data.get(key) for key in data.get("timeline") or {}]
    customer = _plain(
        " ".join(
            [
                data.get("customer") or "",
                *(
                    turn["content"]
                    for turn in history
                    if isinstance(turn, dict)
                    and turn.get("role") == "user"
                    and isinstance(turn.get("content"), str)
                ),
            ]
        )
    )
    for name, keys in list(labels.items()):
        head, sep, _ = name.partition(" ")
        if (
            sep
            and len(head) >= 3
            and (
                keys == {"service:" + head} or re.search(r"\b" + re.escape(head) + r"\b", customer)
            )
        ):
            matches = set().union(
                *(ids for label, ids in labels.items() if label.split()[0] == head)
            )
            if matches == keys and len(keys) == 1 and next(iter(keys)).count(":") == 1:
                labels[head] = keys
    return [dict(name=name, id=key) for name, keys in labels.items() for key in keys]


def cancelled_matches(data, last, vote):
    """No new booking may be derived from the label of a cancelled visit."""
    from .slot_proof import review_clocks

    label = last.get("visit")
    text = data["proposal"]["message"]
    if not label or (review_clocks(text) and vote.get("clock_roles") != ["arrival"]):
        return False
    for names in (_catalog(data, []), data["agenda"].get("team") or []):
        expected = {s["id"] for _, s in mentions(_plain(label), names) if s}
        if any(not s or s["id"] not in expected for _, s in mentions(_plain(text), names)):
            return False
    return True


def _unnamed(text, items, visit, today):
    """A missing team name does not excuse an unverified attribution or clock."""
    from .visible_visit import DAY, TIME, WEEK, _days

    for hit, _ in reversed(items):
        text = text[: hit.start()] + " " + text[hit.end() :]
    # A named professional outside the current team must not count as omitted.
    if re.search(r"\b(?:com|profissional)\b", text):
        return False
    clocks = [f"{int(h):02}:{m or other or '00'}" for h, m, other in TIME.findall(text)]
    expected = [stage["at"] for stage in visit["stages"]]
    if clocks not in (expected, expected[:1]):
        return False
    day = visit["day"]
    try:
        value = date.fromisoformat(day)
        valid = {day, day[5:], WEEK[value.weekday()], f"dia {value.day}"}
        if not set(_days(text, date.fromisoformat(today))) <= valid:
            return False
    except (ValueError, OverflowError):
        return False
    rest = DAY.sub(" ", TIME.sub(" ", text))
    return not re.search(r"\d|\b(?:meio[- ]dia|meia[- ]noite|horas?)\b", rest)


def _pair(data, option):
    agenda = data["agenda"]
    visits = agenda.get("visits") or []
    if (
        len(visits) != 1
        or visits[0].get("status") != "confirmed"
        or (agenda.get("identity") or {}).get("source") != "linked_customer"
        or not agenda.get("today")
        or option.get("action") != "book"
        or option.get("subject") != "self"
        or option.get("visit")
        or option.get("day") == visits[0].get("day")
    ):
        return None
    current = visits[0]
    pair = [current, option]
    if len(option.get("stages") or []) != 1:
        return None
    for visit in pair:
        stages = visit.get("stages") or []
        if not visit.get("id") or not visit.get("day") or not stages:
            return None
        for stage in stages:
            if not all(stage.get(k) for k in ("id", "service", "professional", "staff")):
                return None
            if not clock(stage.get("at")):
                return None
        if visit.get("arrival", stages[0]["at"]) != stages[0]["at"]:
            return None
    return pair


def matches(clauses, data, option):
    """Check the current visit once and every mention of the same new choice."""
    from .visible_visit import TIME, visible

    if not (pair := _pair(data, option)):
        return None
    current, agenda = pair[0], data["agenda"]
    services = _catalog(data, pair)
    # A read-only comparison can name a shared service once. This cannot
    # identify a booking, authorize a move or cover two different services.
    shared = (
        ((data.get("reading") or {}).get("agenda") or {}).get("op") == "slots"
        and len(current["stages"]) == 1
        and current["stages"][0]["id"] == option["stages"][0]["id"]
        and len(clauses) == 2
    )
    named = False
    for index, clause in enumerate(clauses):
        visit = current if index == 0 else option
        stages = visit["stages"]
        clause = re.sub(r"\bdia\s+(?=\d{1,2}/\d{1,2}\b)", "", clause, flags=re.I)
        text = _plain(clause)
        staff = list(mentions(text, agenda.get("team") or []))
        expected = [(s["staff"], s["professional"]) for s in stages]
        actual = [p and (p["id"], p["name"]) for _, p in staff]
        if (
            actual
            and actual != expected
            and not (len(set(expected)) == 1 and actual == expected[:1])
        ):
            return None
        items = list(mentions(text, services))
        if not items and shared:
            if staff or not _unnamed(text, items, visit, agenda["today"]):
                return None
            continue
        if [s and s["id"] for _, s in items] != ["service:" + s["id"] for s in stages]:
            return None
        named = True
        # A shared arrival or a single common professional spans the block.
        # Otherwise keep each fact next to its own service, in stage order.
        for hits in (list(TIME.finditer(text)), [hit for hit, _ in staff]):
            if len(hits) <= 1:
                continue
            if len(hits) != len(items) or any(
                hits[i].end() > items[i + 1][0].start() or hits[i + 1].start() < items[i][0].end()
                for i in range(len(items) - 1)
            ):
                return None
        if not staff:
            if not _unnamed(text, items, visit, agenda["today"]):
                return None
            continue
        # Full names have been checked against the whole team. In a leading
        # attribution the next lower-case word can be part of the sentence.
        for hit, _ in reversed(staff):
            if not any(c.isdigit() for c in clause[: hit.start()]):
                clause = (
                    re.sub(r"\bcom\s+(?:[ao]\s+)?$", "", clause[: hit.start()], flags=re.I)
                    + clause[hit.start() :]
                )
        if not visible(
            clause,
            agenda["today"],
            " + ".join(hit[0] for hit, _ in items),
            [_slot(visit)],
            clarification=visit is current,
        ):
            return None
    return current if named else None


def pair_available(data):
    option = data.get("conditional") or {}
    agenda = data.get("agenda") or {}
    visits = agenda.get("visits") or []
    return (
        option.get("action") == "book"
        and option.get("subject") == "self"
        and not option.get("visit")
        and len(visits) == 1
        and visits[0].get("status") == "confirmed"
        and (agenda.get("identity") or {}).get("source") == "linked_customer"
    )


def readback_schema():
    """An independent account of the message. No fields can select an operation."""

    def record(**properties):
        return dict(
            type="object",
            additionalProperties=False,
            properties=properties,
            required=list(properties),
        )

    strings = dict(type="array", items=dict(type="string"))
    item = record(
        source=dict(type="string", enum=["conditional", "agenda"]),
        day=dict(type="string"),
        services=strings,
        starts=strings,
        professionals=strings,
    )
    return record(
        scope=dict(type="string", enum=["new_only", "unchanged", "book_and_recall", "unclear"]),
        mentions=dict(type="array", items=item),
    )


def needs_pair(vote):
    attested = vote.get("visit_readback")
    return (attested is not None and attested != {"scope": "new_only", "mentions": []}) or any(
        c["category"] == "visit_status" and "agenda" in c["references"] for c in vote["claims"]
    )


def recalls(vote):
    return (vote.get("visit_readback") or {}).get("scope") == "book_and_recall"


def _unchanged(message, data):
    """The auditor attests continuity. Check only facts actually named."""
    from .slot_proof import _arrival_scope

    option = data["conditional"]
    if not (pair := _pair(data, option)):
        return None
    text = _plain(message)
    stage = option["stages"][0]
    for _, person in mentions(text, data["agenda"].get("team") or []):
        if not person or (person["id"], person["name"]) != (stage["staff"], stage["professional"]):
            return None
    stages = [stage, *pair[0]["stages"]]
    allowed = Counter("service:" + s["id"] for s in stages)
    named = Counter(s and s["id"] for _, s in mentions(text, _catalog(data, pair)))
    if named == allowed and not _arrival_scope(message, stages):
        return None
    return pair[0] if named <= allowed else None


def readback(vote, data):
    """Compare the auditor's interpretation with facts. Never parse the customer's intent."""
    from .slot_proof import (
        _DATE,
        _date_conflict,
        _date_expressions,
        _two_visits,
        confirmation_error,
        has_marker,
        review_clocks,
    )

    if not (pair_available(data) and reviewed(vote, data)):
        return None
    current = data["agenda"]["visits"][0]
    pair = {"agenda": current, "conditional": data["conditional"]}
    message = data["proposal"]["message"]
    text = numeric_dates(message)
    if has_marker(text):
        return None
    roles = vote.get("clock_roles") or []
    attested = vote.get("visit_readback") or {}
    if attested == {"scope": "unchanged", "mentions": []}:
        # No timetable is asserted for the existing visit. All explicit
        # schedule details must belong to the independently authorized offer.
        option = pair["conditional"]
        clocks = review_clocks(text)
        expected = {"arrival": option.get("arrival")}
        if vote.get("finish_requested") is True:
            expected["departure"] = option.get("finish")
        if (
            roles not in ([], ["arrival"], ["arrival", "departure"])
            or clocks != [expected.get(role) for role in roles]
            or len(_DATE.findall(text)) > 1
            or len(list(_date_expressions(text))) > 1
            or confirmation_error(message, option, authored=data.get("authored"))
        ):
            return None
        return _unchanged(text, data)
    mentions = attested.get("mentions")
    if (
        not recalls(vote)
        or has_marker(data.get("authored") or "")
        or not isinstance(mentions, list)
        or not mentions
    ):
        return None
    sources, starts, days = set(), [], []
    for item in mentions:
        if not isinstance(item, dict) or not isinstance(item.get("source"), str):
            return None
        visit = pair.get(item["source"])
        if not visit or not visit.get("id") or item.get("day") != visit.get("day"):
            return None
        stages = visit.get("stages") or []
        if not stages or not all(
            s.get("id") and s.get("staff") and clock(s.get("at")) for s in stages
        ):
            return None
        times = [s["at"] for s in stages]
        if visit.get("arrival", times[0]) != times[0] or item.get("starts") not in (
            times,
            times[:1],
        ):
            return None
        if item.get("services") != [s["id"] for s in stages]:
            return None
        names = [s["professional"] for s in stages]
        if item.get("professionals") not in ([], names, list(dict.fromkeys(names))):
            return None
        sources.add(item["source"])
        days.append(visit["day"])
        starts.extend(item["starts"])
    if sources == {"agenda"} and len(mentions) == 1:
        # The reviewer may account for the new visit only in the operation
        # claim. Require distinct roles and a full literal proof of both visits.
        previous = ["previous"] * len(starts)
        if roles not in (["arrival", *previous], [*previous, "arrival"]):
            return None
        starts.insert(roles.index("arrival"), pair["conditional"].get("arrival"))
        if review_clocks(text) != starts:
            return None
        return _two_visits(text, pair["conditional"], data, roles)
    # Check explicit literals in order without splitting sentences, prescribing
    # connectors or requiring a particular spelling of a service.
    if sources != pair.keys() or review_clocks(text) != starts:
        return None
    if len(roles) != len(starts) or not set(roles) <= {"arrival", "previous", "other"}:
        return None
    expressions = list(_date_expressions(text))
    if len(expressions) == len(days):
        if any(_date_conflict(label, day) for label, day in zip(expressions, days, strict=True)):
            return None
    elif any(all(_date_conflict(label, day) for day in days) for label in expressions):
        return None
    if len(_DATE.findall(text)) > len(days):
        return None
    return current


def reviewed(vote, data):
    """A visit_status claim about the owner's agenda cannot authorize the new write."""
    job = data["reading"]["agenda"]
    selected = data["conditional"]
    return (
        vote.get("approved") is True
        and vote.get("authorized") is True
        and vote.get("booking_claim") == "book"
        and (recalls(vote) or {"customer", "conditional", "agenda"} <= set(vote["references"]))
        and any(
            c["category"] == "operation" and "conditional" in c["references"]
            for c in vote["claims"]
        )
        and any(
            c["category"] == "visit_status" and "agenda" in c["references"] for c in vote["claims"]
        )
        and job["op"] == "book"
        and job["subject"] == "self"
        and job["condition"] is None
        and job["visit"] is None
        and job["consent"] == data["customer"]
        and selected["id"] == job["offer"]
        and selected["id"] in data["agenda"].get("last_shown", [])
    )


def receipted(proof, option, current):
    """A replay or a receipt for the new booking alone cannot release the summary."""
    saved = proof["saved"]
    prior = saved.get("reminder") or {}
    return (
        prior.get("id")
        and prior["id"] != saved["id"]
        and prior.get("version")
        and _ref(prior) == current["id"]
        and prior.get("visit")
        and proof.get("status") == "confirmed"
        and proof.get("cancelled") is False
        and proof.get("slot") == _slot(option)
        and proof.get("service") == option["stages"][0]["service"]
        and proof.get("finish") == option["finish"]
    )
