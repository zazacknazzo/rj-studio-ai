"""Shared calendar and commercial evidence, independent of message wording."""

from .agenda52 import _clock, _minute, _ref
from .agenda_catalog import brl
from .luna import encode
from .slot_proof import weekdays


def schedule(view, future=()):
    """Expose only common shifts, published pairs and the owner's actual stage ends."""
    facts = {}
    pairs = view.get("pairs")
    if pairs is not None and len(encode(pairs).encode()) <= 384:
        facts["approved_pairs"] = pairs
    shifts = {
        (s.get("start"), s.get("end"), tuple((b["start"], b["end"]) for b in s.get("breaks", ())))
        for s in view.get("staff", ())
    }
    if len(shifts) == 1:
        start, end, breaks = shifts.pop()
        if start is not None and end is not None and len(breaks) <= 8:
            facts["common_hours"] = dict(
                start=_clock(start),
                end=_clock(end),
                breaks=[[_clock(a), _clock(b)] for a, b in breaks],
            )
    # A saved appointment may predate a change in the catalog or team.
    ends = {
        _ref(v): [_clock(i["end"]) for i in v["items"]]
        for v in future
        if len(v.get("items", ())) > 1 and all("end" in i for i in v["items"])
    }
    if ends and len(encode(ends).encode()) <= 768:
        facts["visit_stage_ends"] = ends
    return facts


def same_schedule(cited, view, future):
    fresh = schedule(view, future)
    return all(
        key not in cited or cited[key] == fresh.get(key)
        for key in ("common_hours", "approved_pairs", "visit_stage_ends")
    )


def _end(value):
    # A shift or stage can end at midnight. An arrival cannot start at 24:00.
    return 1440 if value == "24:00" else _minute(value)


def _deadline(finish, limits):
    end = _end(finish)
    limit = _minute(limits["departure"])
    return end < limit if limits.get("strict_departure") else end <= limit


def _requested_fit(start, command, agenda, limits):
    """Only compute unambiguous single-service durations. This never offers a slot."""
    services = command.get("services") or []
    if len(services) != 1:
        return None
    staff = (command.get("staff") or [None])[0]
    durations = {
        s["minutes"][services[0]]
        for s in agenda.get("team", ())
        if (not staff or staff == s.get("id")) and services[0] in s.get("minutes", {})
    }
    if len(durations) != 1:
        return None
    begin = _minute(start)
    end = begin + durations.pop()
    hours = agenda.get("common_hours") or {}
    if hours and begin < _minute(hours["start"]):
        impediment = "before_opening"
    elif hours and end > _end(hours["end"]):
        impediment = "closing"
    elif any(begin < _end(b) and end > _minute(a) for a, b in hours.get("breaks", ())):
        impediment = "break"
    elif end <= 1440 and limits.get("departure") and not _deadline(_clock(end), limits):
        impediment = "deadline"
    else:
        return None
    return dict(impediment=impediment, finish=_clock(end) if end <= 1440 else None)


def _search(result, agenda, command):
    info = {}
    day = result.get("requested_day")
    if day:
        info["requested_weekday"] = weekdays([dict(day=day)])[day]
    offsets = command.get("offsets") or []
    if offsets and offsets.count(0) > 1:
        info["simultaneous_requested"] = True
    start = result.get("requested_start")
    limits = result.get("search_limits") or {}
    if limits.get("departure"):
        info["deadline_inclusive"] = not limits.get("strict_departure")
    if start and result.get("exact") is False:
        if fit := _requested_fit(start, command, agenda, limits):
            info["requested_fit"] = fit
        if limits.get("departure"):
            matches = [
                o
                for o in agenda.get("offers", ())
                if o.get("day") == day
                and o.get("arrival") == start
                and o.get("finish")
                and o.get("action") in ("book", "reschedule")
                and o.get("visit") == command.get("visit")
                and o.get("subject") == command.get("subject")
                and [s.get("id") for s in o.get("stages", ())] == command.get("services")
            ]
            if len(matches) == 1:
                offer = matches[0]
                info["prior_offer_deadline"] = dict(
                    id=offer["id"],
                    finish=offer["finish"],
                    meets_deadline=_deadline(offer["finish"], limits),
                )
    return info


