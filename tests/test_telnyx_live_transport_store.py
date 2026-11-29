"""Store -> signed bytes -> real client with intercepted HTTP, no IP network."""

from datetime import timedelta

import httpx
import pytest
from test_telnyx_authentication import private_key as private_key
from test_telnyx_authentication import settings as settings
from test_telnyx_delivery_status import pending
from test_telnyx_messages import TIME
from test_telnyx_messages import ingress as ingress
from test_telnyx_request import signer as signer
from test_telnyx_sender import acceptance

from rj_studio_ai.delivery import OutboundDeliveryRunner
from rj_studio_ai.persistence import DeliveryState, SqliteConversationStore
from rj_studio_ai.providers.telnyx_sender import TelnyxWhatsAppSender
from rj_studio_ai.telnyx_live_transport import TelnyxLiveExchange


@pytest.mark.parametrize("outcome", ["accepted", "redirect", "lost_response"])
def test_store_marks_before_http_and_never_resubmits_after_restart(ingress, signer, outcome):
    _, store, path = ingress
    pending(store)
    seen = []

    def handler(request):
        with store._connect() as db:
            db.execute("BEGIN IMMEDIATE")  # external I/O holds no writer lock
            row = db.execute(
                "SELECT submission_key,first_submission_at,submission_started_at "
                "FROM outbound_deliveries"
            ).fetchone()
            assert request.headers["Idempotency-Key"] == row[0]
            assert row[1:] == (TIME.isoformat(),) * 2
            assert db.execute("SELECT count(*) FROM telnyx_http_requests").fetchone() == (1,)
        seen.append(request)
        if outcome == "lost_response":
            raise httpx.ReadTimeout("synthetic failure after possible submission")
        if outcome == "redirect":
            return httpx.Response(307, headers={"Location": "https://untrusted.invalid"})
        # Reconstructing the identical canonical request is only a fixture for
        # response data; it neither marks nor authorizes another submission.
        with store._connect() as db:
            assert db.execute("SELECT count(*) FROM delivery_attempts").fetchone() == (1,)
        return httpx.Response(200, json=acceptance(prepared[0]))

    prepared = []
    transport = TelnyxLiveExchange(
        "synthetic-private-credential", signer, httpx.MockTransport(handler)
    )
    sender = TelnyxWhatsAppSender(signer, transport)
    original_prepare = sender.prepare

    class CapturingSender(TelnyxWhatsAppSender):
        def prepare(self, message):
            result = original_prepare(message)
            prepared.append(result)
            return result

    sender = CapturingSender(signer, transport)
    result = OutboundDeliveryRunner(store, sender, 1, provider="telnyx").run_once(now=TIME)
    assert result.state is (
        DeliveryState.ACCEPTED if outcome == "accepted" else DeliveryState.UNKNOWN
    )
    restarted = SqliteConversationStore(path, telnyx_request_signer=signer)
    assert (
        OutboundDeliveryRunner(restarted, sender, 1, provider="telnyx").run_once(
            now=TIME + timedelta(days=2)
        )
        is None
    )
    assert len(seen) == len(prepared) == 1
