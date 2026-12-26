"""F. Check the application's current field view and physical memory after every proposal."""

import pytest

pytest.importorskip("psycopg")
from test_crm52 import box as inbox
from test_crm52 import change
from test_crm52 import crm_company as company
from test_crm52 import pytestmark as pg_only
from test_memory_pg import field

from rj_studio_ai.livia_pg import crm52, dialogue, memory

box, crm_company, pytestmark = inbox, company, pg_only


def test_field_origin_and_postcondition(box):
    key = field(box.desk, "Peso", "number", unit="g")

    def step(text, proposed, expected, *, subject="self", historical=None, crop=None, claim=False):
        event = change(
            "field",
            field=key,
            value=proposed,
            subject=subject,
            value_source="h0" if historical else "customer",
        )
        row = box.receive(text, event, history=[historical] if historical else [])
        if crop:
            row["events"][0]["quote"] = crop
        changes = [crm52.Event.model_validate(e) for e in row["events"]]
        updates, sourced = dialogue.field_changes(
            changes, dict(h0=dict(role="user", content=historical)), box.args["facts"]
        )
        row.update(
            field_updates={key: proposed} if claim else updates,
            sourced_values=sourced,
            final="Anotado." if claim else "Certo.",
        )
        result = box.apply()
        if claim and proposed != expected:
            assert result["validation"] == "field_unverified" and not result["final"]
        else:
            assert result["status"] == "approved"
        with box.store._connect() as db:
            assert memory.values(db, box.person) == ({key: expected} if expected else {})
            values = db.execute(
                "SELECT value FROM care_memory WHERE customer=? AND topic=? "
                "AND state IN ('active','corrected')",
                (box.person, key),
            ).fetchall()
            assert values == ([(expected,)] if expected else [])
        fields = box.desk.state()["queue"]["crm"]["customers"]
        assert next(c for c in fields if c["id"] == box.person)["values"].get(key) == expected

    step("Tenho 180 gramas.", "80", None, claim=True)
    step("Tenho 180 gramas.", "80", None, crop="80 gramas", claim=True)
    step("Tenho 80 g.", "80", "80", claim=True)
    step("São 90 cm.", "90", "80")
    step("Na verdade 80,5 g.", "80,5", "80,5", claim=True)
    step("Minha irmã usa 120 g.", "120", "80,5", subject="other")
    step("Aquela primeira quantidade.", "80", "80,5", historical="Tenho 180 gramas.")
    step("Aquela primeira quantidade.", "180", "180", historical="Tenho 180 gramas.")
    row = box.receive("Esquece o peso.", change("revoke", field=key), removals_confirmed=True)
    row["field_updates"] = {key: None}
    assert box.apply()["status"] == "approved"
    with box.store._connect() as db:
        assert memory.values(db, box.person) == {}


def test_empty_field_evidence_does_not_infer_from_missing_values(box):
    key = field(box.desk, "Quantidade", "number", unit="g")
    scoped = field(box.desk, "Detalhe da franja", "text", services=["hair"])

    def facts():
        return {f["id"]: f for f in box.args["facts"]["care_context"]["fields"]}

    box.receive("Guarde os 124,25 g.", change("field", field=key, value="124,25"))
    assert facts()[key]["current_status"] == "no_active_value"
    assert "current_status" not in facts()[scoped]
    box.apply()
    row = box.receive("Remova a quantidade.", change("revoke", field=key), removals_confirmed=True)
    assert facts()[key]["value"] == "124,25" and "current_status" not in facts()[key]
    row["field_updates"] = {key: None}
    assert box.apply()["status"] == "approved"
    box.receive("Tem alguma quantidade salva?", history=["Guarde os 124,25 g."])
    assert "value" not in facts()[key]
    assert facts()[key]["current_status"] == "no_active_value"
    assert "124,25" not in str(box.args["facts"])
    box.apply()


