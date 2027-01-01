"""No inference or provider credentials. Real response format and authority contracts."""

import json

import pytest

pytest.importorskip("psycopg")
from test_tribel_simulation import choice, scene, turn
from tribel_lab import Model, isolated, profile, staff, visit, web_fixture  # noqa: F401

from rj_studio_ai.tribel import activation, assistant, language

pytestmark = isolated


def test_scoped_free_speech_and_final_answer_contract(web):
    _, user = web.signup()
    profile(web, user)
    pro = staff(web, user)
    web.request("agenda", user, visit(user, web, pro))
    model = Model()
    with scene(web, user) as view:
        t = turn(view, web)
        actor = assistant.automated(view)
        frame = language.snapshot(actor, t, ["Oi, boa tarde!"], [])
        assert frame.content["customer"]["visits"] == {}
        body = "Boa tarde! Me conta, como posso ajudar?"
        model.say(body)

        def ask(_, wire):
            return model.generator.infer(wire, 10)[0]

        plan = language.choose(frame, ask)
        proof = assistant.plan(actor, t, plan, "a")
        assert language.compose(frame, plan, proof, ask) == body
        assert len(model.seen) == 2
        for val in (
            pro,
            t["id"],
            t["peer"],
            view.company.email,
            view.company.tenant,
            "Pessoa de exemplo",
            "Chamar a coordenação",
        ):
            assert val not in str(model.seen)
        assert not model.actions
        model.plan("price", service="s1")
        model.write("Essa avaliação custa R$ 999.", ok=False)
        price = language.choose(frame, ask)
        quote = assistant.plan(actor, t, price, "a")
        assert "120" in quote.body
        with pytest.raises(activation.Blocked, match="review"):
            language.compose(frame, price, quote, ask)
        model.plan("price", service="s1")
        model.write("A avaliação custa R$ 120.")
        price = language.choose(frame, ask)
        assert language.compose(frame, price, quote, ask) == "A avaliação custa R$ 120."
        assert not model.actions


def test_unsupported_tool_references_and_sensitive_input(web):
    _, user = web.signup()
    profile(web, user)
    with scene(web, user) as v:
        actor = assistant.automated(v)
        frame = language.snapshot(actor, turn(v, web), ["Pode trocar?"], [])
        model = Model()
        model.plan("move", visit="v2")
        with pytest.raises(KeyError):
            language.parse(frame, json.dumps(model.actions[0][1]))
        with pytest.raises(activation.Blocked):
            language.parse(frame, json.dumps(model.actions[0][1] | dict(tenant="outro")))
    assert language.referral(["Quero falar com uma pessoa"], []) == "human"
    assert language.referral(["Quero desconto"], []) == "exception"
    assert language.referral(["Qual é o prazo?"], ["legal"]) == "legal"
    assert language.referral(["Estou grávida, posso fazer?"], ["clinical"]) == "clinical"


def test_partial_cancellation_requires_its_own_vote_and_preserves_remaining_item(web):
    _, user = web.signup()
    profile(web, user)
    pro = staff(web, user)
    form = visit(user, web, pro)
    form["items"].append(dict(staff=pro, service="ret", start=600))
    with scene(web, user) as view:
        t = turn(view, web)
        actor = assistant.automated(view)
        t["pending"] = assistant.plan(actor, t, choice(form), "e").proposal
        identity = assistant.accept(actor, t, "e", ["sim"]).effect["id"]
        plan = assistant.Choice(action="remove", risk="routine", visit=identity, service="av1")
        t["pending"] = assistant.plan(actor, t, plan, "e").proposal
        assert not assistant.accept(actor, t, "e", ["Sim"]).effect
        assert not assistant.accept(actor, t, "e", ["Confirmo cancelamento"]).effect
        result = assistant.accept(actor, t, "e", ["Confirmo retirada"])
        assert result.effect["kind"] == "remove"
        assert (
            assistant.plan(actor, t, plan.model_copy(update=dict(service="ret")), "e").route
            == "handoff"
        )
    saved = web.request("agenda", user)["visits"][0]
    assert saved["start"] == 600 and saved["status"] == "confirmed"
    assert [i["service"] for i in saved["items"]] == ["ret"]


def conditions(web):
    from uuid import uuid4

    _, user = web.signup()
    profile(web, user)
    cfg = web.request("business", user)
    doc = cfg["document"]
    first, second = doc["services"]
    first.update(
        description="Aplicação de máscara hidratante.",
        inclusions="Inclui lavagem.",
        exclusions="Não inclui finalização.",
        conditions="Valor por sessão.",
        restrictions="Não combinável com pacote.",
        guidance="Lembrete interno comercial",
        professional="Preferência interna da equipe",
    )
    second.update(
        price=dict(
            kind="variant",
            variants=[
                dict(id="curto", name="Curto", cents=9500, conditions="Até o queixo."),
                dict(id="longo", name="Longo", cents=14000, conditions="Abaixo do queixo."),
            ],
        )
    )
    for name, status, availability in [
        ("Tratamento Alfa", "active", "consult"),
        ("Tratamento Beta", "active", "unavailable"),
        ("Tratamento Gama", "inactive", "available"),
        ("Tratamento Delta", "archived", "available"),
    ]:
        doc["services"].append(
            dict(
                first,
                id=uuid4().hex,
                name=name,
                status=status,
                availability=availability,
                description="Condição não publicada",
                price=dict(kind="fixed", cents=789951),
            )
        )
    web.request(
        "business",
        user,
        dict(
            operation=uuid4().hex,
            revision=cfg["revision"],
            publication=cfg["publication"],
            details=cfg["details"],
            document=doc,
        ),
    )
    return user


