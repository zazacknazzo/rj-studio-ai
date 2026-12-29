"""Check facts per visit while leaving their phrasing to the author."""

from rj_studio_ai.livia_pg import slot_proof as proof


def verify(text, facts, ballot, key="x"):
    line, error = proof.bind(text, [key], facts)
    evidence = dict(facts, proposal=dict(shown=[key], message=line))
    return proof.review_offer(error, ballot, evidence)


def test_one_choice_has_only_one_id_even_when_mentioned_twice():
    from test_luna_bindings62 import OPT, VOTE

    facts = dict(result=dict(kind="options", options=[OPT]))
    text = "Ainda tenho 15h. Reservo para as 15h?"
    check = dict(VOTE, clock_roles=["arrival", "arrival"])
    assert not verify(text, facts, check)
    assert verify(text.replace("as 15h", "as 15h30"), facts, check)
    assert verify(text, facts, VOTE)
    assert verify(text, facts, dict(check, claims=[]))
    assert verify(text, facts, dict(check, clock_roles=["arrival", "limit"]))
    assert verify("Às 15h ou 15h?", facts, check)


def test_an_untimed_question_is_not_a_second_offered_arrival():
    from test_luna_bindings62 import OPT, VOTE

    facts = dict(result=dict(kind="options", options=[OPT]))
    check = dict(VOTE, clock_roles=["arrival", "departure"], finish_requested=True)
    text = "Tenho 15h. A saída é às 16h30. Reservo ou prefere outro dia?"
    assert not verify(text, facts, check)
    assert verify(text, facts, dict(check, finish_requested=False))
    assert verify(text.replace("16h30", "16h45"), facts, check)
    assert verify("Tenho 15h ou 16h30. Reservo?", facts, check)


def test_one_identified_arrival_after_a_choice_of_several():
    from test_luna_bindings62 import OPT
    from test_luna_followups64 import FINISH, fields, offer

    text = "Começando às 15h, termina às 16h30."
    data = offer(text)
    extra = dict(
        OPT, id="y", arrival="17:00", finish="18:30", stages=[dict(OPT["stages"][0], at="17:00")]
    )
    data["agenda"].update(offers=[OPT, extra], last_shown=["x", "y"])
    check = dict(FINISH, clock_roles=["arrival", "departure"])
    assert "finish_requested" in fields(data)
    assert not verify(text, data, check)
    assert verify(text.replace("16h30", "18h30"), data, check)
    assert verify(text, data, dict(check, finish_requested=False))
    assert verify(text, data, dict(check, claims=[]))
    assert verify("Termina às 16h30.", data, FINISH)
    extra.update(arrival="15:00")
    assert verify(text, data, check)


def test_mentioning_one_shared_service_when_comparing_two_dates():
    from test_luna_review52 import vote
    from test_luna_two_visits67 import Desk

    desk = Desk()
    agenda = desk.context_for_review()
    original = agenda["visits"][0]["stages"][0]
    desk.offer["stages"] = [dict(original, at="15:00")]
    facts = dict(
        agenda=agenda,
        result=dict(kind="options", requested_day=desk.offer["day"], options=[desk.offer]),
        reading=dict(agenda=dict(op="slots", subject="self", services=["iris"])),
    )
    ballot = vote(
        "customer",
        "agenda",
        "result",
        claims=[("visit_status", "agenda"), ("appointment_slot", "result")],
        date_roles=["current", "destination"],
        clock_roles=["previous", "arrival"],
    )
    text = "Seu design de 14/03 às 9h30 continua confirmado. Para 19/03, tenho 15h."
    assert not verify(text, facts, ballot, "xy1")
    for wrong in (
        text.replace("9h30", "10h"),
        text.replace("15h", "15h15"),
        text.replace("19/03", "20/03"),
        text.replace("15h", "15h com Joana"),
        text.replace("design", "horário"),
    ):
        assert verify(wrong, facts, ballot, "xy1")
    assert verify(text, facts, dict(ballot, clock_roles=["arrival", "previous"]), "xy1")
    desk.offer["stages"][0].update(id="verb", service="Coloração")
    facts["reading"]["agenda"]["services"] = ["verb"]
    assert verify(text, facts, ballot, "xy1")


def test_offer_can_refer_to_the_customers_own_unique_exact_request():
    from test_luna_bindings62 import OPT, VOTE

    option = dict(OPT, subject="self")
    job = dict(op="slots", subject="self", day=OPT["day"], start="15:00", services=["b"])
    result = dict(
        kind="options",
        options=[option],
        requested_day=job["day"],
        requested_start=job["start"],
        exact=True,
    )
    customer = "No dia 11/02/2027, tem tonalização às 15h?"
    facts = dict(customer=customer, reading=dict(agenda=job), result=result)
    ballot = dict(VOTE, references=["customer", "result"])
    text = "Consigo sim, fica bom para você?"
    assert not verify(text, facts, ballot)
    assert verify(text, facts, VOTE)
    assert verify(text, facts, dict(ballot, claims=[]))
    for invalid in [
        dict(customer="Na quinta tem algum horário?"),
        dict(customer=customer + " Ou 16h?"),
        dict(customer=customer.replace("15h", "16h")),
        dict(customer=customer.replace("11/02", "10/02")),
        dict(result=dict(result, exact=False)),
        dict(result=dict(result, options=[option, dict(option, id="y")])),
        dict(result=dict(result, requested_day="2027-02-12")),
        dict(result=dict(result, requested_start="16:00")),
        dict(reading=dict(agenda=dict(job, subject="other"))),
        dict(reading=dict(agenda=dict(job, services=["a"]))),
    ]:
        assert verify(text, dict(facts, **invalid), ballot)
    assert verify("Sim, às 16h.", facts, ballot)
    assert verify("No dia 10/02 consigo sim.", facts, ballot)