def _shared(data):
    """Use existing evidence keys so a projection cannot mint a new authority."""
    care = data.get("care_context") or {}
    if care.get("blocked") or care.get("hold"):
        data = dict(data, care_context=dict(care, blocked_scope="unsolicited_outreach"))
    agenda = data.get("agenda") or {}
    if "visits" in agenda:
        agenda = dict(agenda)
        if agenda["visits"] or (agenda.get("identity") or {}).get("source") == "linked_customer":
            agenda["visits_scope"] = "all_upcoming_for_owner"
        events = (data.get("reading") or {}).get("events") or []
        if any(
            e.get("kind") == "introduction"
            and e.get("subject") == "self"
            and e.get("value")
            and e.get("condition") is None
            for e in events
        ):
            agenda["name_declared_in_chat"] = True
        data = dict(data, agenda=agenda)
        if data.get("capabilities") is not None:
            pairs = agenda.get("approved_pairs")
            mode = (
                "unknown"
                if pairs is None
                else ("requires_approved_pair_and_distinct_staff" if pairs else "disabled")
            )
            data["capabilities"] = dict(data["capabilities"], parallel_stages=mode)
    return data


def planning(data):
    """Align the independent tool review with the actual bounds of its lookup."""
    data = _shared(data)
    result = data.get("result") or {}
    if result.get("kind") == "options":
        command = (data.get("reading") or {}).get("agenda") or {}
        data = dict(data, result=dict(result, **_search(result, data.get("agenda") or {}, command)))
    return data


def _itinerary(slot, agenda):
    stages = slot.get("stages") or []
    if len(stages) < 2:
        return
    ends = (agenda.get("visit_stage_ends") or {}).get(slot.get("id"), [])
    if not ends and slot.get("action") in ("book", "reschedule"):
        team = {s["id"]: s["minutes"] for s in agenda.get("team", ()) if s.get("minutes")}
        lengths = [team.get(s.get("staff"), {}).get(s.get("id")) for s in stages]
        if all(lengths) and all(s.get("at") for s in stages):
            ends = [_clock(_minute(s["at"]) + n) for s, n in zip(stages, lengths, strict=True)]
    if len(ends) != len(stages) or max(ends) != slot.get("finish"):
        return
    last = 0
    for i, (stage, finish) in enumerate(zip(stages, ends, strict=True)):
        stage["finish"] = finish
        last = max(last, _end(finish))
        if i + 1 < len(stages) and (gap := _minute(stages[i + 1]["at"]) - last) > 0:
            stage["gap_after_minutes"] = gap


def annotate(values):
    """Show monetary units, day names and the role of each option at its source."""
    if isinstance(values, list):
        return [annotate(item) for item in values]
    if not isinstance(values, dict):
        return values
    result = {key: annotate(v) for key, v in values.items() if key != "move_visits"}
    if values.get("action") == "book" and values.get("stages"):
        result["new_visit_keeps_existing"] = True
    for field in ("cents", "unit_cents", "total_cents", "max_cents"):
        if type(values.get(field)) is int and values[field] >= 0:
            result[field.replace("cents", "brl")] = brl(values[field])
    if values.get("day") and any(k in values for k in ("arrival", "stages", "finish")):
        result["weekday_name"] = weekdays([values])[values["day"]]
    return result


def present(facts, previous):
    """Separate tool results from intentions and superseded calendar snapshots."""
    data = annotate(_shared(facts))
    result = data.get("result") or {}
    receipt = result.get("kind") == "receipt"
    data["operation_now"] = result.get("completed") if receipt else None
    reading = data.get("reading") or {}
    command = reading.get("agenda") or {}
    agenda = data.get("agenda") or {}
    if receipt:
        data["delivery_requires_matching_receipt"] = True
        visits = (previous or {}).get("visits") or []
        if command.get("visit") or data["operation_now"] == "book":
            data["other_visits"] = annotate(
                [v for v in visits if v.get("id") != command.get("visit")]
            )
            for v in data["other_visits"]:
                _itinerary(v, previous)
    elif "visits" in agenda:
        data["agenda_change_pending"] = False
    # Events are proposals, never evidence of successful execution.
    data["reading"] = {k: reading[k] for k in ("events", "refs", "focus") if k in reading}
    if reading.get("events"):
        data["reading"]["events"] = [
            {k: v for k, v in event.items() if v is not None} for event in reading["events"]
        ]
    if result.get("kind") == "list" and "visits" in result:
        visits = result["visits"]
        result["visit_count"] = len(visits)
        if visits and all(
            v.get("day") and v.get("stages") and v["stages"][0].get("at") and v.get("id")
            for v in visits
        ):
            result["chronological_ids"] = [
                v["id"] for v in sorted(visits, key=lambda v: (v["day"], v["stages"][0]["at"]))
            ]
    if result.get("kind") == "options":
        data["search"] = dict(
            exact_start=result.get("requested_start"),
            exact_found=result.get("exact"),
            complete_day=result.get("exhaustive_day") is True,
            **_search(result, agenda, command),
        )
    for source, fields in ((agenda, ("visits", "offers")), (result, ("visits", "options"))):
        for field in fields:
            for slot in source.get(field, ()):
                _itinerary(slot, agenda)
    agenda.pop("visit_stage_ends", None)
    return data