def test_published_offer_keeps_its_own_terms_across_interpretation_answer_and_review(web):
    user = conditions(web)
    model = Model()
    with scene(web, user) as view:
        actor = assistant.automated(view)
        t = turn(view, web)
        frame = language.snapshot(actor, t, ["Quanto custa? O que está incluído?"], [])
        assert set(frame.services.values()) == {"av1", "ret:curto", "ret:longo"}
        quote = []

        def ask(phase, wire):
            quote.append((phase, wire))
            return model.generator.infer(wire, 10)[0]

        model.plan("price", service="s1")
        speech = (
            "Custa R$ 120 por sessão. A lavagem está incluída e a finalização é à parte. "
            "Não acumula com pacote."
        )
        model.write(speech)
        plan = language.choose(frame, ask)
        proof = assistant.plan(actor, t, plan, "e")
        assert language.compose(frame, plan, proof, ask) == speech
        assert [phase for phase, wire in quote] == ["understand", "answer", "review"]
        for phrase in [
            "Inclui lavagem.",
            "Não inclui finalização.",
            "Valor por sessão.",
            "Não combinável com pacote.",
        ]:
            assert phrase in proof.body
        for _, wire in quote:
            packet = wire["input"]
            for term in [
                "Aplicação de máscara hidratante.",
                "Valor por sessão.",
                "Até o queixo.",
                "Abaixo do queixo.",
                "Tratamento Alfa",
                "Tratamento Beta",
            ]:
                assert term in packet
            for private in [
                "interno comercial",
                "interna da equipe",
                "não publicada",
                "Tratamento Gama",
                "Tratamento Delta",
                "7.899,51",
                "789951",
                t["peer"],
                "ret:curto",
                "av1",
            ]:
                assert private not in packet
        for k, name, price, yes, no in [
            ("ret:curto", "Curto", "95,00", "Até o queixo.", "Abaixo do queixo."),
            ("ret:longo", "Longo", "140,00", "Abaixo do queixo.", "Até o queixo."),
        ]:
            choice = assistant.Choice(action="price", risk="routine", service=k)
            actual = assistant.plan(actor, t, choice, "e")
            assert (
                name in actual.body
                and price in actual.body
                and yes in actual.body
                and no not in actual.body
            )
        data = assistant.plan(
            actor,
            t,
            assistant.Choice(action="fact", topic="service", service="av1", risk="routine"),
            "e",
        )
        assert "Aplicação de máscara hidratante." in data.body
        for item in view.desk.profile.edition.services[2:]:
            for action in ("price", "fact"):
                cmd = assistant.Choice(
                    action=action, risk="routine", service=item.id, topic="service"
                )
                assert assistant.plan(actor, t, cmd, "e").route == "handoff"


def test_medium_catalogue_preserves_every_reference_and_fits_with_history(web):
    from datetime import UTC, datetime

    from tribel_lab import check_business
    from tribel_scale import catalogue, hire

    from rj_studio_ai.luna_finance import _input_bound

    _, owner = web.signup()
    items = catalogue(web, owner, facts=60, characters=320)
    hire(web, owner, items, 3)
    assert check_business(web, owner)["canReview"]
    with scene(web, owner) as view:
        actor = assistant.automated(view)
        t = turn(view, web)
        previous = [
            dict(
                author="peer" if i % 2 == 0 else "assistant",
                message="Teria um outro horário para o corte de cabelo amanhã? " * 2,
                at=datetime.now(UTC).isoformat(),
                status="answered" if i % 2 == 0 else "read",
            )
            for i in range(16)
        ]
        ask = ["Qual o preço do corte de cabelo 002?"]
        frame = language.snapshot(actor, t, ask, previous)
        info = frame.content
        doc = actor.desk.profile.edition
        published = dict(language.catalogue.published(doc))
        expected = {key: published[ref] for key, ref in frame.services.items()}
        assert len(expected) == 150
        restored = {
            key: dict(zip(info["catalogueColumns"], row, strict=True))
            for key, row in info["catalogue"].items()
        }
        assert expected == restored
        assert len(info["knowledge"]) == 60
        assert [
            dict(zip(info["knowledgeColumns"], row, strict=True)) for row in info["knowledge"]
        ] == [dict(topic=item.topic, statement=item.statement) for item in doc.items]
        assert info["messages"] == ask and info["previous"] == previous
        assert len(info["team"]) == 3
        model = Model()
        model.plan("price", service="s3")
        reply = "O corte de cabelo 002 custa R$ 85,02."
        model.write(reply)
        sizes = {}

        def call(phase, wire):
            sizes[phase] = _input_bound(wire)
            assert "catalogueColumns" in wire["instructions"]
            assert "knowledgeColumns" in wire["instructions"]
            assert "service-n-" not in wire["input"]
            return model.generator.infer(wire, 10)[0]

        choice = language.choose(frame, call)
        proof = assistant.plan(actor, t, choice, "lab")
        assert "85,02" in proof.body
        assert language.compose(frame, choice, proof, call) == reply
        assert len(sizes) == 3 and max(sizes.values()) <= language.MAX_INPUT
        assert max(sizes.values()) == language.rehearsal_size(frame, choice, proof)
        blank = language.snapshot(actor, t, ask, [])
        assert (
            language.rehearsal_size(blank, choice, proof) + language.HEADROOM <= language.MAX_INPUT
        )
        print("SIZING", sizes)


