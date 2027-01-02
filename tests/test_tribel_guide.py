import json
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from tribel_browser import browser, browser_only
from tribel_lab import WEB, Web, isolated, platform

from rj_studio_ai.tribel import guide, guide_model, provision
from rj_studio_ai.tribel.http import create_app

pytestmark = isolated


def scripted(model):
    """Split a synthetic turn into the two disjoint transport responses."""

    def generate(prompt, payload):
        combined = json.loads(model(prompt, payload))
        writing = json.loads(payload).get("stage") == "redacao"
        fields = (guide.Dialogue if writing else guide.ModelAnswer).model_fields
        return json.dumps({k: v for k, v in combined.items() if k in fields})

    return generate


def ask_script(model, draft, message):
    return guide.ask(scripted(model), draft, message)


@pytest.mark.parametrize("size", [2, 300])
def test_first_salon(tmp_path, size):
    with platform(tmp_path, samples=False) as store:
        web = Web(store)
        result = dict(
            escolha_atendimento="agende após confirmação",
            reply="Vamos conferir?",
            facts=dict(
                salon="Luz",
                city="Recife",
                team=[dict(name="Lia", job="Cabelo"), dict(name="Lara", job="Unhas")],
                hours=dict(days=[2, 3, 4, 5, 6], start=540, end=1080, pause=[720, 780]),
                services=[
                    dict(
                        name="Corte", minutes=45, trecho_duracao="45 min", reais=69, people=["Lia"]
                    ),
                    dict(
                        name="Manicure",
                        minutes=40,
                        trecho_duracao="40 min",
                        reais=39,
                        people=["Lara"],
                    ),
                ],
                profile=dict(assistant="Lua", tone="informal", rule="confirm"),
            ),
        )
        web.request("guide", web.login("semguia@luz.test"), None, 404)
        path = tmp_path / "guide"
        path.mkdir(mode=0o700)
        service = guide.Guide(path, scripted(lambda a, b: json.dumps(result)))
        app = create_app(store, web.settings, deliver=web.codes.__setitem__, onboarding=service)
        web.client = TestClient(app, base_url=WEB, headers={"Origin": WEB})
        user = web.login("ana@luz.test")
        other = web.login("outra@luz.test")
        assert web.request("account", user)["guide"]
        form = dict(
            message="Corte 45 min, manicure 40 min, use Lua informal, agende após confirmação",
            revision=0,
        )
        web.request("guide", None, None, 401)
        web.request("guide", user, {**form, "actor": "wrong"}, 422)
        result["facts"]["token"] = "invalid"
        web.request("guide", user, form, 502)
        assert web.request("guide", user)["revision"] == 0
        del result["facts"]["token"]
        assert web.request("guide", user, form)["checks"] == [True] * 5 + [False]
        web.request("guide", user, form, 409)
        assert not web.request("guide", other)["history"]
        confirm = dict(operation=uuid4().hex, revision=1)
        web.request("guide/confirm", other, confirm, 409)
        if size == 300:
            rows = [
                dict(name=f"Serviço {i}", cents=6000 + i, minutes=30, people=["Lia", "Lara"])
                for i in range(size)
            ]
            update = dict(revision=1, services=rows)
            web.request("guide/services", other, update, 409)
            web.request("guide/services", user, dict(revision=1, services=rows + [rows[0]]), 422)
            web.request("guide/services", user, dict(revision=1, services=[rows[0], rows[0]]), 422)
            web.request(
                "guide/services",
                user,
                dict(revision=1, services=[dict(name="Pé", people=["Xis"])]),
                422,
            )
            partial = web.request(
                "guide/services", user, dict(revision=1, services=[dict(name="Pé")])
            )
            assert not partial["checks"][3]
            web.request("guide/services", user, update, 409)
            update["revision"] = 2
            saved = web.request("guide/services", user, update)
            assert saved["checks"][3] and saved["facts"]["services"] == rows
            confirm["revision"] = saved["revision"]
        company = web.request("guide/confirm", user, confirm)["id"]
        assert provision.provision_one(store)
        token = web.enter(user, company)
        assert web.request("context", token)["guide"]
        web.request("guide/finish", token, {}, 409)
        web.request("guide/apply", token, {})
        web.request("guide/apply", token, {})
        business = web.request("business", token)
        assert business["configured"] and business["details"]["assistant"] == "Lua"
        assert len(business["document"]["services"]) == size
        web.request("guide", token, None, 403)
        web.request("guide/apply", other, {}, 403)
        assert business["guideApplied"] and not business["simulated"]
        web.request("guide/finish", token, {})
        assert not web.request("business", token)["simulated"]
        assert not web.request("context", token).get("guide")
        web.request("guide/apply", token, {}, 403)
        returning = web.request("leave", token, {})["token"]
        assert not web.request("account", returning).get("guide")
        assert not web.request("context", web.enter(returning, company)).get("guide")


