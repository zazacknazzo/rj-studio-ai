from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from test_ycloud_live import CUSTOMER, OPERATOR, adapter, composition, event, wire


def test_polling_revalidates_pending_customer_once_instead_of_terminal_history(tmp_path):
    _, app, _, _ = composition(tmp_path)
    store = app.state.store
    try:
        assert (
            TestClient(app)
            .post("/ops/activate", headers={"Authorization": "Bearer " + OPERATOR})
            .status_code
            == 200
        )
        history = tuple(
            adapter().receive(wire(event(identity=f"historical-{i}"))).events[0] for i in range(40)
        )
        store.record_webhook_events(history, require_message_provenance=True)
        with store._connect() as connection:
            connection.execute("UPDATE message_processing SET state='suppressed'")
        store.record_webhook_events(
            (adapter().receive(wire(event(identity="current"))).events[0],),
            require_message_provenance=True,
        )
        checked = []
        original = app.state.journal.permits_generation

        def permits(customer):
            checked.append(customer)
            return original(customer)

        app.state.journal.permits_generation = permits
        pending = store.list_pending_generations(now=datetime.now(UTC) + timedelta(seconds=3))
        assert len(pending) == 1
        assert checked.count(CUSTOMER) == 1
        assert set(checked) <= {"global", CUSTOMER}
    finally:
        app.state.journal.close()
        app.state.lease.close()
