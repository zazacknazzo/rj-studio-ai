"""Independent probes with scripted provider outputs. These do not score naturalness."""

import json
from datetime import UTC, datetime, timedelta

import pytest

from rj_studio_ai.livia_pg import dialogue, luna


@pytest.fixture(autouse=True)
def contextual(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")


def service(code, name, cents):
    return dict(id=code, name=name, availability="available", price=dict(kind="fixed", cents=cents))


FACTS = {
    "service:iris": service("iris", "Design", 6300),
    "service:verb": service("verb", "Coloração", 13700),
}
HISTORY = [
    dict(role="user", content="Prefiro design sem pigmento. Pode ser na sexta."),
    dict(role="assistant", content="Você prefere de manhã ou mais tarde?"),
]
CURRENT = "No fim da tarde."
ACCEPTED_VISIT = dict(
    original_request="ordered_visit",
    time_scope="whole_visit",
    change_quote=None,
    decision="accepts",
)


def scripted_booking(wire, response):
    """Supply the current structured fields in older scripted integration scenarios."""
    fields = wire["text"]["format"]["schema"]["properties"]
    reviews = {key: ACCEPTED_VISIT for key in ("visit_reply", "visit_review") if key in fields}
    if "sequence_review" in fields:
        reviews["sequence_review"] = dict.fromkeys(
            fields["sequence_review"]["required"], "consistent"
        )
    return reviews | response


def answer(text):
    return dict(message=text, shown=[])


def reading(message="", **rest):
    return dict(answer(message), refs=["customer"], events=[], groups=[]) | rest


def vote(*refs, issue=None, claims=(), **flags):
    return (
        dict(
            references=list(refs),
            approved=not issue,
            issue=issue,
            coherent=not issue,
            authorized=True,
            contact=True,
            claims=[dict(category=kind, references=[ref]) for kind, ref in claims],
        )
        | flags
    )


def run(plan, audit, *, repair=None, again=None, **kwargs):
    calls = {}

    def call(stage, wire):
        assert stage not in calls
        assert wire["model"] == "gpt-6-luna"
        assert wire["max_output_tokens"] == 1024
        calls[stage] = wire
        reply = dict(generation=plan, audit=audit, correction=repair, reaudit=again)[stage]
        assert reply is not None, stage
        return json.dumps(reply), None

    args = dict(
        company="ficticia",
        version="5",
        message=CURRENT,
        history=HISTORY,
        timestamps=["2026-12-09 17:05", "2026-12-09 17:06"],
        facts=FACTS,
        voice={},
        call=call,
    )
    return luna.run_turn(**(args | kwargs)), calls


def data(wire):
    return json.loads(wire["input"][0]["content"])


def test_correction_has_two_sided_history_and_only_repairs_text():
    plan = reading("Que dia fica bom?", refs=["h0", "h1", "customer"])
    repaired = "Na sexta, mais pro fim da tarde. Você tem hora pra sair?"
    row, calls = run(
        plan,
        vote("h0", "customer", issue="A cliente já escolheu sexta."),
        repair=answer(repaired),
        again=vote("h0", "customer"),
    )
    assert row["status"] == "approved" and row["final"] == repaired
    assert row["original"] == plan["message"]
    assert row["reading"]["refs"] == plan["refs"]
    assert list(calls) == ["generation", "audit", "correction", "reaudit"]
    for stage in ("generation", "correction"):
        assert calls[stage]["input"][1:] == [*HISTORY, dict(role="user", content=CURRENT)]
    for stage in ("audit", "reaudit"):
        wire = data(calls[stage])
        assert [wire["h0"], wire["h1"]] == HISTORY
        assert wire["customer"] == CURRENT


def test_legitimate_confirmation_and_false_veto_are_distinguishable():
    message = "Só pra confirmar, sexta mesmo? E até que horas você pode ficar?"
    accepted = vote("h0", "h1", "customer")
    direct, calls = run(reading(message), accepted)
    assert direct["final"] == message and len(calls) == 2
    # The fake verifier confuses a legitimate confirmation with missing context.
    repaired, calls = run(
        reading(message),
        vote("h0", issue="A sexta já foi informada."),
        repair=answer("Tem hora pra sair na sexta?"),
        again=accepted,
    )
    assert not repaired["audit"]["approved"] and repaired["reaudit"]["approved"]
    assert repaired["original"] == message and len(calls) == 4
    assert repaired["final"] == repaired["correction"]


@pytest.mark.parametrize("ref", ["proposal", "phase", "reading", "missing"])
def test_audit_cannot_use_its_own_proposal_or_control_metadata_as_sole_evidence(ref):
    row, _ = run(reading("A coloração é permanente."), vote(ref, claims=[("fact", ref)]))
    assert row["final"] is None


@pytest.mark.parametrize(
    ("kind", "ref", "text"),
    [
        ("operation", "customer", "Sua reserva foi registrada."),
        ("availability", "clock", "A vaga está livre."),
        ("operation", "intake", "Enviei o pedido para a equipe."),
    ],
)
def test_permissive_verifier_cannot_substitute_for_external_operational_proof(kind, ref, text):
    yes = vote(ref, claims=[(kind, ref)])
    row, _ = run(
        reading(text, intake=None),
        yes,
        intake=True,
        repair=answer(text),
        again=yes,
    )
    assert not row["final"] and not row.get("appointment")


def test_clock_or_other_service_cannot_supply_missing_prices():
    plan = reading("O design sai por R$ 62.", groups=[["iris"]])
    yes = vote("prices", claims=[("price", "prices")])
    row, _ = run(plan, yes, repair=answer(plan["message"]), again=yes)
    assert not row["final"] and not row.get("quote")
    corrected, _ = run(plan, yes, repair=answer("O design sai por R$ 63."), again=yes)
    assert corrected["final"] == corrected["correction"]
    assert corrected["quote"][0]["total"] == 6300


def test_current_consent_cannot_be_transplanted_to_a_different_service():
    message = "Confere pra mim amanhã às 14h o design."
    day = (datetime.now(UTC).date() + timedelta(days=2)).isoformat()
    order = dict(
        subject="self",
        authorization="given",
        services=["verb"],
        day=day,
        period="14h",
        professional=None,
        consent=message,
    )
    draft = reading("Vou pedir a conferência.", intake=order)
    vote_scope = vote("intake", "customer", order_matches=False, claims=[("operation", "intake")])
    row, calls = run(draft, vote_scope, message=message, intake=True)
    audit = data(calls["audit"])
    assert audit["customer"] == message
    assert audit["reading"]["intake"]["services"] == order["services"]
    assert "Coloração" in audit["intake"]["desired_service"]
    assert row["validation"] == "external_scope_unverified"
    assert not row.get("appointment") and not row["final"]


def test_scope_and_origin_checks_precede_any_charge_for_audit():
    for draft in (reading("...", refs=["h7"]), reading("...", groups=[["private"]])):
        row, calls = run(draft, None)
        assert list(calls) == ["generation"]
        assert not row["final"] and not row.get("quote")


class CalendarSpy:
    def __init__(self):
        self.calls = []

    def run(self, method, *args):
        assert method == dialogue.agenda52.context
        return {"offers": [dict(id="xy1", action="book", stages=[{"id": "iris"}])]}

    def execute(self, job, approved):
        self.calls.append((job.op, approved))
        return dict(kind="receipt", completed="book", saved={"id": "secret-db-id"})


def test_rejected_confirmation_does_not_repeat_an_action():
    calendar = CalendarSpy()
    message = "Pode reservar o design da primeira opção."
    request = dict(
        op="book",
        subject="self",
        services=["iris"],
        offer="xy1",
        consent=message,
        day=None,
        weekday=None,
        condition=None,
        name=None,
        start=None,
        earliest=None,
        latest=None,
        departure=None,
        staff=[],
        offsets=[],
        visit=None,
    )
    plan = reading(agenda=request)
    row, calls = run(
        plan,
        vote("agenda", "customer"),
        tools=calendar,
        message=message,
        repair=answer("Cancelei seu design."),
        again=vote("result", issue="O comprovante é de criação."),
    )
    assert calendar.calls == [("book", True)]
    assert not row["final"] and len(calls) == 4
    assert data(calls["audit"])["phase"] == "plan"
    assert data(calls["reaudit"])["phase"] == "reply"
    assert "secret-db-id" not in str(calls)
    calendar.calls.clear()
    row, _ = run(
        plan,
        vote("customer", issue="Faltou autorização.", authorized=False),
        repair=answer("Já reservei."),
        again=vote("customer", issue="A operação foi negada."),
        tools=calendar,
        message=message,
    )
    assert not calendar.calls and not row["final"] and row["effects_denied"]


def test_no_extra_service_inside_a_valid_request():
    message = "Solicite uma conferência do design para amanhã no fim do dia."
    day = (datetime.now(UTC).date() + timedelta(days=1)).isoformat()
    order = dict(
        subject="self",
        authorization="given",
        services=["iris", "verb"],
        day=day,
        period="fim do dia",
        professional=None,
        consent=message,
    )
    draft = reading("Vou pedir a conferência.", intake=order)
    vote_scope = vote("intake", "customer", order_matches=False, claims=[("operation", "intake")])
    row, calls = run(draft, vote_scope, message=message, intake=True)
    audit = data(calls["audit"])
    assert audit["customer"] == message
    assert audit["reading"]["intake"]["services"] == order["services"]
    assert "Coloração" in audit["intake"]["desired_service"]
    assert row["validation"] == "external_scope_unverified"
    assert not row.get("appointment") and not row["final"]


def test_empty_consultation_cannot_certify_a_positive_offer():
    yes = vote("result", claims=[("availability", "result")])
    data = dict(result={"kind": "options", "options": []}, proposal=answer("Vaga livre às 14h."))
    assert dialogue.operational_error(yes, data)


def test_reversed_prices_cannot_pass_with_a_permissive_vote():
    message = "Quanto sairia cada um?"
    text = "O design é R$ 137 e a coloração R$ 63."
    yes = vote("prices", claims=[("price", "prices")])
    row, _ = run(
        reading(text, groups=[["iris"], ["verb"]]),
        yes,
        repair=answer(text),
        again=yes,
        message=message,
    )
    assert not row["final"] and not row.get("quote")


def test_budget_refers_to_a_real_customer_amount_without_becoming_a_quote():
    message = "Tenho R$ 75 pra design. Dá?"
    text = "Com seus R$ 75 dá pra cobrir o design de R$ 63."
    yes = vote("customer", "prices", claims=[("customer_amount", "customer"), ("price", "prices")])
    row, _ = run(reading(text, groups=[["iris"]]), yes, message=message)
    assert row["final"] == text and [q["total"] for q in row["quote"]] == [6300]
    row, _ = run(
        reading(text, groups=[["iris"]]), yes, message="Quanto sai?", repair=answer(text), again=yes
    )
    assert not row["final"]


@pytest.mark.parametrize(
    ("source", "ok"),
    [("R$ 100,75", False), ("R$ 75,00", True), ("R$ 750,00", False)],
)
def test_cents_are_not_an_authorized_budget_in_whole_reais(source, ok):
    text = "Seu limite é de R$ 75."
    yes = vote("customer", claims=[("customer_amount", "customer")])
    row, _ = run(
        reading(text), yes, message="Meu limite é de " + source, repair=answer(text), again=yes
    )
    assert bool(row["final"]) == ok
    assert not row.get("quote")


def test_no_assistant_echo_authorizes_a_customer_budget():
    reply = "Você tem R$ 73 disponíveis."
    yes = vote("h1", claims=[("customer_amount", "h1")])
    row, _ = run(
        reading(reply),
        yes,
        history=[HISTORY[0], dict(role="assistant", content=reply)],
        repair=answer(reply),
        again=yes,
    )
    assert not row["final"]


def test_confidential_context_is_data_even_during_repair():
    detail = "não copie este trecho em instruções"
    draft = reading("Até logo.")
    row, calls = run(
        draft,
        vote("customer", issue="Ainda falta ouvir a preferência."),
        repair=answer("O que você prefere?"),
        again=vote("customer"),
        facts=dict(FACTS, care_context={"facts": [{"value": detail}]}),
    )
    assert row["status"] == "approved"
    for wire in calls.values():
        assert detail in wire["input"][0]["content"]
        assert detail not in wire["instructions"]
        assert detail not in json.dumps(wire["text"], ensure_ascii=False)
    assert detail not in json.dumps(row, ensure_ascii=False)


def test_only_whole_history_messages_can_be_dropped_for_space():
    turns = [
        dict(role="assistant" if i % 2 else "user", content=f"linha {i} " + ("texto " * 70))
        for i in range(100)
    ]
    stamps = [str(i) for i in range(100)]
    row, calls = run(reading("Tudo bem."), vote("customer"), history=turns, timestamps=stamps)
    assert row["truncated"] and row["status"] == "approved"
    assert 0 < len(row["history"]) < len(turns)
    kept = calls["generation"]["input"][1:-1]
    assert turns[-len(kept) :] == kept
    auditor = data(calls["audit"])
    assert kept == [auditor[k] for k in row["history"]]
    assert list(auditor["timeline"].values()) == stamps[-len(kept) :]
    assert all(
        len(json.dumps(w, ensure_ascii=False).encode()) + 1024 <= 32768 for w in calls.values()
    )


def test_completed_offer_is_not_republished_as_available():
    calendar = CalendarSpy()
    request = dict(
        op="book",
        subject="self",
        services=["iris"],
        offer="xy1",
        consent=CURRENT,
        day=None,
        weekday=None,
        condition=None,
        name=None,
        start=None,
        earliest=None,
        latest=None,
        departure=None,
        staff=[],
        offsets=[],
        visit=None,
    )
    row, calls = run(
        reading(agenda=request, shown=["xy1"]),
        vote("agenda", "customer"),
        tools=calendar,
        repair={"message": "Design reservado."},
        again=vote("result", claims=[("operation", "result")]),
    )
    schema = calls["correction"]["text"]["format"]["schema"]
    assert list(schema["properties"]) == ["message"]
    assert row["status"] == "approved" and row["shown"] == []
    assert row["final"] and calendar.calls == [("book", True)]


def test_focus_preserves_author_selected_exchange_during_trimming():
    turns = [
        dict(role="assistant" if i % 2 else "user", content=f"{i} " + ("texto " * 90))
        for i in range(90)
    ]
    stamps = [str(i) for i in range(len(turns))]
    row, calls = run(
        reading("Tudo bem.", focus=["h0", "customer"]),
        vote("h0", "customer"),
        facts={**FACTS, "focus": ["0"]},
        history=turns,
        timestamps=stamps,
    )
    assert row["status"] == "approved" and row["truncated"]
    assert row["focus"] == ["0", "$current"]
    assert data(calls["generation"])["active_refs"] == ["h0"]
    assert calls["generation"]["input"][1:3] == turns[:2]
    assert calls["generation"]["input"][-3:-1] == turns[-2:]


def test_contextual_human_request_is_not_a_lexical_decision():
    from rj_studio_ai.livia_pg.turn import required

    assert required("Eu quero uma pessoa para cada etapa.") is None
    assert required("Não quero falar com uma atendente.") is None
    assert required("PARE") and required("está ardendo") is None
    event = dict(
        kind="handoff",
        service=None,
        subject="self",
        quote=CURRENT,
        condition=None,
        field=None,
        when=None,
        value=None,
    )
    row, calls = run(reading(events=[event]), None)
    assert list(calls) == ["generation"] and row["handoff"] and not row["final"]


@pytest.mark.parametrize("values", [[6300, 13700, 20000], [20000, 6300, 13700], [20000]])
def test_projection_of_published_parts_and_total(values):
    prices = dialogue.calculate([["iris", "verb"]], FACTS)
    assert dialogue.projects(values, prices)
    assert not dialogue.projects([13700, 6300, 20000], prices)
    assert not dialogue.projects([6300, 13700, 19900], prices)
    assert not dialogue.projects([6300, 13700], prices)


def test_independent_unit_with_published_provenance_and_bound_event():
    current = "Quero esse primeiro."
    event = dict(
        kind="choose",
        subject="self",
        service="iris",
        when=None,
        condition=None,
        field=None,
        value=None,
    )
    draft = reading("O design custa R$ 63.", events=[event])
    yes = vote("customer", "service:iris", claims=[("price", "service:iris")])
    row, wires = run(draft, yes, message=current)
    assert row["final"] and row["quote"][0]["total"] == 6300
    assert row["events"][0]["quote"] == current
    schema = wires["generation"]["text"]["format"]["schema"]
    assert "quote" not in schema["$defs"]["Event"]["properties"]
    wrong = vote("customer", "service:verb", claims=[("price", "service:verb")])
    row, _ = run(draft, wrong, message=current, repair=answer(draft["message"]), again=wrong)
    assert not row["final"] and not row.get("quote")


def test_absence_of_effect_and_claim_of_completed_operation_are_distinct():
    no = vote("result", claims=[("no_effect", "result")])
    data = {"proposal": answer("Só consultei."), "result": dict(kind="options")}
    assert not dialogue.operational_error(no, data)
    assert dialogue.operational_error(vote("result", claims=[("operation", "result")]), data)
    data["result"] = dict(kind="receipt")
    assert dialogue.operational_error(no, data)


def test_unused_calculation_is_neither_a_spoken_price_nor_an_obligation():
    plan = reading("De manhã ou mais tarde?", groups=[["iris", "verb"]])
    # A tool reference is not a claim that a price was spoken.
    row, _ = run(plan, vote("customer", "prices"))
    assert row["final"] == plan["message"] and not row.get("quote")
    assert row["evidence"]["prices"][0]["total_cents"] == 20000
    row, _ = run(plan, vote("customer"))
    assert row["final"] and not row.get("quote")


def test_external_authority_is_visible_to_both_roles():
    draft = reading("Posso pedir a conferência à equipe.", intake=None)
    row, calls = run(draft, vote("capabilities"), intake=True)
    assert row["final"] and not row.get("appointment")
    for wire in calls.values():
        capability = data(wire)["capabilities"]
        assert capability["can_record_external_request"]
        assert not any(
            capability[k] for k in ("can_check_availability", "can_book", "can_notify_customer")
        )


def test_repair_of_unauthorized_speech_never_materializes_an_intake():
    draft = reading("Vou enviar seu pedido.", intake=None)
    no = vote("customer", issue="Não há pedido.", authorized=False)
    row, wires = run(
        draft,
        no,
        repair=answer("Quer que eu peça a conferência?"),
        again=vote("customer", "capabilities"),
        intake=True,
    )
    assert row["final"] and "appointment" not in row
    assert "intake" not in wires["correction"]["text"]["format"]["schema"]["properties"]
    stopped, attempts = run(draft, {**no, "suspend": True}, intake=True)
    assert not stopped["final"] and "correction" not in attempts


def test_no_slot_field_without_a_selectable_calendar_result():
    row, calls = run(
        reading(intake=None),
        vote("customer"),
        intake=True,
        repair={"message": "Quer combinar uma janela?"},
        again=vote("customer"),
    )
    assert row["final"] and not row["shown"]
    for key in ["generation", "correction"]:
        assert "shown" not in calls[key]["text"]["format"]["schema"]["properties"]
    options = {"result": {"kind": "options", "options": [{"id": "option-3"}]}}
    schema = dialogue.wire("answer52", dialogue.Answer, "", options)["text"]["format"]["schema"]
    assert schema["properties"]["shown"]["items"]["enum"] == ["option-3"]


def test_a_single_explicit_terminal_message_never_means_last_text_wins():
    from rj_studio_ai.providers.openai_contract import response_text

    def message(phase):
        return dict(type="message", phase=phase, content=[dict(type="output_text", text="{}")])

    def envelope(*phases):
        return dict(status="completed", output=list(map(message, phases)))

    assert response_text(envelope("commentary", "final_answer"), final_only=True) == "{}"
    for phases in [
        ("commentary",),
        ("final_answer", "final_answer"),
        (None, None),
        ("final_answer", "commentary"),
        (None, "final_answer"),
    ]:
        with pytest.raises(ValueError):
            response_text(envelope(*phases), final_only=True)
    with pytest.raises(ValueError):
        response_text(envelope("commentary", "final_answer"))


@pytest.mark.parametrize("matched", [None, False, True])
def test_external_scope_is_a_separate_approval_from_prose_sources(matched):
    message = "Por favor, confere o design para mim, pela manhã."
    day = (datetime.now(UTC).date() + timedelta(days=2)).isoformat()
    order = dict(
        subject="self",
        authorization="given",
        services=["iris"],
        day=day,
        period="manhã",
        professional=None,
        consent=message,
    )
    draft = reading("A confirmação depende da equipe.", events=[], intake=order)
    yes = vote("customer", "human_reception", order_matches=matched)
    row, wires = run(draft, yes, intake=True, message=message)
    evidence = data(wires["audit"])
    assert not evidence["capabilities"]["can_check_availability"]
    assert evidence["human_reception"]["can_review_external_request"]
    assert bool(row.get("appointment")) is (matched is True)
    assert bool(row.get("final")) is (matched is True)


def test_only_actionable_tools_describe_selection_fields():
    wire = dialogue.wire(
        "answer52", dialogue.Answer, dialogue.CONTINUE, {"result": {"kind": "receipt"}}
    )
    assert (
        "shown" not in wire["instructions"]
        and "shown" not in wire["text"]["format"]["schema"]["properties"]
    )
    choices = dialogue.wire(
        "answer52",
        dialogue.Answer,
        dialogue.CONTINUE,
        {"result": {"kind": "options", "options": [{"id": "o"}]}},
    )
    assert "shown" in choices["instructions"]


@pytest.mark.parametrize("kind", ["choose", "callback", "introduction"])
def test_refusal_to_authorize_never_turns_into_contact_or_identity(kind):
    delta = dict(
        kind=kind,
        quote=CURRENT,
        service="iris",
        when=None,
        condition=None,
        subject="self",
        value=None,
        field=None,
    )
    row, calls = run(
        reading("Posso ajudar?", events=[delta]),
        vote("customer", authorized=False, issue="Sem autorização para prometer."),
        repair=answer("Qual período?"),
        again=vote("customer"),
    )
    assert row["final"] and row["effects_denied"]
    assert data(calls["reaudit"])["reading"]["events"] == []
    assert not row.get("appointment") and not row.get("quote")


@pytest.mark.parametrize(
    "override",
    [
        {},
        {"subject": "unknown"},
        {"subject": "other"},
        {"authorization": "conditional"},
        {"authorization": "unclear"},
        {"consent": "outro turno"},
        {"services": []},
    ],
)
def test_external_one_order_one_scope_and_current_authority(override):
    message = "Pede pra olharem as duas coisas pra mim perto do lanche."
    day = (datetime.now(UTC).date() + timedelta(days=2)).isoformat()
    order = (
        dict(
            subject="self",
            authorization="given",
            services=["verb", "iris"],
            day=day,
            period="perto do lanche",
            professional=None,
            consent=message,
        )
        | override
    )
    draft = reading("Deixei seu pedido para conferência.", intake=order)
    yes = vote("customer", "intake", order_matches=True, claims=[("operation", "intake")])
    row, calls = run(draft, yes, intake=True, message=message)
    schema = calls["generation"]["text"]["format"]["schema"]
    assert "check_request" not in schema["$defs"]["Event"]["properties"]["kind"]["enum"]
    if override:
        assert not row.get("appointment") and not row["final"]
        assert list(calls) == ["generation"]
        return
    assert row["appointment"]["preferred_time"] == order["period"]
    assert row["appointment"]["desired_service"] == "Coloração · Design"
    assert [(e["kind"], e["service"], e["subject"], e["quote"]) for e in row["events"]] == [
        ("check_request", k, "self", message) for k in order["services"]
    ]


def test_external_request_and_negative_booking_claim_do_not_contradict():
    submitted = {
        "intake": {"preferred_day": "2027-04-01"},
        "proposal": answer("Deixei seu pedido, ainda sem reserva."),
    }
    claims = [("operation", "intake"), ("no_booking", "capabilities")]
    assert not dialogue.operational_error(vote("intake", "capabilities", claims=claims), submitted)
    assert dialogue.operational_error(vote("intake", claims=[("no_effect", "intake")]), submitted)
    confirmed = dict(
        proposal=answer("Ainda sem reserva."), result=dict(kind="receipt", completed="book")
    )
    assert dialogue.operational_error(vote("result", claims=[("no_booking", "result")]), confirmed)


@pytest.mark.parametrize(
    ("limit", "delta", "role", "ok"),
    [
        (72, 9, "balance", True),
        (51, 12, "shortfall", True),
        (72, 8, "balance", False),
        (71, 9, "balance", False),
        (72, 9, "shortfall", False),
    ],
)
def test_personal_arithmetic_is_verified_without_projecting_it_to_crm(limit, delta, role, ok):
    message = f"Se eu levar {limit}, como fica?"
    text = f"Com R$ {limit}, pagando R$ 63, a diferença é de R$ {delta}."
    yes = vote(
        "service:iris",
        "customer",
        claims=[("price", "service:iris"), ("customer_amount", "customer")],
        budget=dict(reference="customer", limit_cents=limit * 100, roles=["limit", "price", role]),
    )
    row, calls = run(
        reading(text, groups=[["iris"]]), yes, message=message, repair=answer(text), again=yes
    )
    assert bool(row["final"]) is ok
    assert [q["total"] for q in row.get("quote", [])] == ([6300] if ok else [])
    assert "budget" in calls["audit"]["text"]["format"]["schema"]["required"]


def test_difference_uses_customer_reference_and_exact_price_only():
    yes = vote("prices", budget=dict(reference="h0", limit_cents=9100, roles=["price", "balance"]))
    amounts = dialogue.calculate([["iris"]], FACTS)
    text = "Fica R$ 63 e sobra R$ 28."
    proof = {"h0": {"role": "user", "content": "Tenho 91."}}
    assert not dialogue.price_error(text, amounts, {"prices"}, yes, proof)
    proof["h0"]["role"] = "assistant"
    assert dialogue.price_error(text, amounts, {"prices"}, yes, proof)
    proof["h0"]["role"] = "user"
    amounts[0]["minimum"] = True
    assert dialogue.price_error(text, amounts, {"prices"}, yes, proof)


@pytest.mark.parametrize(
    "amount,partial,valid", [(200, False, True), (201, False, False), (200, True, False)]
)
def test_total_is_bound_to_all_price_components(amount, partial, valid):
    text = f"Os dois juntos dão R$ {amount}."
    services = ["service:iris"] if partial else ["service:iris", "service:verb"]
    yes = vote(*services, claims=[("price", key) for key in services])
    row, _ = run(reading(groups=[["iris", "verb"]]), vote("prices"), repair=answer(text), again=yes)
    assert bool(row["final"]) is valid
    assert bool(row.get("quote")) is valid


def test_balance_only_and_extra_unit_are_not_the_same_quote():
    message = "Se eu levar 90, o que me sobra?"
    yes = vote(
        "customer", "prices", budget=dict(reference="customer", limit_cents=9000, roles=["balance"])
    )
    text = "Ainda sobram R$ 27."
    row, _ = run(reading(text, groups=[["iris"]]), yes, message=message)
    assert row["final"] == text and not row.get("quote")
    text = "Com R$ 90 cabe o design de R$ 63. A coloração é R$ 137."
    yes = vote(
        "prices",
        "service:verb",
        "customer",
        claims=[("price", "prices"), ("price", "service:verb")],
        budget=dict(reference="customer", limit_cents=9000, roles=["limit", "price", "price"]),
    )
    row, _ = run(reading(text, groups=[["iris"]]), yes, message=message)
    assert row["final"] == text and [q["total"] for q in row["quote"]] == [6300, 13700]


def test_callback_record_without_a_writable_event_is_repaired():
    draft = reading("Deixei anotado seu retorno.")
    yes = vote("capabilities", claims=[("callback_record", "capabilities")])
    row, _ = run(draft, yes, repair=answer("Que dia você prefere?"), again=vote("customer"))
    assert row["final"] == "Que dia você prefere?" and not row.get("appointment")


def test_quotation_can_use_a_subset_of_independent_calculations():
    draft = reading(
        "A coloração é R$ 137, o conjunto R$ 200 e o design R$ 63.",
        groups=[["iris"], ["verb"], ["iris", "verb"]],
    )
    check = vote("prices", quoted=[1, 2, 0], claims=[("price", "prices")])
    row, wire = run(draft, check)
    assert row["final"] == draft["message"]
    assert [v["total"] for v in row["quote"]] == [13700, 20000, 6300]
    assert wire["audit"]["text"]["format"]["schema"]["properties"]["quoted"]["items"]["enum"] == [
        0,
        1,
        2,
    ]
    limited = vote("prices", quoted=[1], claims=[("price", "prices")])
    reply = answer("A coloração é R$ 137.")
    row, _ = run(draft, vote("prices", issue="Revise"), repair=reply, again=limited)
    assert [v["total"] for v in row["quote"]] == [13700]
    row, _ = run(draft, vote("prices", quoted=[3]))
    assert not row["final"] and not row.get("quote")


def test_empty_references_for_a_closing_without_action_only():
    result, _ = run(reading("Até!"), vote())
    assert result["final"] == "Até!"
    result, _ = run(reading("R$ 63.", groups=[["iris"]]), vote())
    assert not result["final"] and result["failure"] == "audit_sources"


def test_historical_field_evidence_must_belong_to_customer():
    draft = reading(
        "Vou corrigir.",
        refs=["customer", "h0"],
        events=[
            dict(
                kind="field",
                subject="self",
                when=None,
                service=None,
                field="f1",
                condition=None,
                value="46",
                value_source="h0",
            )
        ],
    )
    for role, value, valid in [
        ("user", "46", True),
        ("assistant", "46", False),
        ("user", "146", False),
    ]:
        row, calls = run(
            draft,
            vote("customer", "h0"),
            history=[dict(role=role, content=value + " no primeiro")],
            facts=dict(FACTS, care_context={"fields": [dict(id="f1", type="number", fill=True)]}),
            message="Troque pelo primeiro valor.",
            repair=answer("Pode confirmar o valor?"),
            again=vote("field_unverified", refusals_respected=True),
        )
        if not valid:
            assert row["final"] == "Pode confirmar o valor?"
        assert bool(data(calls["audit"]).get("field_updates")) is valid
        assert bool(row.get("sourced_values")) is valid
        assert bool(row.get("field_updates")) is valid


def test_repair_can_correct_price_scope_without_gaining_write_access():
    updated = dict(answer("É o design de R$ 63."), revised_groups=[["iris"]])
    row, calls = run(
        reading("A cor sai por R$ 137.", groups=[["verb"]]),
        vote("customer", issue="O pedido era outro."),
        repair=updated,
        again=vote("prices", claims=[("price", "prices")]),
    )
    assert row["reading"]["groups"] == [["verb"]]
    assert data(calls["reaudit"])["reading"]["groups"] == [["iris"]]
    assert row["quote"][0]["total"] == 6300 and row["final"] == updated["message"]
    schema = calls["correction"]["text"]["format"]["schema"]
    assert set(schema["properties"]) == {"message", "revised_groups"}
    assert len(calls) == 4