def test_draft_checks_respect_break_and_provider():
    data = guide.Facts.model_validate(
        dict(
            team=[dict(name="Lia", job="Cabelo")],
            hours=dict(days=[2], start=600, end=780, pause=[660, 720]),
            services=[dict(name="Corte", minutes=75, cents=5000, people=["Lia"])],
        )
    )
    assert data.checks() == [False, True, True, False, False, False]
    data.services[0].minutes = 60
    assert data.checks()[3]
    data.services[0].people = ["Outro nome"]
    assert not data.checks()[3]
    data.hours.days = [2, 2]
    assert not data.checks()[2]


def test_model_input_only_receives_dialogue_and_draft():
    def deliver(payload):
        body = json.loads(payload)
        assert body["store"] is False and body["response_format"]["json_schema"]["strict"]
        assert "PRIVATE" not in str(body)
        assert "tools" not in body
        fields = body["response_format"]["json_schema"]["schema"]["properties"]
        return json.dumps(dict(reply="Oi!") if "reply" in fields else dict(facts={}))

    draft = dict(history=[], facts={}, actor="PRIVATE", email="PRIVATE")
    assert guide.ask(guide_model.structured(deliver), draft, "Oi").reply == "Oi!"


@browser_only
def test_verified_email_to_dashboard(tmp_path):
    folder = tmp_path / "dialogue"
    folder.mkdir(mode=0o700)
    result = dict(
        escolha_atendimento="agende após confirmação",
        reply="Vamos conferir o resumo.",
        facts=dict(
            salon="Jardim",
            city="Natal",
            team=[dict(name="Ana", job="Cabelo")],
            services=[
                dict(name="Corte", minutes=60, trecho_duracao="uma hora", reais=75, people=["Ana"])
            ],
            hours=dict(days=[1, 2, 3, 4, 5], start=540, end=1080),
            profile=dict(assistant="Lívia", tone="neutra", rule="confirm"),
        ),
    )
    service = guide.Guide(folder, scripted(lambda a, b: json.dumps(result)))
    with platform(tmp_path, samples=False) as store, browser(store, onboarding=service) as b:
        p = b.page
        p.goto(b.origin)
        b.enter("primeiro@jardim.test")
        p.locator("[data-act=begin]").click()
        p.locator("#say").fill("Corte uma hora, use Lívia neutra, agende após confirmação")
        p.locator("#say").press("Enter")
        b.expect(p.locator(".board .done")).to_have_count(5)
        p.reload()
        b.expect(p.locator(".board .done")).to_have_count(5)
        p.locator("[data-act=review]").first.click()
        simulations = []
        p.on("request", lambda r: simulations.append(r.url) if "/api/simulation" in r.url else None)
        b.expect(p.locator(".board")).to_contain_text("Revisão")
        p.get_by_role("button", name="Confirmar e abrir painel").click()
        p.locator("[data-check]").wait_for()
        assert provision.provision_one(store)
        p.locator(".routine").wait_for(timeout=25000)
        assert p.url.endswith("#inicio") and not simulations
        b.capture("guided-home")
        p.reload()
        p.locator(".routine").wait_for()
        assert p.locator("#guided").count() == 0 and not simulations


