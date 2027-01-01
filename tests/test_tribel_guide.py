import json
from uuid import uuid4

from fastapi.testclient import TestClient
from tribel_browser import browser, browser_only
from tribel_lab import WEB, Web, check_business, isolated, platform

from rj_studio_ai.tribel import guide, guide_model, provision
from rj_studio_ai.tribel.http import create_app

pytestmark = isolated


def test_first_salon(tmp_path):
    with platform(tmp_path, samples=False) as store:
        web = Web(store)
        result = dict(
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
        service = guide.Guide(path, lambda a, b: json.dumps(result))
        app = create_app(store, web.settings, deliver=web.codes.__setitem__, onboarding=service)
        web.client = TestClient(app, base_url=WEB, headers={"Origin": WEB})
        user = web.login("ana@luz.test")
        other = web.login("outra@luz.test")
        assert web.request("account", user)["guide"]
        form = dict(message="Corte 45 min, manicure 40 min", revision=0)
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
        company = web.request("guide/confirm", user, confirm)["id"]
        assert provision.provision_one(store)
        token = web.enter(user, company)
        assert web.request("context", token)["guide"]
        web.request("guide/apply", token, {})
        web.request("guide/apply", token, {})
        business = web.request("business", token)
        assert business["configured"] and business["details"]["assistant"] == "Lua"
        assert len(business["document"]["services"]) == 2
        web.request("guide", token, None, 403)
        web.request("guide/apply", other, {}, 403)
        web.request("guide/finish", token, {}, 409)
        check_business(web, token)
        web.request("guide/finish", token, {})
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
        return json.dumps(dict(reply="Oi!", facts={}))

    draft = dict(history=[], facts={}, actor="PRIVATE", email="PRIVATE")
    assert guide.ask(guide_model.structured(deliver), draft, "Oi").reply == "Oi!"


@browser_only
def test_verified_email_to_dashboard(tmp_path):
    folder = tmp_path / "dialogue"
    folder.mkdir(mode=0o700)
    result = dict(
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
    service = guide.Guide(folder, lambda a, b: json.dumps(result))
    with platform(tmp_path, samples=False) as store, browser(store, onboarding=service) as b:
        p = b.page
        p.goto(b.origin)
        b.enter("primeiro@jardim.test")
        p.locator("[data-act=begin]").click()
        p.locator("#say").fill("Corte uma hora")
        p.locator("#say").press("Enter")
        b.expect(p.locator(".board .done")).to_have_count(5)
        p.reload()
        b.expect(p.locator(".board .done")).to_have_count(5)
        p.locator("[data-act=review]").first.click()
        p.locator("[data-act=confirm]").click()
        p.locator("[data-check]").wait_for()
        assert provision.provision_one(store)
        p.locator("[data-act=approve]").click(timeout=25000)
        p.locator(".routine").wait_for()
        b.capture("guided-home")
        p.reload()
        p.locator(".routine").wait_for()
        assert p.locator("#guided").count() == 0


def test_incremental_catalog():
    saved = dict(
        team=[dict(name="Lia", job="Unhas"), dict(name="Bia", job="Cabelo")],
        hours=dict(days=[2], start=540, end=1080),
        city="Santos",
    )

    def change(services, removed=()):
        proposal = guide.ModelAnswer(
            reply="Certo", facts=dict(services=services), remove_services=list(removed)
        )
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
                reply="Qual o preço em centavos?",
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

    a = guide.ask(model, dict(facts={}, history=[]), "Corte (70) e Escova (45)")
    assert [(o.minutes, o.cents) for o in a.facts.services] == [(None, 7000), (None, 4500)]
    assert "Corte e Escova" in a.reply and "centavos" not in a.reply
