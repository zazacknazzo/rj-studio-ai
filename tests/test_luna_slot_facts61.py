"""One authored message, checked against the exact calendar source before delivery."""

import pytest
from test_luna_check_status54 import ask
from test_luna_review52 import data, vote
from test_luna_slot_proof54 import trial

from rj_studio_ai.livia_pg import slot_proof

VISIT = dict(
    id="visit-v3",
    day="2027-01-06",
    stages=[
        dict(id="a", service="Design", at="10:00"),
        dict(id="b", service="Coloração", at="10:45", professional="Clara"),
    ],
    finish="12:15",
)
OFFER = dict(
    VISIT,
    id="destination",
    action="reschedule",
    visit=VISIT["id"],
    day="2027-01-07",
    arrival="14:00",
    stages=[dict(s, at=t) for s, t in zip(VISIT["stages"], ["14:00", "14:45"], strict=True)],
    finish="16:15",
)
RECEIPT = dict(
    kind="receipt",
    completed="reschedule",
    slot=dict(day=OFFER["day"], stages=[dict(at="14h00"), dict(at="14h45")]),
    finish="16:15",
    replaced_slot=dict(day=VISIT["day"], start="10:00"),
)


def search(text, *options, limits=None, reading=None):
    shown = [s["id"] for s in options]
    context = dict(
        reading=reading or {},
        result=dict(kind="options", options=list(options), search_limits=limits),
        agenda=dict(visits=[VISIT]),
    )
    return slot_proof.bind(text, shown, context)


@pytest.mark.parametrize(
    "author,expected",
    [
        (
            "Com [[fim]], dá tempo. Tenho às [[inicio]].",
            "Com término às 12h, dá tempo. Tenho às 9h.",
        ),
        (
            "Que tal às [[inicio]]? Primeiro [[etapa:1]]. Depois, [[etapa:2]].",
            "Que tal às 9h? Primeiro Coloração às 9h. Depois, Design às 11h.",
        ),
        (
            "Na quinta dá pra fazer [[etapas]], com [[fim]].",
            "Na quinta dá pra fazer Coloração às 9h e Design às 11h, com término às 12h.",
        ),
    ],
)
def test_reviewer_sees_exact_customer_text(monkeypatch, author, expected):
    row, audit = trial(monkeypatch, author)
    assert row["final"] == expected
    assert audit["proposal"] == dict(message=expected, shown=["a"])


@pytest.mark.parametrize(
    "text",
    [
        "Só [[fim]].",
        "Tenho [[inicio]] ou [[fim]].",
        "Tenho [[etapa:1]] ou [[etapa:2]].",
        "[[etapa:2]]. Depois [[etapa:1]].",
        "[[etapa:2]].",
        "Tenho [[inicio]] e às 11h.",
        "Tenho [[inicio]] e às 15h5.",
        "Tenho [[inicio]] e meia.",
        "Na sexta [[inicio]].",
        "Dia 8/01 [[inicio]].",
        "Design às [[inicio]].",
        "Às [[inicio]] por R$ 8.",
        "[[inicio]] com [[fim]]30.",
        "Às [[inicio]] ou [[inicio]].",
        "Às [[inicio]] com [[fim].",
        "Às [[inicio]] com [[fim",
        "Às [[inicio]] com ［［fim］］",
        "[[inicio]] e [[etapa:3]].",
        "[[inicio]] e [[serviço]].",
        "[[etapas]] com escova.",
        "[[etapas]] e [[etapa:2]].",
        "[[anterior]] e [[inicio]].",
        "[[inicio]] e [[limite]].",
    ],
)
def test_even_approved_words_cannot_change_a_fact(monkeypatch, text):
    row, _ = trial(monkeypatch, text)
    assert row["status"] == "review" and not row["final"]


def test_status_question_is_checked_after_rendering(monkeypatch):
    row, calls, desk = ask(
        monkeypatch,
        "confirm",
        "Confirma às [[inicio]], com [[fim]]?",
        ["pending"],
        vote("result", status_question="ask_confirm"),
    )
    assert row["final"] == "Confirma às 10h, com término às 11h?"
    assert data(calls["reaudit"])["proposal"]["message"] == row["final"]
    assert desk.shown == ["pending"]


def test_composition_and_day_stay_with_the_verified_option():
    different = dict(agenda=dict(op="slots", services=["b", "a"]))
    assert search("[[inicio]]", OFFER, reading=different)[1]
    assert search("[[inicio]]", OFFER, reading=dict(groups=[["a"]]))[1]
    assert search("[[etapas]]", OFFER, reading=dict(groups=[["a"]]))[1]
    assert search("[[inicio]]", dict(OFFER, arrival="10:30"))[1]
    assert search("[[inicio]]", OFFER, dict(OFFER, id="second"))[1]
    assert search("[[inicio]]", dict(OFFER, stages=list(reversed(OFFER["stages"]))))[1]
    assert search("[[inicio]], [[fim]]", dict(OFFER, finish="14:45"))[1]
    assert search("[[etapas]] com Clara.", OFFER)[1] is None
    assert search("[[etapas]] com Bia.", OFFER)[1]