def test_incremental_catalog():
    saved = dict(
        team=[dict(name="Lia", job="Unhas"), dict(name="Bia", job="Cabelo")],
        hours=dict(days=[2], start=540, end=1080),
        city="Santos",
    )

    def change(services, removed=()):
        proposal = guide.ModelAnswer(facts=dict(services=services), remove_services=list(removed))
        return guide.reconcile(proposal, saved, "2h30 e 40 min")

    partial = change(
        [
            dict(name="Mão", reais=39.90, people=["Lia"]),
            dict(name="Mechas", reais=120, people=["Bia"]),
            dict(name="Pé"),
        ]
    )
    assert not partial.checks()[3]
    saved = partial.model_dump()
    context = guide.model_facts(saved)
    assert context["services"][0]["reais"] == 39.9
    assert "cents" not in str(context)
    corrected = change(
        [dict(name="mechas", reais=125, trecho_duracao="2h30", minutes=150, people=["Bia"])], ["pé"]
    )
    assert not corrected.checks()[3]
    saved = corrected.model_dump()
    final = change([dict(name="Mão", trecho_duracao="40 min", minutes=40, people=["Lia"])])
    assert final.checks()[3] and final.city == "Santos"
    assert [(o.cents, o.minutes, o.people) for o in final.services] == [
        (3990, 40, ["Lia"]),
        (12500, 150, ["Bia"]),
    ]
    final.services[0].cents = None
    assert not final.checks()[3]


def test_price_is_not_a_duration():
    def model(prompt, message):
        return json.dumps(
            dict(
                reply="Quanto tempo levo em Corte e Escova?"
                if "revisar" in json.loads(message)
                else "Qual o preço em centavos?",
                facts=dict(
                    services=[
                        dict(
                            name="Corte", reais=70, minutes=70, trecho_duracao="70", people=["Lia"]
                        ),
                        dict(
                            name="Escova",
                            reais=45,
                            minutes=45,
                            trecho_duracao="45 min",
                            people=["Lia"],
                        ),
                    ]
                ),
            )
        )

    a = ask_script(model, dict(facts={}, history=[]), "Corte (70) e Escova (45)")
    assert [(o.minutes, o.cents) for o in a.facts.services] == [(None, 7000), (None, 4500)]
    assert "Corte e Escova" in a.reply and "centavos" not in a.reply


def test_time_order_and_contextual_confirmation():
    draft = dict(facts={}, history=[])

    def model(prompt, message):
        return json.dumps(
            dict(
                reply="Quanto dura cada serviço, Mechas e Corte, nessa ordem?",
                foco="tempos",
                facts=dict(
                    salon="Flor",
                    city="Santos",
                    team=[dict(name="Bia", job="Cabelo")],
                    hours=dict(days=[3], start=540, end=1080),
                    services=[
                        dict(name=name, reais=price, people=["Bia"])
                        for name, price in [("Mechas", 180), ("Corte", 60)]
                    ],
                ),
            )
        )

    first = ask_script(model, draft, "Salão Flor, Santos. Bia faz mechas e corte.")
    assert first.facts.profile is None and first.action == "times"
    assert "Mechas e Corte" in first.reply
    draft.update(action=first.action, facts=first.facts.model_dump())
    assert guide.ordered_minutes(draft, "180 reais e 50") is None
    assert guide.ordered_minutes(draft, "40") is None
    second = ask_script(response("Como deve ser o atendimento?", foco="estilo"), draft, "150 e 45")
    assert second.action == "profile"
    assert [(o.cents, o.minutes) for o in second.facts.services] == [(18000, 150), (6000, 45)]
    draft.update(action=second.action, facts=second.facts.model_dump())
    draft["facts"]["proposed"] = dict(assistant="Lívia", tone="neutra", rule="confirm")
    draft["history"] = [dict(me=False, text="Posso agendar após confirmação da cliente?")]
    done = ask_script(decision("confirm"), draft, "Sim, pode ser assim.")
    assert done.action == "review" and done.facts.profile.rule == "confirm"

    def hypothetical(prompt, message):
        return json.dumps(
            dict(
                intent="consultar",
                facts=dict(salon="Outra"),
                remove_services=["Corte"],
                reply="Você quer um exemplo?",
            )
        )

    draft.update(action=done.action, facts=done.facts.model_dump())
    answer = ask_script(hypothetical, draft, "E se eu tirar o corte?")
    assert answer.facts == done.facts and answer.reply == "Você quer um exemplo?"