def test_measurement_quote_keeps_only_the_scalar_after_clarification(tmp_path, monkeypatch):
    from test_agenda52 import event, setup
    from test_agenda_interruption53 import Pair
    from test_agenda_pg import client
    from test_luna_review52 import reading, vote

    root = tmp_path / "clarification"
    pair = Pair(monkeypatch)
    with client(root) as c:
        d = setup(c, root)
        key = field(d, "Quantidade", "number", unit="g")
        msg = "Guarde quarenta e oito gramas e meia, por favor."

        def plan(value, text):
            return reading(
                text, agenda=None, events=[dict(event("field", msg, value=value), field=key)]
            )

        pair.plan = plan("48,5", "Guardei.")
        pair.override[2] = vote("customer", "field_unverified", issue="Sem comprovação.")
        pair.reply = "Você pode confirmar o peso em algarismos, com a unidade?"
        pair.override[4] = vote("field_unverified", refusals_respected=True)
        ref, reply = d.send(msg)
        assert reply == pair.reply and not d.post("inspection", conversation=ref)["memory"]
        assert pair.calls[2][1]["field_unverified"][0]["writable"]
        pair.calls.clear()
        msg = "Guarde 48,5 g de cabelo."
        pair.plan = plan("48,5 g de cabelo", "Guardei a quantidade na ficha.")
        pair.override[2] = vote(
            "customer", "field_updates", claims=[("operation", "field_updates")]
        )
        _, reply = d.send(msg, ref)
        assert reply == pair.plan["message"]
        assert d.post("inspection", conversation=ref)["memory"] == {key: "48,5"}
        with d.store._connect() as db:
            assert db.execute(
                "SELECT value FROM care_memory WHERE topic=? AND allowed", (key,)
            ).fetchall() == [("48,5",)]


@pytest.mark.parametrize("assurance", [True, False, None])
def test_false_correction_is_discarded_and_memory_keeps_the_complete_last_value(
    tmp_path, monkeypatch, assurance
):
    from test_agenda52 import event, setup, trace
    from test_agenda_interruption53 import Pair, accepted
    from test_agenda_pg import client
    from test_luna_review52 import reading, vote

    root = tmp_path / "field_result"
    pair = Pair(monkeypatch)
    with client(root) as c:
        d = setup(c, root)
        key = field(d, "Peso", "number", unit="g")
        first = "Eu uso 80 g e minha amiga usa 180 g. Anote só o meu."
        pair.plan = reading(
            "Registrei seus 80 g.",
            agenda=None,
            events=[dict(event("field", first, value="80"), field=key)],
        )
        pair.override[2] = vote(
            "customer", "field_updates", claims=[("operation", "field_updates")]
        )
        ref, reply = d.send(first)
        assert reply == pair.plan["message"]
        pair.calls.clear()
        message = "O meu também é 180, corrige?"
        draft = "Corrigi para 180 g."
        pair.plan = reading(
            draft,
            agenda=None,
            events=[dict(event("field", message, value="180"), field=key, value_source="customer")],
        )
        permissive = vote("customer", "field_unverified", claims=[("continuity", "customer")])
        pair.override[2] = permissive
        pair.reply = "Você quis dizer 180 g?" if assurance else "Atualizei o cadastro para 180 g."
        pair.override[4] = dict(permissive, refusals_respected=assurance)
        _, delivered = d.send(message, ref, hold=not assurance)
        assert delivered == (pair.reply if assurance else None)
        assert len(pair.calls) == 4
        assert all(draft not in str(payload) for _, payload, _ in pair.calls[1:])
        assert pair.calls[3][1]["proposal"]["message"] == pair.reply
        if not assurance:
            assert (pair.reply,) not in accepted(d)
        assert not trace(d)[-1][0].get("field_updates")
        assert d.post("inspection", conversation=ref)["memory"] == {key: "80"}
        assert not d.agenda()["visits"] and (draft,) not in accepted(d)
        if not assurance:
            return
        pair.calls.clear()
        pair.override.clear()
        current = "Sim, pode trocar para 180 g."
        pair.plan = reading(
            "Agora estão registrados 180 g.",
            agenda=None,
            events=[dict(event("field", current, value="180"), field=key)],
        )
        pair.override[2] = vote(
            "customer", "field_updates", claims=[("operation", "field_updates")]
        )
        assert d.send(current, ref)[1] == pair.plan["message"]
        assert d.post("inspection", conversation=ref)["memory"] == {key: "180"}
        with d.store._connect() as db:
            assert db.execute(
                "SELECT value FROM care_memory WHERE topic=? AND allowed", (key,)
            ).fetchall() == [("180",)]
