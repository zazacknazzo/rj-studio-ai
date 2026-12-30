"""Operational evidence for free replies. Does not read a customer-facing draft."""

import json

from . import crm52


def optional_commercial_effects(disputed, visible, events):
    """A disputed quote selection never authorizes CRM writes or outreach."""
    return bool(disputed) and all(
        i in visible and events[i]["kind"] in {"withdraw", "objection", "supersede", "defer"}
        for i in disputed
    )


def protected_refusal(events, visible, disputed, decisions, vote):
    """A verified opt-out stays binding even if a lost sale is disputed."""
    if (
        len(events) < 2
        or list(visible) != list(range(len(events)))
        or not all(vote.get(k) is True for k in ("approved", "authorized", "coherent", "contact"))
        or "customer" not in vote.get("references", [])
        or any(e.subject != "self" or e.condition is not None for e in events)
    ):
        return False
    # Exactly one uncontested global refusal. Every other event must
    # concern a distinct disputed withdrawal. None authorizes a sale change.
    accepted = set(range(len(events))) - disputed
    if len(accepted) != 1:
        return False
    (i,) = accepted
    return (
        events[i].kind == "refuse"
        and events[i].service is None
        and decisions.get(f"e{i}") == "customer_decision"
        and len({events[j].service for j in disputed}) == len(events) - 1
        and all(
            events[j].kind == "withdraw"
            and events[j].service is not None
            and decisions.get(f"e{j}") == "selection_only"
            for j in disputed
        )
    )


def published_only(prices, facts):
    """Public catalog arithmetic can be used after a veto without exposing private data."""
    return [
        p
        for p in prices
        if "visit" not in p
        and "historical_reference" not in p
        and all(
            item["service"] in facts and not facts[item["service"]].get("personal")
            for item in p["parts"]
        )
    ]


def add_unit_prices(plan, prices, context):
    """Allow both Lunas to cite catalog prices for individually requested services."""
    from .dialogue import calculate

    if plan.quote_subject != "self":
        return prices
    keys = dict.fromkeys(
        event.service
        for event in plan.events
        if event.kind in {"interest", "query", "replace", "choose"}
        and event.subject == "self"
        and event.service
        and event.condition is None
    )
    expanded = list(prices)
    for key in keys:
        service = context.get("service:" + key, {})
        if (
            service.get("availability") != "available"
            or service.get("personal")
            or (service.get("price") or {}).get("kind") != "fixed"
        ):
            continue
        if len(expanded) >= 12:
            break
        try:
            (unit,) = calculate([[key]], context)
        except ValueError:
            continue
        if unit not in expanded:
            expanded.append(unit)
    # Two or more newly requested services may be priced together even
    # before a search. Offer a calculation, never a recorded quote. The
    # author and the independent witness must both identify the actual price.
    if (
        not prices
        and 1 < len(keys) == len(expanded) < 12
        and len(keys) == len(plan.events)
        and all(e.kind == "interest" for e in plan.events)
    ):
        try:
            (basket,) = calculate([list(keys)], context)
        except ValueError:
            return expanded
        if basket["total_cents"] == sum(unit["total_cents"] for unit in expanded):
            expanded.append(basket)
    return expanded


def old_declaration(plan, message, refs, agenda, tools):
    """Discard a redundant, privately verified echo. Never create or update an identity."""
    from . import agenda52

    if not (agenda.get("identity") or {}).get("full_name_on_file"):
        return False
    if plan.agenda and plan.agenda.subject != "self":
        return False
    if any(e.subject != "self" or e.kind == "introduction" for e in plan.events):
        return False
    name = plan.introduction.value
    if not crm52.valid_name(name) or crm52.contains_name(message, name):
        return False
    pending = set(agenda.get("unanswered") or ())
    matches = {
        key
        for key, ref in refs.items()
        if ref.get("role") == "user" and crm52.contains_name(ref["content"], name)
    }
    if not matches or pending.intersection(matches) or plan.introduction.value_source in matches:
        return False
    return tools.run(agenda52.matches_linked_customer, name) is True


def misplaced_introduction(raw, message, refs, context):
    """Ask the planner to recheck a misplaced citation, never infer who spoke."""
    agency = context.get("agenda") or {}
    if (
        (agency.get("identity") or {}).get("full_name_on_file") is not False
        or context.get("history_incomplete") is not False
        or agency.get("unanswered")
    ):
        return False
    plan = json.loads(raw)
    if not isinstance(plan, dict):
        return False
    intro = plan.get("introduction") or {}
    job = plan.get("agenda") or {}
    reply = plan.get("visit_reply") or {}
    if not (
        isinstance(intro, dict)
        and intro.get("value_source") == "customer"
        and isinstance(intro.get("value"), str)
        and isinstance(job, dict)
        and job.get("op") == "book"
        and job.get("subject") == plan.get("quote_subject") == "self"
        and job.get("consent") == "customer"
        and job.get("offer") in (agency.get("last_shown") or [])
        and not (job.get("condition") or job.get("visit"))
        and isinstance(reply, dict)
        and reply.get("decision") == "accepts"
        and reply.get("change_quote") is None
        and all(
            isinstance(e, dict)
            and e.get("subject") == "self"
            and e.get("kind") in {"query", "choose", "interest"}
            and not e.get("condition")
            for e in (plan.get("events") or [])
        )
    ):
        return False
    name = intro["value"]
    return (
        crm52.valid_name(name)
        and not crm52.contains_name(message, name)
        and sum(
            crm52.contains_name(ref["content"], name)
            for ref in refs.values()
            if ref["role"] == "user"
        )
        == 1
    )


