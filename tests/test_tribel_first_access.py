"""Production entry settings with isolated PostgreSQL and synthetic providers."""

import json
import os
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from uuid import uuid4

import httpx
import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from tribel_lab import (
    ADMIN,
    CLIENT,
    WEB,
    Line,
    Model,
    Web,
    authority,
    check_business,
    flush,
    google_fixture,
    isolated,
    offer,
    permit,
    platform,
    subscribe,
    switch,
)

from rj_studio_ai.tribel import activation, dispatch, guide_live, provision
from rj_studio_ai.tribel.settings import FirstAccess, Settings


@pytest.fixture
def limits(tmp_path, monkeypatch):
    folder = tmp_path / "guide"
    folder.mkdir(mode=0o700)
    monkeypatch.setattr(guide_live, "ROOT", folder)
    key = tmp_path / "model"
    key.write_text(uuid4().hex)
    key.chmod(0o600)
    monkeypatch.setattr(guide_live, "MODEL_KEY", key)
    return FirstAccess(account_cents=3, monthly_cents=6)


def test_private_opt_in(limits):
    settings = dict(origin=WEB, admin=ADMIN, admin_key="a" * 43, google_client_id=CLIENT)
    assert Settings(**settings).first_access is None
    with pytest.raises(ValidationError):
        Settings(**settings, first_access=limits)
    for value in (0, True, "3", 7):
        with pytest.raises(ValidationError):
            FirstAccess(**(limits.model_dump() | dict(account_cents=value)))
    with pytest.raises(PermissionError):
        guide_live.ROOT.chmod(0o755)
        guide_live.LiveGuide(limits)


def test_parallel_reservations_and_restart(limits, monkeypatch):
    monkeypatch.setattr(guide_live, "month", lambda: "2027-01")
    service = guide_live.LiveGuide(limits)

    def reserve(actor):
        try:
            service.reserve(actor, 0, 3 * guide_live.CENT)
            return 200
        except HTTPException as exc:
            return exc.status_code

    with ThreadPoolExecutor(8) as pool:
        assert sorted(pool.map(reserve, ["same"] * 5)) == [200] + [409] * 4
        assert sorted(pool.map(reserve, range(5))) == [200] + [402] * 4
    service = guide_live.LiveGuide(limits)
    assert reserve("new") == 402
    monkeypatch.setattr(guide_live, "month", lambda: "2027-02")
    assert reserve("new") == 200
    with closing(sqlite3.connect(service.path)) as db:
        db.execute("UPDATE calls SET pending_until=0")
        db.commit()
    assert reserve("same") == 402


@pytest.mark.parametrize("failure", ["timeout", "negative", "huge", "malformed"])
def test_conservative_accounting(limits, monkeypatch, failure):
    def fail(*args):
        if failure == "timeout":
            raise httpx.ReadTimeout("provider")
        if failure == "malformed":
            return {}
        tokens = -1 if failure == "negative" else 20001
        return dict(
            usage=dict(prompt_tokens=tokens, completion_tokens=10, total_tokens=tokens + 10)
        )

    monkeypatch.setattr(guide_live, "complete", fail)
    service = guide_live.LiveGuide(limits)

    def send(actor):
        with pytest.raises(HTTPException) as exc:
            service.respond(actor, service.read(actor), "Olá")
        return exc.value.status_code

    assert send("one") == 502
    assert send("one") == 402
    assert send("two") == (402 if failure == "huge" else 502)
    assert send("three") == 402


def answer(key, body, timeout):
    payload = json.loads(body)
    assert not payload["store"] and 0 < timeout <= 16
    assert b"@studio.test" not in body and key.get_secret_value().encode() not in body
    data = json.loads(payload["messages"][1]["content"])
    if data.get("stage") == "redacao":
        content = dict(reply="Vamos conferir?", foco="revisao")
    else:
        content = dict(
            escolha_atendimento="agende após confirmação",
            facts=dict(
                salon="Solar" if "Solar" in str(data) else "Luz",
                city="Recife",
                team=[dict(name="Lia", job="Cabelo")],
                hours=dict(days=[1, 2, 3, 4, 5, 6, 7], start=540, end=1080, pause=[]),
                services=[
                    dict(
                        name="Corte", minutes=45, trecho_duracao="45 min", reais=69, people=["Lia"]
                    )
                ],
                profile=dict(assistant="Lua", tone="informal", rule="confirm"),
            ),
        )
    return dict(
        choices=[dict(finish_reason="stop", message=dict(content=json.dumps(content)))],
        usage=dict(prompt_tokens=1000, completion_tokens=100, total_tokens=1100),
    )


def onboard(web, token, salon):
    info = web.request("account", token)
    assert info["guideLive"] and [v["code"] for v in info["verticals"]] == ["beleza"]
    web.request(
        "account/signup", token, dict(operation=uuid4().hex, name=salon, vertical="beleza"), 403
    )
    message = f"{salon} em Recife. Lia faz corte 45 min, use Lua informal, agende após confirmação"
    assert not web.request("guide", token)["history"]
    draft = web.request("guide", token, dict(revision=0, message=message))
    assert draft["checks"][:5] == [True] * 5
    web.request("guide", token, dict(revision=1, message="Mais uma"), 402)
    assert web.request("guide", token) == draft
    key = web.request("guide/confirm", token, dict(operation=uuid4().hex, revision=1))["id"]
    assert provision.provision_one(web.store)
    user = web.enter(token, key)
    web.request("guide/apply", user, {})
    web.request("guide/finish", user, {})
    context = web.request("context", user)
    assert "guide" not in context and context["company"] == salon
    assert not web.request("business", user)["simulated"]
    return key, user