def test_history_fits_transport_without_dropping_new_turn():
    def deliver(payload):
        assert len(payload) <= 16000
        data = json.loads(json.loads(payload)["messages"][1]["content"])
        assert data["message"] == "Quanto custa?" and data["facts"]["salon"] == "Mar"
        assert len(data["recent"]) < 8 and data["recent"][-1]["text"] == "oi"
        return json.dumps(
            dict(reply="Oi!") if "stage" in data else dict(intent="consultar", facts={})
        )

    draft = dict(
        facts=dict(salon="Mar"),
        history=[dict(me=True, text="ó" * 1750), dict(me=False, text="oi")] * 4,
    )
    guide.ask(guide_model.structured(deliver), draft, "Quanto custa?")


def test_parentheses_recover_missing_price_without_inventing_time():
    proposal = guide.ModelAnswer(
        facts=dict(
            services=[
                dict(name="Corte", minutes=30, trecho_duracao="30"),
                dict(name="Escova", reais=90),
            ]
        ),
    )
    data = guide.reconcile(proposal, {}, "corte (30) e escova (R$ 59,90)")
    assert [(o.cents, o.minutes) for o in data.services] == [(3000, None), (5990, None)]
    assert guide.listed_price("Pé", "Spa (30 min)") is None
    assert guide.listed_price("Corte", "tempos em minutos: corte (30)") is None


@browser_only
def test_services_inside_chat(tmp_path):
    folder = tmp_path / "lines"
    folder.mkdir(mode=0o700)
    data = dict(
        reply="Vamos lá",
        facts=dict(
            salon="Brisa",
            city="Natal",
            team=[dict(name="Bia", job="Cabelo"), dict(name="Lara", job="Unhas")],
            hours=dict(days=[2, 3], start=540, end=1080),
        ),
    )
    service = guide.Guide(folder, scripted(lambda a, b: json.dumps(data)))
    with platform(tmp_path, samples=False) as store, browser(store, onboarding=service) as b:
        p = b.page
        p.goto(b.origin)
        b.enter("linha@brisa.test")
        p.locator("[data-act=begin]").click()
        p.locator("#say").fill("Brisa em Natal")
        p.locator("#say").press("Enter")
        b.expect(p.locator(".ask .lineItems .lineGrid")).to_have_count(3)
        assert not p.locator("dialog[open]").count()
        for i, price, time in ((2, "120", "2h30"), (3, "45,90", "40")):
            p.get_by_label(f"Preço {i}").fill(price)
            p.get_by_label(f"Minutos {i}").fill(time)
        with p.expect_response("**/guide/services") as result:
            p.locator(".keepLines").click()
        assert result.value.json()["facts"]["services"] == [
            dict(name="Progressiva", cents=12000, minutes=150, people=["Bia"]),
            dict(name="Manicure", cents=4590, minutes=40, people=["Lara"]),
        ]
        p.reload()
        box = p.locator("#say")
        b.expect(box).to_have_value("")
        box.fill("Quero que seja")
        p.get_by_role("button", name="Profissional", exact=True).click()
        p.get_by_role("button", name="Direta", exact=True).click()
        b.expect(box).to_have_value("Quero que seja profissional, direta")
        p.locator('[data-act="review"]').first.click()
        b.expect(p.locator(".review .item")).to_have_count(2)
        p.locator('[data-act="correct:4"]').click()
        b.expect(box).to_have_value("Quero que seja profissional, direta")
        p.locator('[data-act="edit:3"]').first.click()
        b.expect(p.locator(".lineItems .lineGrid")).to_have_count(2)
        p.locator(".lineItems input").first.evaluate("""el=>{
            const data=new DataTransfer()
            data.setData("text/plain","Nome\\tPreço\\tMinutos\\nEscova\\t75,50\\t45")
            el.dispatchEvent(new ClipboardEvent("paste",{clipboardData:data,bubbles:true}))
        }""")
        b.expect(p.get_by_label("Preço 3")).to_have_value("75,50")