def inconsistent_acceptance(raw):
    """Detect an unfinished reading before any effect, without deriving consent."""
    plan = json.loads(raw)
    if not isinstance(plan, dict):
        return False
    job = plan.get("agenda") or {}
    assessment = plan.get("visit_reply") or {}
    return (
        isinstance(job, dict)
        and job.get("op") in ("book", "reschedule")
        and job.get("subject") == "self"
        and job.get("offer")
        and job.get("consent") == "customer"
        and job.get("condition") is None
        and isinstance(assessment, dict)
        and assessment.get("decision") == "other"
        and assessment.get("change_quote") is None
        and all(
            isinstance(e, dict)
            and e.get("subject") == "self"
            and e.get("kind") in {"query", "choose", "interest"}
            and not e.get("condition")
            for e in (plan.get("events") or [])
        )
    )


def current_events(events, job, care):
    """Keep the booking and its independent review separate from inert CRM proposals."""
    if job.op != "book" or job.subject != "self" or not job.offer or not job.services:
        return events
    # A supersession without a replacement cannot execute in _changed_request.
    # Remove only that inert proposal, before review. Never infer its partner,
    # delete a lead, or discard conditions, withdrawals or contact decisions.
    if not any(e.kind == "replace" for e in events):
        families = {s.partition(":")[0] for s in job.services}
        events = [
            e
            for e in events
            if not (
                e.kind == "supersede"
                and e.subject == "self"
                and e.service
                and e.service.partition(":")[0] not in families
                and e.condition is None
                and not (e.when or e.value or e.field)
            )
        ]
    if not all(
        e.subject == "self"
        and e.kind in {"withdraw", "choose", "query", "interest"}
        and e.service
        and e.condition is None
        and not e.field
        and not e.value
        for e in events
    ):
        return events
    closed = set(care.get("closed_interests", ())) & set(care.get("blocked", ()))
    active = {x["service"] for x in care.get("interests", ())}
    keep = {*job.services, *active, *(e.service for e in events if e.kind != "withdraw")}
    protected = {s.partition(":")[0] for s in keep}
    return [
        e
        for e in events
        if e.kind != "withdraw"
        or e.service not in closed
        or e.service.partition(":")[0] in protected
        or e.when
    ]


def _accepted_visit(row, vote):
    """Carry shared timing semantics only for the same prepared visit. No authority."""
    from .dialogue import supports_visit

    command = (row.get("reading") or {}).get("agenda") or {}
    proof = (row.get("evidence") or {}).get("agenda_proof") or {}
    saved = proof.get("saved") or {}
    stages = (proof.get("slot") or {}).get("stages") or []
    review = vote.get("visit_review")
    if (
        row.get("visit_reply") == "accepts"
        and supports_visit(review)
        and row.get("visit_time_scope") == review["time_scope"]
        and not vote.get("issue")
        and command.get("subject") == "self"
        and command.get("condition") is None
        and command.get("op") in ("book", "reschedule")
        and command["op"] == row.get("action_allowed") == proof.get("completed")
        and command.get("offer")
        and command["offer"] == proof.get("offer")
        and proof.get("kind") == "receipt"
        and saved.get("id")
        and saved.get("version")
        and len(stages) > 1
        and all(stage.get("at") for stage in stages)
    ):
        return dict(
            time_scope=review["time_scope"],
            start_for_entire_visit=stages[0]["at"],
            stage_starts=[stage["at"] for stage in stages],
        )
    return None


def reviewed_inputs(row):
    """Project only reviewed input decisions, not a receipt or a new permission."""
    vote = row.get("audit") or {}
    if (
        row.get("effects_denied")
        or row.get("plan_veto")
        or not all(vote.get(k) is True for k in ("approved", "authorized", "coherent", "contact"))
        or vote.get("suspend") is not False
    ):
        return {}
    events = row.get("events") or []
    decisions = vote.get("decisions") or {}
    result = {}
    if visit := _accepted_visit(row, vote):
        result["accepted_visit"] = visit
    if any(
        e.get("kind") == "introduction"
        and e.get("subject") == "self"
        and e.get("condition") is None
        and e.get("value_source") in (None, "customer")
        and e.get("value")
        and crm52.valid_name(e["value"])
        and crm52.contains_name(e.get("quote", ""), e["value"])
        for e in events
    ):
        result["name_received_in_chat"] = True
    if not any(e.get("kind") == "field" for e in events):
        refused = [
            e.get("service") or "*"
            for i, e in enumerate(events)
            if e.get("kind") == "refuse"
            and e.get("subject") == "self"
            and e.get("condition") is None
            and decisions.get(f"e{i}") == "customer_decision"
        ]
        if refused:
            result["unsolicited_outreach_declined"] = refused
    return result
