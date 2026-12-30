"""Calendar facts for the two readers. No offer IDs or new consent are created here."""


def _summary(visits, *, owner_schedule=False):
    info = {"visit_count": len(visits)}
    if owner_schedule and all(v.get("day") for v in visits):
        # This is a closed set of *the owner's* dates. It says nothing about
        # appointment availability, including dates previously offered.
        info["owner_schedule"] = dict(
            scope="all_upcoming_for_owner",
            days_with_visits=sorted({v["day"] for v in visits}),
            other_days="no_upcoming_visit_for_owner",
            salon_availability="not_evaluated_by_this_list",
        )
    pending = [v["id"] for v in visits if v.get("status") == "pending" and v.get("id")]
    if pending:
        info["awaiting_attendance_confirmation"] = pending
    if pending or any(len(v.get("stages") or ()) > 1 for v in visits):
        info["visits"] = [dict(v) for v in visits]
        for visit in info["visits"]:
            if visit.get("stages"):
                visit["service_count"] = len(visit["stages"])
            if visit.get("status") == "pending":
                visit.update(scheduled=True, attendance_confirmation="awaiting_customer")
    if not visits or not all(
        v.get("id") and v.get("day") and v.get("stages") and v["stages"][0].get("at")
        for v in visits
    ):
        return info
    ordered = sorted(visits, key=lambda v: (v["day"], v["stages"][0]["at"]))
    info["chronological_ids"] = [v["id"] for v in ordered]
    if len(ordered) > 1:
        # Tied starts are valid. Do not imply that one is the unique target.
        for name, v in (("first_visit", ordered[0]), ("last_visit", ordered[-1])):
            info[name] = dict(day=v["day"], start=v["stages"][0]["at"])
    return info


def _receipt(proof):
    """A status or time transition concerns one visit, even with many stages."""
    stages = (proof.get("slot") or {}).get("stages")
    action = proof.get("completed")
    if not stages or action not in {"book", "reschedule", "confirm", "cancel"}:
        return proof
    info = dict(affected_visit_count=1, service_count=len(stages))
    if action == "cancel":
        if proof.get("cancelled") is True and not proof.get("removed_stage"):
            info.update(
                cancel_scope="whole_visit",
                cancelled_visit_count=1,
                cancelled_service_count=len(stages),
            )
        elif (
            proof.get("cancelled") is False
            and proof.get("removed_stage")
            and len(proof.get("remaining_stages") or ()) == len(stages)
        ):
            info.update(
                cancel_scope="single_stage",
                cancelled_visit_count=0,
                cancelled_service_count=1,
                remaining_service_count=len(stages),
            )
    return dict(proof, **info)


def _redundant_filter(command, team):
    """A selected worker cannot narrow a stage when nobody else offers it."""
    staff = command.get("staff") or []
    services = command.get("services") or []
    return (
        any(staff)
        and len(staff) == len(services)
        and all(
            worker is None
            or [s.get("id") for s in team if service in s.get("minutes", {})] == [worker]
            for worker, service in zip(staff, services, strict=True)
        )
    )


def _options(result, agenda, command):
    """Keep evidence about a lost offer separate from a new availability search."""
    data = dict(lookup_now="availability")
    if _redundant_filter(command, agenda.get("team", ())):
        data["staff_filter_redundant"] = True
    options = result.get("options") or []
    lost = [
        entry["arrival"]
        for entry in agenda.get("unavailable_offers", ())
        if entry.get("day")
        and entry["day"] == result.get("requested_day")
        and entry.get("arrival")
        and entry.get("services")
        and options
        and all(
            o.get("subject") == "self"
            and o.get("day") == entry["day"]
            and o.get("arrival") != entry["arrival"]
            and [s.get("id") for s in o.get("stages", ())] == entry["services"]
            for o in options
        )
    ]
    if lost:
        data["lost_offers_on_requested_day"] = list(dict.fromkeys(lost))
    if not options or not all(o.get("action") in {"book", "reschedule"} for o in options):
        return data
    data["offer_only"] = True
    if "visit_count" not in agenda:
        return data
    data["unchanged_visit_count"] = count = agenda["visit_count"]
    if not all(o.get("subject") == "self" for o in options):
        return data
    if all(o["action"] == "book" and not o.get("visit") for o in options):
        data["preserved_if_accepted_count"] = count
    elif all(o["action"] == "reschedule" and o.get("visit") for o in options):
        target = options[0]["visit"]
        if (
            all(o["visit"] == target for o in options)
            and sum(v.get("id") == target for v in agenda["visits"]) == 1
        ):
            data["preserved_if_accepted_count"] = count - 1
    return data


