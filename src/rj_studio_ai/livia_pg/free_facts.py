"""Shared calendar and commercial evidence, independent of message wording."""

from . import free_visits
from .agenda52 import _clock, _minute, _ref
from .agenda_catalog import brl
from .luna import encode
from .slot_proof import deadline_margins, weekdays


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


def offer_margins(offered):
    """Recover the historical calculation only for delivered, revalidated offers."""
    margins = {}
    for key, entry in offered.items():
        offer = entry["public"]
        window = entry.get("window") or {}
        limit = window.get("departure")
        if (
            limit
            and offer.get("id") == key
            and offer.get("action") in ("book", "reschedule")
            and offer.get("arrival")
            and offer.get("finish")
        ):
            margins[key] = dict(
                day=offer["day"],
                arrival=offer["arrival"],
                estimated_finish=offer["finish"],
                operator="<" if window.get("strict_departure") else "<=",
                original_departure_limit=limit,
                minutes_to_deadline=_minute(limit) - _end(offer["finish"]),
            )
    return margins


def _duration(agenda, service, staff):
    durations = {
        s["minutes"][service]
        for s in agenda.get("team", ())
        if (not staff or staff == s.get("id")) and service in s.get("minutes", {})
    }
    return durations.pop() if len(durations) == 1 else None


def _requested_fit(start, command, agenda, limits, *, boundary=False):
    """Check known stage intervals, never the empty space between them or availability."""
    services = command.get("services") or []
    staff = command.get("staff") or [None] * len(services)
    offsets = command.get("offsets") or []
    if not services or len(staff) != len(services):
        return {}
    # Moves preserve saved offsets and team even when omitted from the command.
    if command.get("visit") and len(services) > 1 and not offsets:
        return {}
    if len(services) == 2 and len(offsets) == 1 and offsets[0] > 0:
        offsets = [0, offsets[0]]
    if offsets and len(offsets) != len(services):
        return {}
    begin = _minute(start)
    end = begin
    intervals = []
    for index, (service, worker) in enumerate(zip(services, staff, strict=True)):
        duration = _duration(agenda, service, worker)
        if not duration:
            return {}
        at = begin + offsets[index] if offsets else end
        intervals.append((at, at + duration))
        end = max(end, at + duration)
    hours = agenda.get("common_hours") or {}
    info = dict(hypothetical_start=start)
    if hours and begin < _minute(hours["start"]):
        impediment = "before_opening"
    elif hours and end > _end(hours["end"]):
        impediment = "closing"
    elif conflict := next(
        (
            (a, b)
            for a, b in hours.get("breaks", ())
            if any(left < _end(b) and right > _minute(a) for left, right in intervals)
        ),
        None,
    ):
        impediment = "break"
        a, b = conflict
        info["break_conflict"] = dict(start=a, end=b, starts_in_break=_minute(a) <= begin < _end(b))
    elif end <= 1440 and limits.get("departure") and not _deadline(_clock(end), limits):
        impediment = "deadline"
        info["finish_minus_limit_minutes"] = end - _minute(limits["departure"])
    else:
        return {}
    fit = dict(impediment=impediment, finish=_clock(end) if end <= 1440 else None)
    if boundary:
        info["boundary_fit"] = dict(at=start, **fit)
    else:
        info["requested_fit"] = fit
    return info


def _search(result, agenda, command):
    info = {} if result.get("exhaustive_day") else dict(options_scope="sample")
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
        info["applied_finish_limit"] = dict(
            required=True,
            operator="<=" if info["deadline_inclusive"] else "<",
            time=limits["departure"],
        )
    # A lower bound is not evidence of an exact request. Independently show
    # whether that boundary would cross a break, deadline or closing time.
    boundary = limits.get("earliest")
    if not start and boundary:
        info.update(_requested_fit(boundary, command, agenda, limits, boundary=True))
    if start and result.get("exact") is False:
        if result.get("options"):
            info["alternatives_only"] = True
        info.update(_requested_fit(start, command, agenda, limits))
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
                info["prior_offer_minutes_to_deadline"] = _minute(limits["departure"]) - _end(
                    offer["finish"]
                )
                info["prior_offer_deadline"] = dict(
                    id=offer["id"],
                    finish=offer["finish"],
                    meets_deadline=_deadline(offer["finish"], limits),
                )
    if (info.get("requested_fit") or {}).get("impediment") == "deadline":
        # This predicate fails independently of occupancy. Do not turn it
        # into evidence against an earlier availability check.
        info["excluded_by_deadline"] = dict(
            day=day,
            start=start,
            estimated_finish=info["requested_fit"]["finish"],
            latest_finish=limits["departure"],
            occupancy="not_established_by_filtered_search",
        )
    return info


