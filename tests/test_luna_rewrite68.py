"""A rejected phrase never acts as consent, a command, or a receipt."""

import pytest
from test_luna_identity54 import action
from test_luna_review52 import answer, data, reading, run, vote
from test_luna_two_visits67 import ACCEPT, NEW, PAIR, REVIEW, Desk, attempt

from rj_studio_ai.livia_pg import slot_proof


@pytest.fixture(autouse=True)
def contextual(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")


BAD = PAIR.replace("15h", "15h15")


def repair(text=PAIR, again=REVIEW, *, changed=False, shown=None):
    desk = Desk()
    if changed:
        desk.first["status"] = "cancelled"
    row, calls = run(
        reading(BAD, agenda=action()),
        REVIEW,
        tools=desk,
        message=ACCEPT,
        repair=dict(message=text, shown=shown or []),
        again=again,
    )
    return desk, row, calls


def test_only_reworded_approved_summary_executes_once():
    desk, row, calls = repair()
    assert desk.calls == [("book", True)] and row["final"] == PAIR and row["receipt_reported"]
    assert list(calls) == ["generation", "audit", "correction", "reaudit"]
    assert BAD not in str(data(calls["correction"]))
    assert "agenda" not in calls["correction"]["text"]["format"]["schema"]["properties"]
    for key in ("audit", "reaudit"):
        audit = data(calls[key])
        assert audit["phase"] == "conditional" and "result" not in audit
        assert audit["conditional"] == desk.offer
    assert data(calls["reaudit"])["proposal"] == answer(PAIR)
    assert row["evidence"]["agenda_proof"]["saved"]["reminder"]["id"] == desk.first["id"]


@pytest.mark.parametrize(
    "params",
    [
        dict(text=BAD),
        dict(text=""),
        dict(shown=["xy1"]),
        dict(again=vote("customer", authorized=False, issue="Sem autorização.")),
        dict(again=dict(REVIEW, booking_claim="reschedule")),
        dict(again=dict(REVIEW, clock_roles=["previous", "arrival"])),
        dict(again=dict(REVIEW, claims=REVIEW["claims"][:1], clock_roles=["arrival"]), text=NEW),
        dict(changed=True),
    ],
)
def test_a_second_attempt_can_never_switch_or_invent_a_booking(params):
    desk, row, calls = repair(**params)
    assert not desk.calls and not row.get("final") and not row.get("receipt_reported")
    assert len(calls) <= 4


def test_an_authority_veto_cannot_be_repaired():
    desk, row, calls = attempt(
        BAD, review=vote("customer", issue="Sem autorização.", authorized=False)
    )
    assert not desk.calls and row["effects_denied"]
    assert "conditional" not in data(calls["reaudit"])


def test_context_is_only_valid_for_a_separately_proved_visit():
    for roles, ok in [(["arrival", "other"], True), (["other", "arrival"], False)]:
        desk, row, _ = attempt(PAIR, review=dict(REVIEW, clock_roles=roles))
        assert bool(desk.calls) == ok
        assert bool(row.get("receipt_reported")) == ok


def test_omitted_display_requires_a_proved_duration():
    from test_luna_missed63 import data as search

    line = "Leva 1h30. Não achei às 13h. Consigo às 15h ou 17h30."
    facts = search()
    for option in facts["result"]["options"]:
        option["subject"] = "self"
    assert slot_proof.display_ids(line, facts) == ["x", "y"]
    assert not slot_proof.display_ids(line.replace("1h30", "1h45"), facts)


def test_minute_quantities_have_their_own_evidence_and_do_not_change_clock_order():
    from test_luna_bindings62 import OPT

    from rj_studio_ai.livia_pg import dialogue

    ctx = dict(
        phase="conditional",
        agenda={},
        conditional=OPT,
        proposal=answer("Ficou para as 15h. Leva 90 minutos."),
    )
    body = dialogue.wire("audit52", dialogue.Verdict, "", ctx)
    assert data(body)["minute_labels"] == ["90 minutos"]
    assert "minute_roles" in body["text"]["format"]["schema"]["required"]
    review = dict(minute_roles=["duration"])
    assert not slot_proof.review_offer(None, review, ctx)
    assert slot_proof.review_offer(None, {}, ctx)
    ctx["proposal"] = answer("Ficou para as 15h. Leva 85 min.")
    assert slot_proof.review_offer(None, review, ctx)
    ctx["proposal"] = answer("Ficou para as 15h. Leva 1h30min.")
    assert not slot_proof.minute_labels(ctx)


def test_a_short_name_can_come_from_the_holder_earlier_in_this_conversation():
    from rj_studio_ai.livia_pg import visit_summary
    from rj_studio_ai.livia_pg.agenda_catalog import mentions

    facts = {
        "service:a": {"name": "Penteado longo"},
        "customer": "E a outra visita?",
        "timeline": {"h0": "2031-03-01 12:15"},
        "h0": {"role": "user", "content": "Quero o penteado."},
    }

    def short():
        return list(mentions("penteado", visit_summary._catalog(facts, [])))

    assert short()[0][1]["id"] == "service:a"
    facts["h0"]["role"] = "assistant"
    assert not short()
    facts["service:penteado"] = facts.pop("service:a")
    assert short()[0][1]["id"] == "service:penteado"
    facts["service:b"] = {"name": "Penteado curto"}
    assert not short()


@pytest.mark.parametrize("first", ["1º", "1°", "1o", "primeiro", "01"])
@pytest.mark.parametrize("month", ["de junho", "junho"])
def test_written_dates_keep_the_day_month_and_year_even_after_normalization(first, month):
    from rj_studio_ai.livia_pg.visit_summary import numeric_dates

    text = f"Na terça, {first} {month} de 2027, às 15h."
    expected = dict(day="2027-06-01", arrival="15:00")
    assert "/06/2027" in numeric_dates(text)
    assert not slot_proof.confirmation_error(text, expected)
    for wrong in ("2027-06-08", "2027-03-02", "2032-06-01"):
        assert slot_proof.confirmation_error(text, {**expected, "day": wrong})


def test_reviewer_can_veto_the_phrase_without_vetoing_the_valid_choice():
    desk = Desk()
    bad = PAIR.replace("19/03", "19/03/2030")
    wording = dict(REVIEW, reword_only=True, approved=False, coherent=False, issue="Ano incorreto.")
    row, calls = run(
        reading(bad, agenda=action()),
        wording,
        tools=desk,
        message=ACCEPT,
        repair=answer(PAIR),
        again=REVIEW,
    )
    assert desk.calls == [("book", True)] and row["receipt_reported"] and row["final"] == PAIR
    assert not row["audit"]["approved"] and row["reaudit"]["approved"]
    assert data(calls["audit"])["conditional"] == data(calls["reaudit"])["conditional"]
    assert data(calls["correction"])["feedback"] == wording["issue"]
    assert bad not in str(data(calls["correction"]))


@pytest.mark.parametrize(
    "change",
    [
        dict(authorized=False),
        dict(reword_only=False),
        dict(references=["conditional", "agenda"]),
        dict(booking_claim="cancel"),
        dict(unverified_money=True),
    ],
)
def test_a_plan_objection_never_gets_a_second_command(change):
    wording = (
        dict(REVIEW, reword_only=True, approved=False, coherent=False, issue="Em desacordo.")
        | change
    )
    desk, row, calls = attempt(BAD, review=wording)
    assert not desk.calls and row["effects_denied"]
    assert "conditional" not in data(calls["reaudit"])