def test_limit_is_a_departure_filter_and_never_an_extra_arrival():
    other = dict(VISIT, action="book", day=OFFER["day"])
    limits = dict(earliest="10:00", latest="14:00", departure="16:30")
    text = "Dentro do [[limite]], tenho [[vaga]]."
    assert search(text, OFFER, other, limits=limits) == (
        "Dentro do limite das 16h30, tenho 14h ou 10h.",
        None,
    )
    assert search(text, OFFER, other, limits=dict(latest="16:30"))[1]
    assert search(text, OFFER, other, limits=dict(limits, earliest="10:15"))[1]
    assert search(text, OFFER, other, limits=dict(limits, latest="13:45"))[1]
    assert search(text, OFFER, other, limits=dict(limits, departure="16:00"))[1]
    assert search(text, OFFER, other, limits=limits, reading=dict(agenda=dict(departure="16:00")))[
        1
    ]
    assert search("[[limite]]", OFFER, limits=limits)[1]
    assert search("[[vaga]] ou [[limite]]?", OFFER, limits=limits)[1]
    assert search("[[vaga]] ou 16h30?", OFFER, limits=limits)[1]


@pytest.mark.parametrize(
    "authored,expected",
    [
        (
            "Agora ficou para quinta às [[inicio]]. Saiu o [[anterior]].",
            "Agora ficou para quinta às 14h. Saiu o horário anterior de 06/01 às 10h.",
        ),
        (
            "Mudei do [[anterior]] para 07/01 às [[inicio]], com [[fim]].",
            "Mudei do horário anterior de 06/01 às 10h para 07/01 às 14h, com término às 16h15.",
        ),
    ],
)
def test_move_can_explain_destination_before_origin_in_every_phase(authored, expected):
    assert search(authored, OFFER) == (expected, None)
    bind = slot_proof.bind_confirmation
    assert bind(authored, OFFER, visits=[VISIT]) == (expected, None)
    assert bind(authored, OFFER, RECEIPT) == (expected, None)
    assert slot_proof.bind(authored, [], dict(result=RECEIPT)) == (expected, None)
    context = dict(agenda=dict(last_operation=RECEIPT), proposal=dict(shown=[]), authored=authored)
    assert slot_proof.bind(authored, [], context) == (expected, None)
    claim = dict(booking_claim="reschedule")
    assert slot_proof.report_error(expected, claim, context) is None
    assert slot_proof.report_error(expected.replace("14h", "16h"), claim, context)
    assert slot_proof.report_error(expected.replace("06/01", "05/01"), claim, context)


def test_same_number_is_not_proof_of_the_source_version_or_destination():
    authored = "Ficou às [[inicio]] em vez do [[anterior]]."
    bind = slot_proof.bind_confirmation
    for visits in ([], [VISIT, VISIT], [dict(VISIT, id="old")]):
        assert bind(authored, OFFER, visits=visits)[1]
    assert bind(authored, OFFER, dict(kind="receipt"), visits=[VISIT])[1]
    assert bind(authored, dict(OFFER, action="book"), RECEIPT)[1]
    assert bind(authored, OFFER, dict(RECEIPT, completed="book"))[1]
    assert bind("[[anterior]]", OFFER, RECEIPT)[1]
    assert bind("Quarta às [[inicio]]. Em vez do [[anterior]].", OFFER, RECEIPT)[1]
    assert bind("Coloração às [[inicio]]. Em vez do [[anterior]].", OFFER, RECEIPT)[1]
    assert bind("Antes às 10h. Agora [[inicio]].", OFFER, RECEIPT)[1]
    assert bind("Sua reserva às [[vaga]].", OFFER, RECEIPT)[1]


