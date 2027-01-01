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
                    dict(name="Corte", minutes=45, cents=6900, people=["Lia"]),
                    dict(name="Manicure", minutes=40, cents=3900, people=["Lara"]),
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
        form = dict(message="Dados fictícios", revision=0)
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
            services=[dict(name="Corte", minutes=60, cents=7500, people=["Ana"])],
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
        p.locator("#say").fill("Dados fictícios")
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