def test_setup_edits_keep_links_and_validate_pause():
    facts = dict(
        salon="Mar",
        city="Natal",
        team=[dict(name="Bia", job="Cabelo")],
        services=[dict(name="Corte", cents=5000, minutes=40, people=["Bia"])],
        hours=dict(days=[2], start=540, end=1080),
    )
    _, answer = guide.setup_answer(
        dict(facts=facts),
        guide.Roster(revision=1, team=[dict(original="Bia", name="Beatriz", job="Cabelo")]),
    )
    assert answer.facts.services[0].people == ["Beatriz"]
    assert answer.action == "profile"
    with pytest.raises(guide.HTTPException) as ex:
        guide.setup_answer(
            dict(facts=facts),
            guide.Schedule(revision=1, hours=dict(days=[2], start=540, end=1080, pause=[500, 600])),
        )
    assert ex.value.status_code == 422


@browser_only
@pytest.mark.parametrize(("engine", "width"), [("chromium", 1320), ("webkit", 390)])
def test_team_hours_inside_chat(tmp_path, engine, width):
    folder = tmp_path / "setup"
    folder.mkdir(mode=0o700)
    data = dict(reply="Vamos começar?", facts=dict(salon="Sol", city="Natal"))

    def respond(prompt, payload):
        if json.loads(payload)["message"] == "Teste de saldo":
            raise guide.HTTPException(402, "Limite de teste.")
        return json.dumps(data)

    service = guide.Guide(folder, scripted(respond))
    with (
        platform(tmp_path, samples=False) as store,
        browser(store, engine, width, height=820, onboarding=service) as b,
    ):
        p = b.page
        p.goto(b.origin)
        b.enter("primeiro@sol.test")
        p.locator("[data-act=begin]").click()
        p.locator("#say").fill("Teste de saldo")
        p.locator("#say").press("Enter")
        p.get_by_text("Limite de IA da homologação").wait_for()
        assert not p.locator('[data-act="refresh"]').count()
        p.get_by_text("Voltar à conversa").click()
        b.expect(p.locator("#say")).to_have_value("Teste de saldo")
        p.locator("#say").fill("Salão Sol em Natal")
        p.locator("#say").press("Enter")
        p.locator("[data-name]").first.fill("Bia")
        p.locator("[data-job]").first.fill("Cabelo")
        p.locator(".addLine").click()
        p.locator("[data-name]").last.fill("Lara")
        p.locator("[data-job]").last.fill("Unhas")
        p.locator(".keepLines").click()
        p.locator(".weekPick button").nth(1).click()
        p.locator(".weekPick button").nth(2).click()
        p.locator(".addLine").click()
        p.get_by_label("Fechamento").fill("1730")
        with p.expect_response("**/guide/setup") as saved:
            p.locator(".keepLines").click()
        result = saved.value.json()
        assert result["facts"]["hours"] == dict(days=[2, 3], start=540, end=1050, pause=[720, 780])
        assert result["checks"][:3] == [True] * 3
        p.reload()
        b.expect(p.locator(".lineItems .lineGrid")).to_have_count(3)
        if width < 850:
            p.locator("[data-act=progress]").click()
        p.locator('[data-act="edit:1"]:visible').first.click()
        b.expect(p.locator("[data-name]").last).to_have_value("Lara")


