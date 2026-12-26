"""A guessed field identifier must not become an unverified memory revocation."""

from datetime import UTC, datetime, timedelta

import pytest

pytest.importorskip("psycopg")
from test_crm52 import box as inbox
from test_crm52 import change
from test_crm52 import crm_company as company
from test_crm52 import pytestmark as pg_only
from test_memory_pg import field

from rj_studio_ai.livia_pg import crm52, dialogue, memory

box, crm_company, pytestmark = inbox, company, pg_only


def saved(box, key):
    with box.store._connect() as db:
        return db.execute(
            "SELECT state,allowed FROM care_memory WHERE customer=? AND topic=?",
            (box.person, key),
        ).fetchall()


def test_revoke_outside_the_visible_fields_cannot_bypass_the_independent_vote(box):
    for index in range(10):
        field(box.desk, f"Detalhe {index}", "text")
    key = field(box.desk, "Peso", "number", unit="g")
    box.turn("Oi.")
    with box.store._connect() as db:
        memory._insert(
            db,
            box.person,
            key,
            "Peso",
            "182,75",
            "field",
            datetime.now(UTC) - timedelta(days=1),
            360,
            field_version=1,
        )
    assert saved(box, key) == [("active", True)]
    row = box.receive("Só uma dúvida sobre a ficha.", change("revoke", field=key))
    context = box.args["facts"]
    assert key not in {entry["id"] for entry in context["care_context"]["fields"]}
    events = [crm52.Event.model_validate(e) for e in row["events"]]
    assert not dialogue.removal_candidates(events, context)
    assert box.apply()["validation"] == "removal_unverified"
    assert saved(box, key) == [("active", True)]
    # Even an invented positive vote cannot add a field to the authorized projection.
    row = box.receive(
        "Só uma dúvida sobre a ficha.", change("revoke", field=key), removals_confirmed=True
    )
    row["field_updates"] = {key: None}
    assert box.apply()["validation"] == "removal_unverified"
    assert saved(box, key) == [("active", True)]


def test_refusal_unknown_topics_and_wrong_owner_cannot_clear_personal_data(box):
    key = field(box.desk, "Peso", "number", unit="g")
    box.turn(
        "Tenho 82,75 g. Prefiro lilás, mas hoje quero azul.",
        change("field", field=key, value="82,75"),
        change("preference", field="tom", value="lilás"),
        change("temporary", field="tom", value="azul"),
    )
    active = [("active", True)]
    topic = "preference:tom"
    temporary = "temporary:tom"
    for delta, confirmed, targets in (
        (change("revoke", field=key), False, [key]),
        (change("revoke", field=key), True, []),
        (change("revoke", field=key, subject="other"), True, [key]),
        (change("revoke", field=key, condition="se for preciso"), True, [key]),
        (change("revoke", field=key, value="82,75"), True, [key]),
        (change("revoke", field="preference:invented"), True, []),
        (change("revoke", field=topic), True, [key]),
    ):
        row = box.receive("Só uma dúvida sobre a ficha.", delta, removals_confirmed=confirmed)
        row.update(field_updates=dict.fromkeys(targets), final="Retirei.")
        result = box.apply()
        assert result["status"] == "review" and not result["final"]
        assert saved(box, key) == saved(box, topic) == saved(box, temporary) == active

    box.turn("Esquece minha cor só de hoje.", change("revoke", field=temporary))
    assert saved(box, temporary) == [("inactive", False)]
    assert saved(box, topic) == saved(box, key) == active
    row = box.receive(
        "Retire o peso e minha preferência de cor.",
        change("revoke", field=key),
        change("revoke", field=topic),
        removals_confirmed=True,
    )
    row["field_updates"] = {key: None}
    result = box.apply()
    assert result["status"] == "approved" and result["crm"]["memory_changes"] == 2
    assert saved(box, key) == saved(box, topic) == [("inactive", False)]