@isolated
def test_signup_google_email_isolation(limits, tmp_path, monkeypatch):
    monkeypatch.setattr(guide_live, "complete", answer)
    with platform(tmp_path) as store:
        web, issue = google_fixture(store, lambda s, **kw: Web(s, first_access=limits, **kw))
        assert web.request("login") == {"google": True, "email": True}
        issue(email_verified=False)
        web.request("guide", status=401)
        a, first = onboard(web, issue(200)["token"], "Solar")
        web.request("tribel", first, status=403)
        b, _ = onboard(web, web.login("outra@studio.test"), "Luz")
        report = web.request("tribel", web.admin())["firstAccess"]
        assert {r["tenant"] for r in report["usage"]} == {a, b}
        assert "@studio.test" not in str(report) and "corte" not in str(report)
        again = web.login("pessoa@studio.test")
        assert [c["id"] for c in web.request("account", again)["companies"]] == [a]
        web.request("account/enter", again, dict(company=b), 403)
        web.request("guide", again, status=403)
        with closing(sqlite3.connect(guide_live.ROOT / "guide.sqlite")) as db:
            assert not db.execute("SELECT * FROM drafts").fetchall()
            assert dict(db.execute("SELECT company,sum(amount) FROM calls GROUP BY company")) == {
                a: 2400000,
                b: 2400000,
            }


@isolated
@pytest.mark.skipif(os.getenv("LIVIA_WORKER_TEST") != "1", reason="workerd")
def test_two_onboarded_salons_same_contact(limits, tmp_path, monkeypatch):
    monkeypatch.setattr(guide_live, "complete", answer)
    with platform(tmp_path, samples=False) as store:
        line, issue = google_fixture(store, lambda s, **kw: Line(s, first_access=limits, **kw))
        web = line.web
        salons = [
            onboard(web, issue(200)["token"], "Solar"),
            onboard(web, web.login("outra@studio.test"), "Luz"),
        ]
        admin = web.admin()
        web.request("tribel/plan", admin, offer(cap_microbrl=100000))
        with (
            authority(store.instance) as service,
            activation.Run(store, service.runtime, client=line.client) as run,
        ):
            for i, (key, user) in enumerate(salons, 1):
                subscribe(web, admin, key)
                line.connect(key, user, i)
                check_business(web, user)
                switch(line, user)
                permit(line, key, service)
                assert run.activate(key)
                line.emit(
                    key, text=f"Oi, mensagem {i}", event="same", identity="same", wamid="same"
                )
                flush(line, key)
            model = Model()
            engine = dispatch.Dispatcher(run, fixture=model.transport)
            for i, (key, user) in enumerate(salons, 1):
                response = f"Oi! Tudo bem? Atendimento {i}."
                model.say(response)
                assert engine.process(key) == "accepted"
                assert line.sent[-1]["from"] == line.keys[key]["number"]
                assert line.sent[-1]["text"]["body"] == response
                assert f"mensagem {3 - i}" not in str(model.seen[-2:])
                assert web.request("subscription", user)["usage"]
            assert len(line.sent) == 2


@isolated
def test_recover_between_signup_and_receipt(limits, tmp_path, monkeypatch):
    monkeypatch.setattr(guide_live, "complete", answer)
    with platform(tmp_path, samples=False) as store:
        web = Web(store, google_client_id=CLIENT, first_access=limits)
        token = web.login("nova@studio.test")
        web.request(
            "guide",
            token,
            dict(
                revision=0, message="Solar, corte 45 min, use Lua informal, agende após confirmação"
            ),
        )
        save = guide_live.LiveGuide.save

        def interrupt(self, db, actor, data):
            if data.get("company"):
                raise OSError
            save(self, db, actor, data)

        with monkeypatch.context() as patch:
            patch.setattr(guide_live.LiveGuide, "save", interrupt)
            web.request("guide/confirm", token, dict(operation=uuid4().hex, revision=1), 503)
        assert provision.provision_one(store)
        (company,) = web.request("account", token)["companies"]
        owner = web.enter(token, company["id"])
        assert web.request("context", owner)["guideLive"]
        web.request("guide/apply", owner, {})
        web.request("guide/finish", owner, {})
        assert web.request("business", owner)["configured"]
        assert (
            web.request("tribel", web.admin())["firstAccess"]["usage"][0]["tenant"] == company["id"]
        )


@isolated
@pytest.mark.skipif(os.getenv("LIVIA_BROWSER54") != "1", reason="Playwright")
def test_meter_mobile(limits, tmp_path, monkeypatch):
    from tribel_browser import browser

    monkeypatch.setattr(guide_live, "complete", answer)
    with platform(tmp_path, samples=False) as store:
        web = Web(store, google_client_id=CLIENT, first_access=limits)
        key, _ = onboard(web, web.login("uma@studio.test"), "Solar")
        onboard(web, web.login("duas@studio.test"), "Luz")
        with browser(store, "chromium", 390, web=web) as b:
            p = b.resume_admin(web.admin())
            b.navigate("consumo")
            area = p.locator("#first-access-cost")
            b.expect(area).to_contain_text("0,0048")
            p.locator("[name=company]").select_option(key)
            b.expect(area).to_contain_text("0,0024")
            b.capture("first-access-meter")