@pytest.mark.parametrize("listing", [False, True])
@pytest.mark.parametrize(
    "authored,expected",
    [
        ("A previsão é de [[fim]].", "A previsão é de término às 12h15."),
        ("Está assim: [[etapa:2]].", "Está assim: Coloração às 10h45."),
        ("Às [[inicio]], com [[fim]].", "Às 10h, com término às 12h15."),
        ("Ficou [[etapas]].", "Ficou Design às 10h e Coloração às 10h45."),
    ],
)
def test_a_read_uses_one_current_visit_and_rechecks_the_same_text(listing, authored, expected):
    source = "result" if listing else "agenda"
    vote = dict(claims=[dict(category="visit_status", references=[source])])
    context = dict(proposal=dict(shown=[]), authored=authored)
    context[source] = dict(kind="list", visits=[VISIT])
    assert slot_proof.bind(authored, [], context) == (expected, None)
    assert slot_proof.report_error(expected, vote, context) is None
    assert slot_proof.report_error(expected + " E às 12h15.", vote, context)
    context[source]["visits"].append(dict(VISIT, id="ambiguous"))
    assert slot_proof.bind(authored, [], context)[1]
    assert slot_proof.report_error(expected, vote, context)


def test_followup_can_report_current_stages_after_an_already_delivered_receipt():
    context = dict(agenda=dict(visits=[VISIT], last_operation=dict(RECEIPT, receipt_reported=True)))
    assert slot_proof.bind("[[etapas]] com [[fim]].", [], context) == (
        "Design às 10h e Coloração às 10h45 com término às 12h15.",
        None,
    )
    assert slot_proof.bind("Às 10h fiquei livre.", [], dict(result=RECEIPT))[1]


def test_movements_require_the_same_scope_and_a_versioned_source():
    text = "Do [[anterior]] para [[inicio]]."
    bind = slot_proof.bind_confirmation
    old = dict(VISIT, stages=[dict(VISIT["stages"][0], id="other"), VISIT["stages"][1]])
    assert bind(text, OFFER, visits=[old])[1]
    assert bind(text, dict(OFFER, subject="other"), visits=[VISIT])[1]


def test_valid_options_do_not_restrict_the_authors_followup_question():
    text = "Cabe às [[inicio]], com [[fim]]. Confere ou quer outro dia?"
    assert search(text, OFFER) == (
        "Cabe às 14h, com término às 16h15. Confere ou quer outro dia?",
        None,
    )


@pytest.mark.parametrize(
    "roles,valid",
    [
        (["arrival", "departure"], True),
        (["arrival", "arrival"], False),
        (["departure", "arrival"], False),
        (["other", "departure"], False),
        (None, False),
    ],
)
def test_the_independent_reader_checks_the_endpoints(roles, valid):
    authored = "Você vem às [[inicio]]. Dá pra sair às [[saida]]."
    text, error = search(authored, OFFER)
    assert not error and text == "Você vem às 14h. Dá pra sair às 16h15."
    assert (slot_proof.departure_error(authored, dict(clock_roles=roles)) is None) == valid
    assert search("Que tal [[inicio]] ou [[saida]]?", OFFER)[1]
    assert search("Às [[saida]].", OFFER)[1]


@pytest.mark.parametrize(
    "message,roles,valid",
    [
        ("Você chega às 10h e sai às 12h15.", ["arrival", "departure"], True),
        ("Termina às 12h15, o início é às 10h.", ["departure", "arrival"], True),
        ("Você sai às 12h15.", ["departure"], True),
        ("O início é às 12h15.", ["arrival"], False),
        ("Início às 12h15 e fim às 10h.", ["arrival", "departure"], False),
        ("Você sai às 12h.", ["departure"], False),
        ("Você sai às 12h15 dia 10.", ["departure"], False),
        ("Você chega às 10h ou sai às 12h15?", ["arrival", "departure"], False),
    ],
)
def test_reported_roles_require_matching_times_and_a_live_visit(message, roles, valid):
    proof = vote("agenda", claims=[("visit_status", "agenda")], clock_roles=roles)
    evidence = dict(proposal=dict(shown=[]), agenda={"visits": [VISIT]})
    assert (slot_proof.report_error(message, proof, evidence) is None) == valid


def test_one_insertion_and_a_complete_typed_stage_are_rechecked():
    job = dict(agenda=dict(op="slots", services=["a", "b"]))
    text = "Às [[inicio]] com o Design; a Coloração fica às 14h45."
    assert search(text, OFFER, reading=job) == (text.replace("[[inicio]]", "14h"), None)
    for bad in (
        text.replace("14h45", "14h30"),
        text.replace("Design", "Coloração"),
        text.replace("com o Design;", "ou"),
        text + " Também 15h.",
    ):
        assert search(bad, OFFER, reading=job)[1]