def test_mixed_rows_have_explicit_gaps_and_catalogue_terms_stay_public():
    menu = {
        f"s{i}": dict(
            name=f"Serviço {i}",
            price="R$ 85",
            minutes=30,
            aliases=["Corte"],
            **(
                {"variantConditions": "Somente aos sábados"}
                if i % 2
                else {"description": "Lavagem", "inclusions": "Secagem"}
            ),
        )
        for i in range(150)
    }
    info = dict(catalogue=menu, knowledge=[], messages=["Oi!"])
    language.compact(info)
    assert "catalogueColumns" in info and "knowledgeColumns" not in info
    assert info["messages"] == ["Oi!"] and not info["knowledge"]
    assert menu == {
        key: {k: v for k, v in zip(info["catalogueColumns"], row, strict=True) if v is not None}
        for key, row in info["catalogue"].items()
    }


def test_oversize_content_can_be_saved_and_revised_but_cannot_pass_a_rehearsal(web):
    from uuid import uuid4

    from tribel_lab import check_business
    from tribel_scale import catalogue, hire

    key, owner = web.signup()
    items = catalogue(web, owner, facts=100, characters=490)
    hire(web, owner, items, 3)
    cfg = web.request("business", owner)
    for scenario in ["standard", "information"]:
        response = web.request(
            "simulation",
            owner,
            dict(operation=uuid4().hex, revision=cfg["revision"], scenario=scenario),
            409,
        )
        assert (
            "Catálogo e Conhecimento" in response["detail"] and "sábados" not in response["detail"]
        )
    assert not web.request("business", owner)["simulated"]
    with web.store.company(key) as db:
        for table in ("rehearsals", "whatsapp_threads", "crm_contacts", "whatsapp_jobs"):
            assert not db.execute("SELECT 1 FROM " + table).fetchone()
    catalogue(web, owner, facts=20, characters=130)
    assert check_business(web, owner)["canReview"]


def test_simulation_checks_longest_terms_even_when_only_another_service_is_bookable(web):
    from uuid import uuid4

    from tribel_scale import catalogue, hire

    from rj_studio_ai.luna_finance import _input_bound
    from rj_studio_ai.tribel import simulation

    key, owner = web.signup()
    items = catalogue(web, owner, count=84, facts=29, characters=130)
    cfg = web.request("business", owner)
    doc = cfg["document"]
    long = "🌷" * 600
    doc["services"][-1].update(
        price=dict(
            kind="variant",
            variants=[
                dict(id="curto", name="Curto", cents=9500, conditions="Até o queixo."),
                dict(id="longo", name="Longo", cents=14500, conditions=long),
            ],
        ),
        description=long,
        inclusions=long,
        exclusions=long,
        conditions=long,
        restrictions=long,
    )
    web.request(
        "business",
        owner,
        dict(
            operation=uuid4().hex,
            revision=cfg["revision"],
            publication=cfg["publication"],
            details=cfg["details"],
            document=doc,
        ),
    )
    hire(web, owner, items[:-1], 3)
    with scene(web, owner) as view:
        actor = assistant.automated(view)
        t = turn(view, web)
        ask, choice = simulation.example(actor, t, "standard")
        first = assistant.plan(actor, t, choice, "demo")
        frame = language.snapshot(actor, t, [ask], [])
        simple = language.rehearsal_size(frame, choice, first)
        query = assistant.Choice(action="price", risk="routine", service=items[-1]["id"] + ":longo")
        quote = assistant.plan(actor, t, query, "demo")
        assert quote.body.count(long) == 6
        actual = _input_bound(language.writing(language.evidence(frame, query, quote)))
        print("LONG", simple, actual)
        assert simple + language.HEADROOM <= language.MAX_INPUT < actual
    cfg = web.request("business", owner)
    result = web.request(
        "simulation", owner, dict(revision=cfg["revision"], operation=uuid4().hex), 409
    )
    assert "Catálogo" in result["detail"] and long not in str(result)
    with web.store.company(key) as db:
        assert db.execute("SELECT count(*) FROM rehearsals").fetchone() == (0,)