def _review_command(command):
    """Express a requested bound directly. The original command is never modified."""
    if not command.get("departure"):
        return command
    projected = dict(command)
    strict = projected.pop("strict_departure", False)
    field = "required_finish_before" if strict else "required_finish_by"
    projected[field] = projected.pop("departure")
    return projected


def _shared(data):
    """Use existing evidence keys so a projection cannot mint a new authority."""
    care = data.get("care_context") or {}
    if care.get("blocked") or care.get("hold"):
        data = dict(data, care_context=dict(care, blocked_scope="unsolicited_outreach"))
    result = data.get("result") or {}
    if margins := deadline_margins(result):
        data = dict(
            data,
            result=dict(result, minutes_to_deadline=margins, margin_from="estimated_service_end"),
        )
    if result.get("kind") in ("unbound_catalog", "unbound_staff"):
        # These lookups stop before a single availability probe is made.
        data = dict(data, result=dict(result, availability_checked=False))
    agenda = data.get("agenda") or {}
    if "visits" in agenda or agenda.get("offers") or "original_offer_limits" in agenda:
        agenda = dict(agenda)
        # Prior filters are evidence for a follow-up about an existing option.
        # A new lookup or operation has its own scope, dates and constraints.
        command = (data.get("reading") or {}).get("agenda")
        if command or not agenda.get("offers") or result.get("kind") not in (None, "conversation"):
            agenda.pop("original_offer_limits", None)
        if agenda.get("offers") or agenda.get("visits") or result.get("options"):
            agenda["finish_scope"] = "estimated_service_end"
        if any(
            o.get("action") in ("book", "reschedule") and o.get("finish")
            for o in agenda.get("offers", ())
        ):
            agenda["current_offer_times"] = True
        if "visits" in agenda and (
            agenda["visits"] or (agenda.get("identity") or {}).get("source") == "linked_customer"
        ):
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
    return free_visits.project(data)


def planning(data):
    """Align the independent tool review with the actual bounds of its lookup."""
    data = _shared(data)
    result = data.get("result") or {}
    if result.get("kind") == "options":
        reading = data.get("reading") or {}
        command = reading.get("agenda") or {}
        agenda = data.get("agenda") or {}
        result = dict(result, **_search(result, agenda, command))
        if command.get("op") == "slots":
            data = dict(data, reading=dict(reading, agenda=_review_command(command)))
        if result.get("options"):
            result["options"] = [_timed_copy(o, agenda) for o in result["options"]]
        data = dict(data, result=result)
    if (agenda := data.get("agenda") or {}).get("offers"):
        offers = [_timed_copy(o, agenda) for o in agenda["offers"]]
        data = dict(data, agenda=dict(agenda, offers=offers))
    return data


def _timed_copy(slot, agenda):
    if len(slot.get("stages") or []) < 2:
        return slot
    copy = dict(slot, stages=[dict(stage) for stage in slot["stages"]])
    _itinerary(copy, agenda)
    return copy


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
    if all(s.get("at") == ends[i] for i, s in enumerate(stages[1:])):
        slot["contiguous_stages"] = True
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
            source = command.get("visit")
            if visits and (not source or len(data["other_visits"]) == len(visits) - 1):
                result["unchanged_visit_count"] = len(data["other_visits"])
            if ends := free_visits.remaining_ends(result, source, previous or {}):
                kept = dict(
                    id=source, stages=result["remaining_stages"], finish=result.get("finish")
                )
                _itinerary(kept, dict(visit_stage_ends={source: ends}))
    elif "visits" in agenda:
        data["agenda_change_pending"] = False
    # Events are proposals, never evidence of successful execution.
    data["reading"] = {k: reading[k] for k in ("events", "refs", "focus") if k in reading}
    if reading.get("events"):
        data["reading"]["events"] = [
            {k: v for k, v in event.items() if v is not None} for event in reading["events"]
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
    if result.get("kind") == "options" and agenda.get("offers"):
        # A just-fetched alternative can be shown even if absent from the old list.
        # Keep historical evidence without labelling it as the current offer.
        agenda.pop("current_offer_times", None)
        agenda["offers_scope"] = "before_lookup"
    agenda.pop("visit_stage_ends", None)
    return data
