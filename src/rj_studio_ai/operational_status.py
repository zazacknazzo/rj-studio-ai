"""Observed runtime state; diagnostics never confer generation or send authority."""

from contextlib import contextmanager
from threading import Lock


class ObservedGenerator:
    def __init__(self, generator):
        self.generator = generator
        self._lock = Lock()
        self._in_flight = 0

    def is_configured(self):
        return self.generator.is_configured()

    @property
    def in_flight(self):
        with self._lock:
            return self._in_flight

    def generate(self, *args, **kwargs):
        with self.observing() as generator:
            return generator.generate(*args, **kwargs)

    @contextmanager
    def observing(self):
        with self._lock:
            self._in_flight += 1
        try:
            yield self.generator
        finally:
            with self._lock:
                self._in_flight -= 1


def ycloud_status(store, generator, monthly, *, connection_lost=False, executors=None):
    from .livia_pg import pilot

    journal = store.journal
    with store._connect() as c:
        queue_blocked = pilot.supervised(store.settings) and pilot.blocked(c, journal)
        delivery = dict(
            c.execute(
                "SELECT state,COUNT(*) FROM outbound_deliveries WHERE provider='ycloud' "
                "GROUP BY state"
            ).fetchall()
        )
        handoffs = c.execute(
            "SELECT COUNT(*) FROM conversations v LEFT JOIN conversation_handoffs h "
            "ON h.conversation_id=v.id LEFT JOIN conversation_automation_controls ctl "
            "ON ctl.conversation_id=v.id WHERE v.provider='ycloud' "
            "AND (h.active=1 OR ctl.paused=1)"
        ).fetchone()[0]
    generating = generator.in_flight > 0
    uncertain = delivery.get("unknown", 0)
    failed = delivery.get("failed", 0)
    executors = executors or {"started": False, "processing": None, "outbound": None}
    executor_failure = bool(
        executors["started"] and not (executors["processing"] and executors["outbound"])
    )
    operational_failure = bool(
        (journal.unresolved and not generating) or failed or executor_failure
    )
    budget_blocked = monthly is not None and not monthly.get("available")
    budget_exhausted = budget_blocked and monthly.get("block_reason") in {
        "monthly_budget_exhausted",
        "monthly_model_cap_reached",
        "monthly_submission_cap_reached",
    }
    operational_failure = operational_failure or bool(budget_blocked and not budget_exhausted)
    if executor_failure:
        state = "operational_failure"
    elif journal.paused:
        state = "manual_pause"
    elif uncertain:
        state = "uncertain_delivery"
    elif operational_failure:
        state = "operational_failure"
    elif connection_lost:
        state = "connection_lost"
    elif generating:
        state = "generating"
    elif budget_exhausted:
        state = "budget_exhausted"
    elif delivery.get("pending", 0) or delivery.get("sending", 0):
        state = "active"
    elif store.active():
        state = "human_handoff" if handoffs else "idle"
    else:
        state = "authorization_blocked"
    return {
        "operational_state": state,
        "generation_in_progress": generating,
        "generation_queue_blocked": queue_blocked,
        "generation_count": generator.in_flight,
        "manual_paused": journal.paused,
        "operational_failure": operational_failure,
        "executors": executors,
        "executor_failure": executor_failure,
        "runtime_ready": not operational_failure,
        "uncertain_deliveries": uncertain,
        "human_conversations": handoffs,
        "conversation_states": {"human_handoff": handoffs},
        "delivery_counts": delivery,
    }