def test_limit_is_bound_to_the_request_and_the_independent_reader():
    limits = dict(departure="17:00")
    line = "Tenho às [[vaga]]. Cabe no limite das 17h."
    text, err = search(line, OFFER, limits=limits)
    data = dict(
        proposal=dict(message=text, shown=[OFFER["id"]]),
        result=dict(kind="options", search_limits=limits, options=[OFFER]),
    )
    assert err and text == line.replace("[[vaga]]", "14h")
    for roles in (None, ["arrival", "arrival"], ["limit", "arrival"], ["arrival", "limit"]):
        v = vote("result", claims=[("appointment_slot", "result")], clock_roles=roles)
        assert (slot_proof.review_offer(err, v, data) is None) == (roles == ["arrival", "limit"])
    for bad in (line.replace("17h", "18h"), "Tenho às [[vaga]] ou às 17h."):
        rendered, problem = search(bad, OFFER, limits=limits)
        data["proposal"]["message"] = rendered
        assert problem and slot_proof.review_offer(problem, v, data)


@pytest.mark.parametrize("authored", ["Você sai às 10h.", "Você sai às [[inicio]]."])
def test_an_arrival_does_not_prove_a_departure(authored):
    v = vote("agenda", claims=[("visit_status", "agenda")], clock_roles=["departure"])
    e = dict(proposal=dict(shown=[]), agenda=dict(visits=[VISIT]), authored=authored)
    assert slot_proof.report_error("Você sai às 10h.", v, e)
    assert slot_proof.departure_error("Você sai às [[inicio]].", v)


def test_both_dates_of_a_proposed_move_must_be_assigned_to_the_right_visits():
    line = "Na quinta, dia 7, dá pra fazer [[etapas]]. O dia 6 segue reservado."
    text, error = search(line, OFFER)
    assert not error and "[[" not in text
    evidence = dict(
        proposal=dict(message=text, shown=[OFFER["id"]]),
        result=dict(kind="options", options=[OFFER]),
        agenda=dict(visits=[VISIT]),
    )
    right = ["destination", "destination", "current"]
    for roles in (None, right, right[::-1], ["destination"]):
        vote = dict(date_roles=roles)
        assert (slot_proof.review_offer(error, vote, evidence) is None) == (roles == right)
    assert search(line.replace("dia 6", "dia 9"), OFFER)[1]
    assert search(line, dict(OFFER, visit="other"))[1]


@pytest.mark.parametrize(
    "hours,roles,ok",
    [
        ("1 hora", ["arrival", "duration", "departure", "limit"], True),
        ("2 horas", ["arrival", "duration", "departure", "limit"], False),
        ("1 hora", ["arrival", "duration", "limit", "departure"], False),
        ("1 hora", ["arrival", "arrival", "departure", "limit"], False),
        ("1 hora", ["arrival", "duration", "departure"], False),
    ],
)
def test_duration_is_neither_an_opening_nor_a_deadline(hours, roles, ok):
    option = dict(OFFER, finish="15:00", stages=OFFER["stages"][:1])
    limits = dict(departure="15:30")
    text = f"Tenho às 14h. Com {hours} de duração, termina às 15h, antes das 15h30."
    visible, problem = search(text, option, limits=limits)
    assert problem and slot_proof.clock_labels(visible) == ["14h", hours, "15h", "15h30"]
    evidence = dict(
        proposal=dict(message=visible, shown=[option["id"]]),
        result=dict(kind="options", options=[option], search_limits=limits),
    )
    v = vote("result", claims=[("appointment_slot", "result")], clock_roles=roles)
    assert (slot_proof.review_offer(problem, v, evidence) is None) == ok


@pytest.mark.parametrize(
    "arrival,end",
    [("[[inicio]]", "[[saida]]"), ("[[vaga]]", "[[saida]]"), ("[[inicio]]", "15h")],
)
def test_typed_facts_can_accompany_inserted_endpoints(arrival, end):
    option = dict(OFFER, finish="15:00", stages=OFFER["stages"][:1])
    limits = dict(departure="15:30")
    text = f"Tenho às {arrival}. Leva 1 hora. Sai às {end}, antes das 15h30."
    visible, problem = search(text, option, limits=limits)
    assert visible == "Tenho às 14h. Leva 1 hora. Sai às 15h, antes das 15h30."
    evidence = dict(
        proposal=dict(message=visible, shown=[option["id"]]),
        result=dict(kind="options", options=[option], search_limits=limits),
    )
    roles = ["arrival", "duration", "departure", "limit"]
    v = vote("result", claims=[("appointment_slot", "result")], clock_roles=roles)
    assert not slot_proof.review_offer(problem, v, evidence)
    assert not slot_proof.departure_error(text, v)
    wrong = dict(v, clock_roles=["arrival", "duration", "limit", "departure"])
    assert slot_proof.review_offer(problem, wrong, evidence)
    if "[[saida]]" in text:
        assert slot_proof.departure_error(text, wrong)
    _, changed = search(text.replace("1 hora", "2 horas"), option, limits=limits)
    assert changed and slot_proof.review_offer(changed, v, evidence)
