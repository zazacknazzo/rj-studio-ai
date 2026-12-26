"""The factual vote cannot turn an ungrounded quantity into a personal fact."""

import pytest
from test_luna_review52 import FACTS, data, reading, run, vote

from rj_studio_ai.livia_pg import crm52, dialogue

WEIGHT = dict(
    id="f1",
    type="number",
    name="Peso em gramas",
    fill=True,
    purpose="Aplicação",
    visibility="care",
    services=[],
    use=True,
    days=180,
    version=1,
)


def measurement(value, **overrides):
    return (
        dict(
            kind="field",
            subject="self",
            field="f1",
            value=value,
            when=None,
            service=None,
            condition=None,
            value_source=None,
        )
        | overrides
    )


@pytest.mark.parametrize("historical", [False, True])
@pytest.mark.parametrize(
    ("source", "value", "ok"),
    [
        ("180 gramas.", "80", False),
        ("80 g", "80", True),
        ("180g", "180", True),
        ("180,5 g", "180", False),
        ("180.5 g", "5", False),
        ("180,5 g", "180,5", True),
        ("-80 g", "80", False),
        ("80 cm", "80", False),
        ("80 kg", "80", False),
        ("R$ 80", "80", False),
        ("18:30", "30", False),
        ("80%", "80", False),
    ],
)
def test_bound_quantity(monkeypatch, historical, source, value, ok):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    message = "Anota o valor anterior." if historical else source
    delta = measurement(value, value_source="h0" if historical else None)
    row, wires = run(
        reading(f"Anotei {value} g.", refs=["customer", "h0"], events=[delta]),
        vote("customer", "h0", claims=[("operation", "field_updates")]),
        repair=dict(message="Vou conferir.", shown=[]),
        again=vote("customer"),
        history=[dict(role="user", content=source if historical else "Oi")],
        message=message,
        facts=dict(FACTS, care_context={"fields": [WEIGHT]}),
    )
    assert bool(data(wires["audit"]).get("field_updates")) is ok
    assert bool(row.get("field_updates")) is ok
    assert (row.get("final") == f"Anotei {value} g.") is ok
    parsed = crm52.Event.model_validate(row["events"][0])
    fact = crm52._fact(
        None, None, parsed, {"f1": WEIGHT}, set(), sourced=0 in row.get("sourced_values", [])
    )
    assert bool(fact) is ok


def test_cropped_provenance_and_explicit_source_are_not_trusted():
    event = crm52.Event.model_validate(measurement("80", quote="80 g"))
    for ref in ("h0", "h1"):
        item = event.model_copy(update=dict(value_source=ref))
        assert dialogue.field_changes(
            [item],
            {"h0": dict(role="assistant", content="80 g")},
            {"care_context": {"fields": [WEIGHT]}},
        ) == ({}, [])


