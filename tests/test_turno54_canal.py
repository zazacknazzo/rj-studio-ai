"""Exercise the last two local authorization boundaries, without provider I/O."""

import os
from dataclasses import replace

import pytest

pytest.importorskip("psycopg")
from test_luna_channel52 import vote
from test_luna_owner54 import setup
from test_pg_pilot import A, B, drain, post
from test_pg_pilot import salon as disposable

salon = disposable
pytestmark = [
    pytest.mark.skipif(
        os.getenv("LIVIA_PG_TEST") != "1" or os.getenv("LIVIA_WORKER_TEST") != "1",
        reason="disposable PG and local workerd only",
    ),
    pytest.mark.parametrize("salon", ["owner"], indirect=True),
]


def test_owner_gate_rechecks_content_recipient_and_review_after_worker(
    salon, tmp_path, monkeypatch
):
    lab = setup(salon, tmp_path, monkeypatch)
    store = lab.state.store
    authorize = store.authorize_delivery_submission
    command = store.witness.command
    denied = []
    consumed = []

    def verify_exact(**kwargs):
        message = kwargs["message"]
        for altered in (replace(message, recipient_address=B), replace(message, body="Outra fala")):
            denied.append(not authorize(**dict(kwargs, message=altered)))
        return authorize(**kwargs)

    def end_window(action, **kwargs):
        result = command(action, **kwargs)
        if action == "consume":
            # Host removes consent while the one-shot grant is in flight.
            lab.confirmation.unlink()
            consumed.append(result["owner_usage"]["submissions"])
        return result

    monkeypatch.setattr(store, "authorize_delivery_submission", verify_exact)
    monkeypatch.setattr(store.witness, "command", end_window)
    lab.answers = [
        (
            "reading52",
            dict(
                refs=["customer"],
                events=[],
                message="Como posso ajudar?",
                shown=[],
                groups=[],
                agenda=None,
            ),
        ),
        vote(),
    ]
    assert post(lab, A, "revocation-at-submit", "Olá") == 204
    drain(lab, 1)
    assert denied == [True, True]
    assert consumed == [1]
    assert len(lab.calls) == 2 and not lab.sent
    assert not store.active()
    lab.state.continuity.tick()
    assert lab.state.journal.paused
    assert not command("status")["active"]
    assert post(lab, A, "revocation-at-submit", "Olá") == 204
    drain(lab, 1)
    assert len(lab.calls) == 2 and consumed == [1] and not lab.sent
