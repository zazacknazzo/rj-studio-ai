"""Read-only review is independent of a disputed choice across several items."""

import pytest
from test_luna_decisions54 import event
from test_luna_free73 import OK, PLAN
from test_luna_free73 import protocol as free_protocol
from test_luna_review52 import answer, run, vote

protocol = free_protocol


@pytest.mark.usefixtures("protocol")
@pytest.mark.parametrize("disputed", [False, True])
def test_two_disputed_sales_and_one_opt_out(disputed):
    row, _ = run(
        dict(
            PLAN,
            events=[event("withdraw", "s81"), event("refuse", None), event("withdraw", "escova")],
        ),
        vote(
            "customer",
            can_answer_without_action=True,
            decisions=dict(
                e0="selection_only",
                e1="unclear" if disputed else "customer_decision",
                e2="selection_only",
            ),
        ),
        message="Agora não quero nenhum dos dois. Não me chamem.",
        repair=answer("Combinado!"),
        again=OK,
    )
    assert row["effects_denied"]
    assert bool(row["final"]) != disputed
    if not disputed:
        assert row["commercial_read_only"] and row["events"][1]["kind"] == "refuse"
