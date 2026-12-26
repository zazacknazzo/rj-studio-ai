"""A service in the catalog proves an offer of service, never a specific free time."""

import pytest
from test_luna_review52 import answer, reading, run, vote

from rj_studio_ai.livia_pg import dialogue


@pytest.mark.parametrize("slot", [False, True])
def test_catalog_can_support_a_price_and_service_but_never_a_free_slot(monkeypatch, slot):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    proposal = "Fazemos sim. Design e coloração juntos ficam R$ 200."
    if slot:
        proposal += " Tem vaga amanhã às 11h."
    claim = "appointment_slot" if slot else "fact"
    row, calls = run(
        reading(groups=[["iris", "verb"]]),
        vote("prices", "customer"),
        repair=answer(proposal),
        again=vote("prices", claims=[("price", "prices"), (claim, "service:iris")]),
        message="vcs fazem design e coloração? quanto fica junto?",
    )
    for stage in ("audit", "reaudit"):
        contract = calls[stage]["text"]["format"]["schema"]["$defs"]["Claim"]
        categories = contract["properties"]["category"]["enum"]
        assert "appointment_slot" in categories and "availability" not in categories
    if slot:
        assert row["status"] == "review" and not row["final"]
        assert row["validation"] == "Não há consulta que comprove esta disponibilidade."
    else:
        assert row["final"] == proposal


def test_preexisting_reviews_keep_their_original_slot_guarantee():
    for kind in ("availability", "appointment_slot"):
        review = vote("agenda", claims=[(kind, "agenda")])
        data = dict(proposal=answer(""), agenda=dict(offers=[dict(id="x", action="book")]))
        assert dialogue.operational_error(review, data)
        data["proposal"]["shown"] = ["x"]
        assert not dialogue.operational_error(review, data)
