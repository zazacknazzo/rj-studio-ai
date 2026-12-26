"""The proposed birthday, authenticated date and saved field must agree."""

import os

import pytest

pytest.importorskip("psycopg")
from test_agenda52 import event, setup, trace
from test_agenda_interruption53 import Pair, accepted, count
from test_agenda_team53 import fresh as isolated
from test_agenda_team53 import panel
from test_luna_review52 import reading, vote
from test_memory_pg import field

from rj_studio_ai.livia_pg import dialogue

fresh = isolated


def proposal(text, key, value, source="customer"):
    item = dict(event("field", text, value=value), field=key, value_source=source)
    return reading("Anotei o aniversário na ficha.", agenda=None, events=[item])


@pytest.mark.parametrize(
    "text,value,expected",
    [
        ("É 2/7.", "02/07", "02/07"),
        ("É 02/07/1993!", "2/7/1993", "02/07/1993"),
        ("Dia 29/2.", "29/2", "29/02"),
        ("Dia 29/2/2000.", "29/2/2000", "29/02/2000"),
        ("Dia 29/2/2001.", "29/2/2001", None),
        ("Dia 31/4.", "31/4", None),
        ("Dia 12/7.", "2/7", None),
        ("Dia 12/7/1993.", "2/7/1993", None),
        ("Dia 2/7/1993.", "2/7", None),
        ("Dia 2/7.", "2/7/2000", None),
        ("Dia 2/7/1993.", "2/7/1994", None),
        ("Dia 2/7/19930.", "2/7/1993", None),
        ("Dia 2/7/93.", "2/7", None),
        ("Dia 2/7/93.", "2/7/1993", None),
        ("Dia 2/7/2999.", "2/7/2999", None),
        ("Dia 2/7/1899.", "2/7/1899", None),
        ("Dia 2/7abc.", "2/7", None),
    ],
)
def test_birthday_requires_the_whole_selected_date(text, value, expected):
    context = dict(care_context=dict(fields=[dict(id="dob", type="birthday", fill=True)]))
    for source, role in (("customer", "user"), ("h0", "user"), ("h0", "assistant")):
        current = text if source == "customer" else "Pode anotar a data que falei."
        plan = dialogue.Internal.model_validate(proposal(current, "dob", value, source))
        dialogue.bind_selection(plan, context, current)
        updates, sourced = dialogue.field_changes(
            plan.events, {"h0": dict(role=role, content=text)}, context
        )
        valid = expected and role == "user"
        assert updates == ({"dob": expected} if valid else {})
        assert sourced == ([0] if valid and source == "h0" else [])
        assert not dialogue.removal_candidates(plan.events, context)


@pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="disposable PG only")
def test_birthday_receipt_and_correction(fresh, monkeypatch):
    root = fresh("birthday")
    pair = Pair(monkeypatch)
    with panel(root, capture=True) as client:
        d = setup(client, root)
        key = field(d, "Aniversário", "birthday")
        ref = None
        expected = None
        for text, value, canonical in [
            ("Meu aniversário é 2/7.", "2/7", "02/07"),
            ("Corrigindo, nasci em 12/7/1993.", "2/7/1993", None),
            ("Corrigindo, nasci em 12/7/1993.", "12/07/1993", "12/07/1993"),
            ("Anota 12/7/93.", "12/7", None),
        ]:
            pair.calls.clear()
            pair.override.clear()
            pair.plan = proposal(text, key, value)
            if canonical:
                pair.override[2] = vote("field_updates", claims=[("operation", "field_updates")])
                expected = canonical
            else:
                pair.override[2] = vote("field_unverified", issue="Data sem prova integral.")
                pair.reply = "Pode conferir a data para mim?"
                pair.override[4] = vote("field_unverified", refusals_respected=True)
            ref, reply = d.send(text, ref)
            assert accepted(d)[-1] == (reply,)
            record = trace(d)[-1][0]
            if canonical:
                assert reply == pair.plan["message"]
                assert (
                    pair.calls[1][1]["field_updates"] == record["field_updates"] == {key: expected}
                )
            else:
                assert reply == pair.reply
                assert not record.get("field_updates") and "field_unverified" in pair.calls[1][1]
            info = d.post("inspection", conversation=ref)
            assert not info["calls"] and info["memory"] == {key: expected}
            (person,) = client.get("/api/crm").json()["customers"]
            assert person["values"][key] == expected
            assert count(
                d,
                "SELECT value FROM care_memory WHERE topic=? AND customer=? "
                "AND kind='field' AND allowed AND state IN ('active','corrected')",
                (key, person["id"]),
            ) == [(expected,)]