def response(reply, **extra):
    def respond(prompt, payload):
        return json.dumps({"facts": {}, "reply": reply, **extra})

    return respond


def decision(rule):
    def respond(prompt, payload):
        data = json.loads(payload)
        return json.dumps(
            dict(
                intent="personalizar",
                foco="revisao",
                escolha_atendimento=data["message"],
                facts=dict(profile=dict(rule=rule)),
                reply="Confira o que ficou combinado na ficha.",
            )
        )

    return respond


def test_personality_does_not_start_rehearsal_or_rewrite_catalog():
    draft = dict(
        facts=dict(
            salon="Aurora",
            city="Recife",
            team=[dict(name="Ana", job="Cabelo")],
            hours=dict(days=[1, 2, 3, 4], start=540, end=1080),
            services=[dict(name="Corte", cents=5000, minutes=60, people=["Ana"])],
        ),
        action="profile",
        history=[],
    )

    def model(prompt, payload):
        return json.dumps(
            dict(
                intent="personalizar",
                escolha_atendimento=json.loads(payload)["message"],
                facts=dict(
                    salon="Outro",
                    profile=dict(
                        assistant="Mariana",
                        tone="formal",
                        note="Profissional, firme",
                    ),
                ),
                remove_services=["Corte"],
                reply="Mariana pode marcar após a cliente confirmar?",
                foco="permissao",
            )
        )

    first = ask_script(
        model, draft, "se apresente como mariana, ser extremamente profissional e dura"
    )
    assert first.action == "profile" and not first.facts.profile
    assert first.facts.proposed.assistant == "Mariana" and "Sou Mariana" not in first.reply
    assert first.facts.salon == "Aurora" and first.facts.services[0].name == "Corte"
    draft.update(facts=first.facts.model_dump())
    draft["history"] = [dict(me=False, text=first.reply)]
    assert ask_script(decision("confirm"), draft, "sim").facts.profile.assistant == "Mariana"
    for msg in ("eai?", "nada, avance", "não", "não", "pode só responder dúvidas"):
        interpret = (
            decision("answer")
            if "dúvidas" in msg
            else response("Qual permissão?", intent="consultar")
            if msg == "eai?"
            else response("Pode conferir.", intent="seguir")
        )
        a = ask_script(interpret, draft, msg)
        draft.update(facts=a.facts.model_dump(), action=a.action)
        if msg != "eai?":
            assert a.action == "review"
            assert a.facts.profile.rule == ("answer" if "dúvidas" in msg else "draft")
            assert a.facts.profile.assistant == "Mariana"
            assert a.facts.profile.note == "Profissional, firme"