def project(data):
    """Copy the public facts. Never mutate the snapshot later checked under lock."""
    agenda = data.get("agenda") or {}
    result = data.get("result") or {}
    kind = result.get("kind")
    if agenda:
        agenda = dict(agenda)
        if agenda.get("visits_scope") == "all_upcoming_for_owner":
            # The list read is authoritative when present. In particular do
            # not label an old image as current across a write.
            agenda.update(_summary(agenda["visits"], owner_schedule=not result))
            # On a write, only the receipt and the verified remainder are current.
            if kind != "receipt":
                agenda["owner_visit_state_now"] = (
                    "has_upcoming" if agenda["visits"] else "none_upcoming"
                )
        if agenda.get("last_operation"):
            agenda["last_operation"] = _receipt(agenda["last_operation"])
        if agenda.get("offers") and not result and not data.get("effects_denied"):
            # Calendar.public exposes only delivered and still available
            # offers. A successful recheck covers just that exact composition,
            # and does not prove availability after a new operation.
            agenda["offers"] = [
                dict(
                    o,
                    previously_offered=True,
                    still_available=True,
                    rechecked_now="exact_composition",
                )
                if o.get("action") in {"book", "reschedule"}
                and o.get("id")
                and o.get("stages")
                and o.get("day")
                else o
                for o in agenda["offers"]
            ]
        if agenda.get("unavailable_offers"):
            # Calendar.available checks the original day, time, staff and stages.
            # This says nothing about other compositions at the same time.
            agenda["unavailable_offers"] = [
                dict(
                    o,
                    previously_offered=True,
                    still_available=False,
                    rechecked_now="exact_composition",
                )
                for o in agenda["unavailable_offers"]
            ]
        data = dict(data, agenda=agenda)
    if kind == "receipt":
        result = _receipt(result)
    elif kind == "list" and "visits" in result:
        verified = agenda.get("visits_scope") == "all_upcoming_for_owner"
        result = dict(
            result,
            lookup_now="owner_visits",
            **_summary(result["visits"], owner_schedule=verified),
        )
    elif kind == "options":
        command = (data.get("reading") or {}).get("agenda") or {}
        result = dict(result, **_options(result, agenda, command))
    elif kind == "check" and len(result.get("options", ())) == 1:
        option = result["options"][0]
        if (
            option.get("action") == "confirm"
            and option.get("subject") in (None, "self")
            and option.get("visit")
            and any(
                v.get("id") == option["visit"] and v.get("status") == "confirmed"
                for v in agenda.get("visits", ())
            )
        ):
            result = dict(result, already_confirmed=True)
    return dict(data, result=result) if result else data


def remaining_ends(proof, source, previous):
    """Use the immutable before-image only after matching the exact subtraction."""
    if not source or proof.get("cancel_scope") != "single_stage":
        return
    original = [v for v in previous.get("visits", ()) if v.get("id") == source]
    if (
        len(original) != 1
        or not original[0].get("day")
        or original[0]["day"] != proof["slot"].get("day")
    ):
        return
    stages = original[0]["stages"]
    ends = (previous.get("visit_stage_ends") or {}).get(source) or []
    removed = proof["removed_stage"]
    if len(ends) != len(stages) or stages.count(removed) != 1:
        return
    if [s for s in stages if s != removed] != proof["remaining_stages"]:
        return
    return [end for s, end in zip(stages, ends, strict=True) if s != removed]
