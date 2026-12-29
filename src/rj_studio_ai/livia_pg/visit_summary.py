"""One current visit and one independent booking. Neither can stand in for the other."""

import re

from .agenda52 import _ref
from .agenda_catalog import mentions
from .crm_values import _plain
from .slot_facts import clock


def _slot(visit):
    stage = visit["stages"][0]
    return dict(
        day=visit["day"],
        stages=[dict(at=stage["at"].replace(":", "h"), professional=stage["professional"])],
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
        stage = visit["stages"][0]
        labels.setdefault(_plain(stage["service"]), set()).add("service:" + stage["id"])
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


def matches(clauses, data, option):
    """Each clause has its own explicit date, arrival, service and professional."""
    from .visible_visit import visible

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
    for visit in pair:
        stages = visit.get("stages") or []
        if not visit.get("id") or not visit.get("day") or len(stages) != 1:
            return None
        stage = stages[0]
        if not all(stage.get(k) for k in ("id", "service", "professional", "staff")):
            return None
        if not clock(stage.get("at")) or visit.get("arrival", stage["at"]) != stage["at"]:
            return None

    services = _catalog(data, pair)
    for clause, visit in zip(clauses, pair, strict=True):
        stage = visit["stages"][0]
        # The legacy display parser recognizes "dia D" and "D/M" separately.
        clause = re.sub(r"\bdia\s+(?=\d{1,2}/\d{1,2}\b)", "", clause, flags=re.I)
        text = _plain(clause)
        staff = [p for _, p in mentions(text, agenda.get("team") or [])]
        if (
            len(staff) != 1
            or not staff[0]
            or staff[0]["id"] != stage["staff"]
            or staff[0]["name"] != stage["professional"]
            or [s and s["id"] for _, s in mentions(text, services)] != ["service:" + stage["id"]]
            or not visible(clause, agenda["today"], stage["service"], [_slot(visit)])
        ):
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
        and vote.get("clock_roles") == ["arrival", "arrival"]
        and {"customer", "conditional", "agenda"} <= set(vote["references"])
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