def test_conversation_only_keeps_personality_and_ends_permission_step():
    chosen = guide.Profile(
        assistant="Lívia",
        tone="formal",
        rule="confirm",
        note="Prestativa, profissional e acolhedora",
    )
    facts = guide.Facts(
        salon="Flor",
        city="Natal",
        team=[dict(name="Ana", job="Cabelo")],
        hours=dict(days=[2], start=540, end=1080),
        services=[dict(name="Escova", cents=8000, minutes=40, people=["Ana"])],
        proposed=chosen,
    )
    draft = dict(
        facts=facts.model_dump(),
        action="profile",
        history=[dict(me=False, text=guide.preferences(facts).reply)],
    )

    seen = []

    def model(prompt, payload):
        data = json.loads(payload)
        seen.append(data["message"])
        assert data["recent"] == draft["history"]
        return decision("answer")(prompt, payload)

    for message in (
        "prefiro que ela só fale com a cliente",
        "só vai falar com a cliente",
        "ela pode apenas conversar com as clientes",
        "só responder dúvidas",
    ):
        a = ask_script(model, draft, message)
        assert seen[-1] == message
        assert a.action == "review" and "Confira" in a.reply
        assert a.facts.profile == chosen.model_copy(update={"rule": "answer"})
        assert not a.facts.proposed and a.facts.checks() == [True] * 5 + [False]
        assert ask_script(model, dict(draft, facts=a.facts.model_dump()), message) == a
    a = ask_script(model, draft, "Os horários ficam comigo. Ela cuida das mensagens.")
    assert a.facts.profile.rule == "answer" and a.facts.salon == "Flor"
    hypothesis = response(
        "Isso preserva sua agenda.", intent="consultar", facts={"profile": {"rule": "answer"}}
    )
    assert ask_script(hypothesis, draft, "E se ela só falar com a cliente?").facts == facts
    assert ask_script(hypothesis, draft, "E se a agenda ficar comigo?").facts == facts

    for phrase in (
        "os horários quem resolve sou eu, ela fica só com as conversas",
        "prefiro que o agendamento fique comigo e ela cuide apenas das mensagens",
    ):
        assert ask_script(model, draft, phrase).facts.profile.rule == "answer"


def test_same_text_different_context_and_untrusted_permission():
    profile = dict(assistant="Malu", tone="formal", note="Breve", rule="draft")
    draft = dict(facts=dict(proposed=profile), history=[])
    seen = []

    def contextual(prompt, payload):
        data = json.loads(payload)
        if not data.get("stage"):
            seen.append(data["message"])
        if data["recent"][-1]["text"] == "Quem atende?":
            return response("Certo, qual é o nome?", intent="consultar")(prompt, payload)
        return response(
            "Certo.",
            intent="personalizar",
            escolha_atendimento=data["message"],
            facts=dict(profile=dict(rule="answer")),
        )(prompt, payload)

    for question, expected in (("Quem atende?", False), ("Ela só conversa?", True)):
        draft["history"] = [dict(me=False, text=question)]
        a = ask_script(contextual, draft, "isso")
        assert bool(a.facts.profile) == expected
    assert seen == ["isso", "isso"]
    invalid = response(
        "Pronto",
        intent="personalizar",
        escolha_atendimento="pode marcar",
        facts=dict(profile=dict(rule="confirm")),
    )
    with pytest.raises(guide.HTTPException) as err:
        ask_script(invalid, draft, "mais próxima das pessoas")
    assert err.value.status_code == 502 and draft["facts"] == dict(proposed=profile)


def test_voice_has_only_validated_facts_and_no_write_capability():
    stages = []

    def interpret_and_write(prompt, payload):
        data = json.loads(payload)
        stages.append(data.get("stage"))
        if "stage" not in data:
            return json.dumps(
                dict(
                    facts=dict(
                        services=[dict(name="Escova", reais=60, minutes=60, trecho_duracao="60")]
                    )
                )
            )
        assert data["facts"]["services"][0]["minutes"] is None
        assert data["facts"]["services"][0]["reais"] == 60
        return json.dumps(dict(reply="Quanto tempo dura a escova?", foco="tempos"))

    a = guide.ask(interpret_and_write, dict(facts={}, history=[]), "Escova (60)")
    assert stages == [None, "redacao"] and a.action == "times"

    def inject(prompt, payload):
        if "stage" not in json.loads(payload):
            return json.dumps(dict(intent="consultar", facts={}))
        return json.dumps(dict(reply="Feito", facts=dict(profile=dict(rule="confirm"))))

    with pytest.raises(guide.HTTPException):
        guide.ask(inject, dict(facts={}, history=[]), "Oi")
