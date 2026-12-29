"""Keep the disclosed price separate from an unresolved condition on a visit."""

import os

import pytest

pytest.importorskip("psycopg")
from test_crm52 import box as inbox
from test_crm52 import change
from test_crm52 import crm_company as company

from rj_studio_ai.livia_pg import crm52

box = inbox
crm_company = company
REVIEW = dict(reply_review=dict(approved=True))


@pytest.mark.parametrize("kind", ["query", "interest"])
def test_only_a_separately_reviewed_quote_can_add_a_query(kind):
    inquiry = crm52.Event(**change(kind, "cut", condition="se couber"), quote="Se couber")
    needed = crm52._needs_quote_query
    assert needed(REVIEW, [inquiry], "cut")
    assert not needed({}, [inquiry], "cut")
    assert not needed(dict(reply_review=dict(approved=False)), [inquiry], "cut")
    for fields in (
        dict(subject="other"),
        dict(condition=None),
        dict(kind="callback"),
        dict(kind="refuse"),
        dict(kind="withdraw"),
    ):
        assert not needed(REVIEW, [inquiry, inquiry.model_copy(update=fields)], "cut")


@pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="disposable PG only")
def test_both_estimates_can_bind_without_creating_a_booking_or_callback(box):
    row = box.receive(
        "Quanto fica tudo? Se passar do meu limite, queria saber só o corte.",
        change("interest", "cut", condition="se ultrapassar o limite"),
    )
    row.update(
        REVIEW,
        quoted_for="self",
        quote=[
            dict(items=[dict(service="hair"), dict(service="cut")]),
            dict(items=[dict(service="cut")]),
        ],
    )
    box.apply()
    assert row["quote_subjects"] == ["cut", "hair"]
    assert row["events"][0]["condition"] == "se ultrapassar o limite"
    assert {key: item["stage"] for key, item in box.active().items()} == {
        "cut": "interest",
        "hair": "interest",
    }
    assert not box.callbacks()