def test_dimension_is_preserved_when_normalizing_generated_quantity(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    for value, expected in [
        ("125,75 gramas", "125,75"),
        ("125,75g", "125,75"),
        ("25,75 g", None),
        ("125,75 cm", None),
    ]:
        row, _ = run(
            reading("Anotei.", events=[measurement(value)]),
            vote("customer", claims=[("operation", "field_updates")]),
            message="Usamos 125,75 g.",
            facts=dict(FACTS, care_context={"fields": [WEIGHT]}),
        )
        assert row.get("field_updates", {}).get("f1") == expected
        assert bool(row["final"]) == bool(expected)


@pytest.mark.parametrize(
    ("value", "position", "left", "right", "approved"),
    [
        (74, 2, 0, 1, True),
        (75, 2, 0, 1, False),
        (74, 0, 0, 1, False),
        (74, 2, 1, 1, False),
        (74, 2, 0, 2, False),
    ],
)
def test_exact_difference_not_recorded_as_quote(
    monkeypatch, value, position, left, right, approved
):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    yes = vote(
        "prices",
        quoted=[0, 1],
        differences=[dict(position=position, first=left, second=right)],
        claims=[("price", "prices")],
    )
    msg = f"R$ 63 e R$ 137. A diferença é R$ {value}."
    row, _ = run(
        reading(msg, groups=[["iris"], ["verb"]]),
        yes,
        repair=dict(message=msg, shown=[]),
        again=yes,
    )
    assert bool(row["final"]) == approved
    if approved:
        assert [q["total"] for q in row["quote"]] == [6300, 13700]


def test_old_receipt_cannot_substitute_for_failed_operation():
    evidence = dict(
        agenda={"last_operation": {"completed": "book"}},
        reading={"agenda": {"op": "reschedule"}},
        result={"kind": "conflict"},
        proposal={"shown": []},
    )
    check = vote("agenda", claims=[("operation", "agenda")])
    assert dialogue.operational_error(check, evidence)


def test_replacement_has_a_versioned_postcondition(monkeypatch):
    from datetime import date, timedelta

    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    ask = "Atualize o dia."
    first = dict(preferred_day=date.today().isoformat(), desired_service="Design")
    order = dict(
        services=["iris"],
        day=tomorrow,
        subject="self",
        period="tarde",
        professional=None,
        authorization="given",
        consent=ask,
    )
    row, wires = run(
        reading("Atualizei o pedido.", intake=order),
        vote("intake_change", order_matches=True, claims=[("operation", "intake_change")]),
        message=ask,
        pending_request=first,
        intake=True,
    )
    proof = data(wires["audit"])["intake_change"]
    assert proof["mode"] == "replace" and proof["previous"] == first
    assert proof["after"] == row["appointment"] and not proof["booking"]


def test_a_private_summary_never_becomes_a_task_note():
    from rj_studio_ai.livia_pg import team_review

    e = crm52.Event.model_validate(
        measurement(
            "Dado de saúde privado",
            field=None,
            quote="Pergunta à equipe",
            kind="consultation",
            service="iris",
        )
    )
    question = team_review.scope([e], FACTS)
    assert "Design" in question["question"] and "saúde" not in question["question"]


def test_unsuccessful_search_does_not_prove_an_available_time():
    evidence = dict(result=dict(kind="options", exact=False, options=[]), proposal=dict(shown=[]))
    search = vote("result", claims=[("search_result", "result")])
    assert not dialogue.operational_error(search, evidence)
    assert dialogue.operational_error(vote("result", claims=[("availability", "result")]), evidence)
    evidence["result"].update(exact=True, options=[{"id": "x"}])
    assert dialogue.operational_error(search, evidence)


def test_released_individual_price_is_bound_to_this_turn(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    decision = dict(
        service="iris", question="Quanto sem pigmento?", answer="Sem pigmento.", cents=5375
    )
    event = measurement(None, field=None, kind="use_decision", service="iris")
    plan = reading(
        "A equipe aprovou R$ 53,75 sem pigmento.", intake=None, groups=[["iris"]], events=[event]
    )
    ballot = vote("human_decision", "prices", quoted=[0], claims=[("price", "prices")])
    row, wires = run(plan, ballot, facts=dict(FACTS, human_decision=decision), intake=True)
    assert row["final"] == plan["message"] and row["quote"][0]["total"] == 5375
    assert data(wires["audit"])["service:iris"]["personal"]
    assert FACTS["service:iris"]["price"]["cents"] == 6300
    failed, _ = run(plan, ballot, facts=FACTS, intake=True)
    assert not failed["final"] and not failed.get("quote")


def test_separate_claims_for_unsuccessful_search_and_alternative():
    evidence = dict(
        agenda={"offers": []},
        result=dict(kind="options", exact=False, options=[dict(id="x")]),
        proposal=dict(shown=["x"]),
    )
    yes = vote("result", claims=[("search_result", "result"), ("availability", "result")])
    assert not dialogue.operational_error(yes, evidence)
    assert dialogue.operational_error(
        vote("result", claims=[("search_result", "result")]), evidence
    )
    evidence["proposal"]["shown"] = ["y"]
    assert dialogue.operational_error(yes, evidence)


def test_pending_request_proves_continuity_but_never_a_new_action(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    plan = reading("O pedido segue para conferência, sem horário garantido.", intake=None)
    ballot = vote(
        "customer",
        "existing_request",
        claims=[("operation", "existing_request"), ("no_booking", "human_reception")],
    )
    row, _ = run(plan, ballot, intake=True, pending_request={"desired_service": "Design"})
    assert row["final"] == plan["message"] and not row.get("appointment")
    data = dict(
        existing_request={"desired_service": "Design"}, proposal={"shown": []}, effects_denied=True
    )
    assert dialogue.operational_error(ballot, data)
    data.update(effects_denied=False, intake={"desired_service": "Coloração"})
    assert dialogue.operational_error(ballot, data)


def test_current_visit_is_evidence_of_its_status_only():
    p = dict(proposal=dict(shown=[]), result=dict(kind="list", visits=[dict(day="2026-12-27")]))
    status = vote("result", claims=[("visit_status", "result")])
    assert dialogue.operational_error(vote("result", claims=[("operation", "result")]), p)
    assert not dialogue.operational_error(status, p)
    p["result"]["visits"] = []
    assert dialogue.operational_error(status, p)


@pytest.mark.parametrize("groups", [[], [["iris"]]])
@pytest.mark.parametrize(
    "spoken,selected,ok",
    [("R$ 52,25", True, True), ("R$ 52,35", True, False), ("R$ 63", False, False)],
)
def test_direct_staff_source_requires_bound_decision(monkeypatch, groups, spoken, selected, ok):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    decision = dict(service="iris", question="Com avaliação?", answer="Sim.", cents=5225)
    use = measurement(None, field=None, kind="use_decision", service="iris")
    plan = reading(
        f"A proposta é {spoken} mediante avaliação.",
        intake=None,
        groups=groups,
        events=[use] if selected else [],
    )
    ballot = vote("human_decision", claims=[("price", "human_decision")])
    row, _ = run(
        plan,
        ballot,
        repair=dict(message=plan["message"], shown=[]),
        again=ballot,
        facts=dict(FACTS, human_decision=decision),
        intake=True,
    )
    assert bool(row["final"]) == ok
    assert bool(row.get("quote")) == ok
    if ok:
        assert row["quote"][0]["total"] == 5225


@pytest.mark.parametrize("exact", [False, True, None])
def test_report_search_with_a_verified_slot(exact):
    evidence = dict(
        agenda={"offers": []},
        result=dict(kind="options", exact=exact, options=[dict(id="first")]),
        proposal=dict(shown=["first"]),
    )
    yes = vote("result", claims=[("search_result", "result"), ("availability", "result")])
    assert not dialogue.operational_error(yes, evidence)
    evidence["proposal"]["shown"] = ["other"]
    assert dialogue.operational_error(yes, evidence)
    evidence["proposal"]["shown"] = []
    assert dialogue.operational_error(yes, evidence)


def test_projected_removal_and_price_do_not_erase_authorization_evidence(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    facts = dict(FACTS, care_context={"fields": [dict(WEIGHT, value="146")]})
    plan = reading(
        "Retirei o dado. O design custa R$ 63.",
        intake=None,
        groups=[["iris"]],
        events=[measurement(None, kind="revoke")],
    )
    ballot = vote(
        "customer",
        "prices",
        removals_confirmed=True,
        claims=[("price", "prices"), ("operation", "field_removals")],
    )
    row, calls = run(
        plan, ballot, message="Tire o peso. Qual o valor do design?", facts=facts, intake=True
    )
    assert row["final"] == plan["message"] and row["field_updates"] == {"f1": None}
    assert data(calls["generation"])["care_context"]["fields"][0]["value"] == "146"
    audit = data(calls["audit"])
    assert "value" not in audit["care_context"]["fields"][0]
    assert audit["before_send"]["effects"] == ["field_removals"]
    assert "before_send" not in dialogue.evidence_keys(audit)
    assert facts["care_context"]["fields"][0]["value"] == "146"


def test_measurement_without_numeric_proof_can_be_clarified(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    proposed = reading("Já salvei.", intake=None, events=[measurement("74,5")])
    clarification = "Me manda a quantidade em algarismos com a unidade para eu registrar?"
    result, wires = run(
        proposed,
        vote("customer", "field_unverified", issue="A gravação não está comprovada."),
        message="Anote setenta e quatro gramas e meia.",
        facts=dict(FACTS, care_context=dict(fields=[dict(WEIGHT, unit="g")])),
        intake=True,
        repair=dict(message=clarification, shown=[]),
        again=vote("customer", "field_unverified", refusals_respected=True),
    )
    assert result["final"] == clarification and not result.get("field_updates")
    for stage in ("audit", "correction", "reaudit"):
        (rejected,) = data(wires[stage])["field_unverified"]
        assert rejected["field"] == "f1"
        assert (
            rejected["writable"]
            and rejected["reason"] == "missing_numeric_literal_in_customer_text"
        )
        required = rejected["required"]
        assert required["unit"] == "g" and required["format"] == "decimal"
        assert required["decimal_separators"] == [",", "."]
        assert required["rounding"] is False
        assert "field_updates" not in data(wires[stage])


def test_consultation_version_is_not_authority_for_another_person_or_service():
    from rj_studio_ai.livia_pg import team_review

    ref = dict(service="iris", version=4)
    take = crm52.Event.model_validate(
        measurement(None, field=None, service="iris", kind="withdraw", quote="Desisti.")
    )
    assert team_review.withdrawal([take], ref) == ref
    for invalid in [dict(subject="other"), dict(condition="só se possível"), dict(service="verb")]:
        assert team_review.withdrawal([take.model_copy(update=invalid)], ref) is None
    assert (
        team_review.withdrawal([take, take.model_copy(update=dict(kind="interest"))], ref) is None
    )


@pytest.mark.parametrize("explicit", [True, False])
def test_numeric_input_contract_matches_verified_boundaries(explicit):
    from fastapi import HTTPException

    from rj_studio_ai.livia_pg import crm_values

    field = dict(WEIGHT, unit="g" if explicit else None)
    spec = crm_values.input_format(field)
    assert spec["unit"] == "g"
    for mark in spec["decimal_separators"]:
        value = "8" * spec["max_integer_digits"] + mark + "7" * spec["max_decimal_places"]
        original = value + " g"
        assert crm_values.scalar(field, original) == crm_values.checked(field, value) == value
        assert crm_values.supports(field, value, original)
        assert not crm_values.supports(field, value[1:], original)
        assert not crm_values.supports(field, value[:-1], original)
        with pytest.raises(HTTPException):
            crm_values.checked(field, value + "1")
        with pytest.raises(HTTPException):
            crm_values.checked(field, "1" + value)


@pytest.mark.parametrize(
    "proposal,source,accepted",
    [
        ("126,35 g de cabelo", "Anote 126,35 g de cabelo.", True),
        ("42 cm de comprimento", "São 42 cm de comprimento.", True),
        ("26,35 g de cabelo", "Anote 126,35 g de cabelo.", False),
        ("126,3 g de cabelo", "Anote 126,35 g de cabelo.", False),
        ("126,35 g em 2 partes", "São 126,35 g em 2 partes.", False),
        ("126,35 g/m", "Anote 126,35 g/m.", False),
        ("126,35 g ou 85 g", "126,35 g ou 85 g", False),
        ("126,35 g de cabelo", "Anote 126,35 cm de cabelo.", False),
    ],
)
def test_typed_measurement_inside_a_selected_description(monkeypatch, proposal, source, accepted):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    unit = "cm" if proposal.startswith("42 ") else "g"
    facts = dict(FACTS, care_context=dict(fields=[dict(WEIGHT, unit=unit)]))
    plan = reading("Certo.", events=[measurement(proposal)], intake=None)
    row, wires = run(
        plan,
        vote("customer"),
        facts=facts,
        message=source,
        intake=True,
        repair=dict(message="Pode conferir a medida?", shown=[]),
        again=vote("customer", "field_unverified", refusals_respected=True),
    )
    assert bool(row.get("field_updates")) == accepted
    if accepted:
        assert row["field_updates"] == {"f1": proposal.split()[0]}
    else:
        assert data(wires["audit"])["field_unverified"][0]["field"] == "f1"


@pytest.mark.parametrize("via_budget", [True, False])
@pytest.mark.parametrize(
    "source,ok",
    [
        ("até quatrocentos reais?", True),
        ("R$ 400", True),
        ("Meu teto é 400.", True),
        ("quatrocentos reais e cinco centavos", False),
        ("R$ 400,05", False),
        ("1.400 reais", False),
        ("400 g", False),
        ("R$ 400,0", False),
        ("R$ 1,400", False),
        ("40%", False),
    ],
)
def test_budget_requires_the_whole_amount_at_the_selected_source(source, ok, via_budget):
    claim = vote("h0", claims=[("customer_amount", "h0")])
    if via_budget:
        claim["budget"] = dict(reference="h0", limit_cents=40000, roles=["limit"])
    evidence = dict(customer="R$ 400.", h0=dict(role="user", content=source))
    text = "Seu limite é R$ 400."
    assert (dialogue.price_error(text, [], {"h0"}, claim, evidence) is None) == ok
    evidence["h0"]["role"] = "assistant"
    assert dialogue.price_error(text, [], {"h0"}, claim, evidence)


@pytest.mark.parametrize("ref", ["customer", "h0"])
def test_personal_amount_does_not_block_or_price_a_consultation(monkeypatch, ref):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    question = "Pode perguntar se dá para usar pigmento por até quatrocentos reais?"
    event = measurement(None, kind="consultation", field=None, service="iris")
    response = "Encaminhei a pergunta sobre o procedimento e o seu limite de R$ 400."
    check = vote(
        ref,
        "consultation",
        claims=[("customer_amount", ref), ("operation", "consultation")],
        budget=dict(reference=ref, limit_cents=40000, roles=["limit"]),
    )
    row, calls = run(
        reading("", events=[event], intake=None),
        vote("customer"),
        message=question if ref == "customer" else "Pode consultar sim. Tenho R$ 400.",
        history=[dict(role="user", content=question)],
        intake=True,
        repair=dict(message=response, shown=[]),
        again=check,
    )
    assert "consultation" in data(calls["reaudit"])
    assert row["final"] == response and row["consultation"] and not row.get("quote")


@pytest.mark.parametrize("subject,service", [("other", "iris"), ("self", "verb")])
def test_equal_amount_is_not_authority_for_a_different_scope(monkeypatch, subject, service):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    release = dict(service="iris", question="Design?", answer="Individual.", cents=40000)
    use = measurement(None, field=None, kind="use_decision", subject=subject, service=service)
    row, calls = run(
        reading("Ficou em R$ 400.", events=[use], groups=[[service]], intake=None),
        vote("human_decision", claims=[("price", "human_decision")]),
        facts=dict(FACTS, human_decision=release),
        message="E os quatrocentos reais?",
        intake=True,
    )
    assert list(calls) == ["generation"]
    assert not row.get("quote") and not row.get("final")


def test_uncertain_limit_can_be_clarified_without_moving_the_reference(monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    question = "Qual é o seu limite para o design?"
    row, calls = run(
        reading("Seu limite é R$ 400."),
        vote(
            "customer",
            claims=[("customer_amount", "customer")],
            budget=dict(reference="customer", limit_cents=40000, roles=["limit"]),
        ),
        history=[
            dict(role="user", content="Minha mãe pode pagar quatrocentos reais na coloração.")
        ],
        message="Eu tenho outro orçamento para o design.",
        repair=dict(message=question, shown=[]),
        again=vote("customer"),
    )
    assert data(calls["correction"])["feedback"] and not row.get("quote")
    assert row["final"] == question and not row.get("consultation")
