"""Consistency of order IDs and current, owner-scoped withdrawals."""

from datetime import date, timedelta
from types import SimpleNamespace

import pytest
from test_luna_review52 import reading, run, vote

from rj_studio_ai.livia_pg import agenda52, crm52

MESSAGE = "Pode ficar com o design, só tira a coloração."


def event(service, *, subject="self", kind="withdraw", condition=None):
    return crm52.Event(
        kind=kind,
        subject=subject,
        service=service,
        quote=MESSAGE,
        when=None,
        condition=condition,
        field=None,
        value=None,
    )


@pytest.mark.parametrize("op", ["book", "reschedule", "confirm", "check_request"])
def test_contradictory_order_never_reaches_tool(monkeypatch, op):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    events = [event("verb").model_dump()]
    services = ["iris", "verb"]
    if op == "check_request":
        order = dict(
            subject="self",
            authorization="given",
            services=services,
            day=(date.today() + timedelta(days=2)).isoformat(),
            period="tarde",
            professional=None,
            consent=MESSAGE,
        )
        plan = reading("Registrei o pedido.", events=events, intake=order)
        kwargs = dict(intake=True)
    else:
        request = dict.fromkeys(agenda52.Request.model_fields)
        request.update(
            op=op,
            subject="self",
            services=services,
            staff=[],
            offsets=[],
            strict_departure=False,
            offer="delivered",
            consent=MESSAGE,
        )
        plan = reading(events=events, agenda=request)

        def context(fn):
            assert fn is agenda52.context
            return dict(offers=[dict(id="delivered")])

        kwargs = dict(tools=SimpleNamespace(run=context, execute=lambda *_: pytest.fail("write")))
    row, calls = run(plan, vote("customer"), message=MESSAGE, **kwargs)
    assert row.get("failure") == "scope_conflict"
    assert not row.get("appointment") and not row["final"]
    assert list(calls) == ["generation"]


def test_service_hierarchy_is_scoped_to_current_owner_and_effect():
    for removed, selected in [
        ("iris", "iris:mini"),
        ("iris:mini", "iris"),
        ("iris:mini", "iris:mini"),
        (None, "iris"),
    ]:
        with pytest.raises(ValueError, match="scope_conflict"):
            agenda52.validate_scope([event(removed)], "book", [selected])
    agenda52.validate_scope([event("iris:mini")], "book", ["iris:full"])
    agenda52.validate_scope([event("iris")], "check_request", ["verb"])
    agenda52.validate_scope([event("iris", subject="other")], "confirm", ["iris"])
    agenda52.validate_scope([event("iris")], "cancel", ["iris"])
    agenda52.validate_scope([event("iris")], "slots", ["iris"])
