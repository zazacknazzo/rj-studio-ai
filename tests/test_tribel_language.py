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
