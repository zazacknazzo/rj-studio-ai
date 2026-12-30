"""Facts for both Lunas. No reply inspection, templating, or linguistic routing."""

from .agenda_catalog import brl
from .slot_proof import weekdays


def annotate(values):
    """Show monetary units, day names and the role of each option at its source."""
    if isinstance(values, list):
        return [annotate(item) for item in values]
    if not isinstance(values, dict):
        return values
    result = {key: annotate(v) for key, v in values.items() if key != "move_visits"}
    if values.get("action") == "book" and values.get("stages"):
        result["new_visit_keeps_existing"] = True
    for field in ("cents", "unit_cents", "total_cents"):
        if type(values.get(field)) is int and values[field] >= 0:
            result[field.replace("cents", "brl")] = brl(values[field])
    if values.get("day") and any(k in values for k in ("arrival", "stages", "finish")):
        result["weekday_name"] = weekdays([values])[values["day"]]
    return result


def present(facts, previous):
    """Separate tool results from intentions and superseded calendar snapshots."""
    data = dict(facts)
    result = data.get("result") or {}
    receipt = result.get("kind") == "receipt"
    data["operation_now"] = result.get("completed") if receipt else None
    if receipt:
        data["delivery_requires_matching_receipt"] = True
        # A transfer or cancellation invalidates the pre-operation slot. It is not
        # a second visit. Expose unrelated visits, not obsolete commands or offers.
        command = (data.get("reading") or {}).get("agenda") or {}
        visits = (previous or {}).get("visits") or []
        if command.get("visit") or data["operation_now"] == "book":
            data["other_visits"] = [v for v in visits if v.get("id") != command.get("visit")]
    # Events are proposals, never evidence of successful execution.
    reading = data.get("reading") or {}
    data["reading"] = {k: reading[k] for k in ("events", "refs", "focus") if k in reading}
    if result.get("kind") == "options":
        data["search"] = dict(
            exact_start=result.get("requested_start"),
            exact_found=result.get("exact"),
            complete_day=result.get("exhaustive_day") is True,
        )
    return annotate(data)
