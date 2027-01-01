"""Actual on-device journey with local services, calendar and fake provider transport."""

import secrets
import time
from types import SimpleNamespace

import pytest

pytest.importorskip("psycopg")
pytest.importorskip("jwt")
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from tribel_browser import browser, browser_only
from tribel_lab import CLIENT, Web, isolated, line_fixture, platform_fixture, web_fixture  # noqa: F401

pytestmark = [isolated, browser_only]


def profile(b, assistant="Maya"):
    p = b.page
    p.locator('.hero a[href="#assistente"]').click()
    for name, value in dict(
        assistant=assistant,
        summary="Atendimento especializado para marcas locais.",
        address="Atendimento online",
        hours="De segunda a sexta, das 9h às 18h.",
        expressions="Boas-vindas!",
        rules="Confirmar antes de registrar.\nEncaminhar exceções.",
        fallback="Conferir com a equipe.",
    ).items():
        p.locator(f'#assistant [name="{name}"]').fill(value)
    p.locator("#assistant [name=autonomy]").select_option("confirm")
    p.locator("#assistant [name=tone]").select_option("elegante")
    p.locator("#assistant button[type=submit]").click()
    p.locator(".hero, .routine").wait_for()
    b.expect(p.locator(".hero h1")).to_contain_text(assistant)


def rehearse(b, expected):
    p = b.page
    p.locator('.hero a[href="#ensaio"]').click()
    p.locator("#scenario button").click()
    p.locator("#review").wait_for()
    b.expect(p.locator("#transcript")).to_contain_text(expected)
    b.capture("rehearsal")
    p.locator("#review input").check()
    p.locator("#review button").click()
    p.locator(".routine").wait_for()


@pytest.mark.parametrize("engine,width", [("chromium", 1366), ("webkit", 390)])
def test_agency_journey(store, engine, width):
    with browser(store, engine, width) as b:
        p = b.page
        b.create("agencia")
        assert not p.locator('a[href="#agenda"]').count()
        profile(b)
        b.navigate("conhecimento")
        p.locator("[data-add]").click()
        p.locator("#modal [name=topic]").fill("Primeira conversa")
        p.locator("#modal [name=statement]").fill("Reunião de boas-vindas online.")
        p.locator("#modal [type=submit]").click()
        p.locator("[data-edit]").wait_for()
        b.navigate("equipe")
        p.locator("[data-add]").click()
        assert not p.locator('#modal option[value="agenda"]').count()
        p.locator("#modal [name=email]").fill("equipe@aurora.test")
        p.locator("#modal [type=checkbox]").check()
        p.locator("#modal button[type=submit]").click()
        p.get_by_text("equipe@aurora.test").wait_for()
        b.navigate("inicio")
        rehearse(b, "Brisa")
        b.capture("agency")
        b.expect(p.locator(".routine")).to_contain_text("Nenhuma pendência para hoje")
        b.navigate("assinatura")
        p.get_by_text("Demonstração gratuita").wait_for()
        b.capture("subscription")
        b.navigate("whatsapp")
        p.get_by_text("Sem conexão", exact=True).wait_for()
        assert not p.locator("[data-register],[data-control]").count()


def test_schedule_journey_and_rehearsal(store):
    with browser(store) as b:
        p = b.page
        b.create("beleza", "Espaço Flor")
        profile(b, "Elisa")
        p.locator('.hero a[href="#servicos"]').click()
        p.locator("[data-add]").click()
        for name, value in dict(
            name="Corte", minutes="45", value="95,50", category="Cabelo"
        ).items():
            p.locator(f'#modal [name="{name}"]').fill(value)
        p.locator("#modal [type=submit]").click()
        p.locator("#services [data-edit]").wait_for()
        b.expect(p.locator("#services")).to_contain_text("95,50")
        b.capture("catalogue")
        b.navigate("agenda")
        p.locator("#ag-team").click()
        p.locator('[data-at="new"]').click()
        p.locator("#at-edit [name=person]").fill("Laura")
        p.locator("#at-edit [name=enabled]").check()
        p.locator('button[form="at-edit"]').click()
        p.locator("#at-edit").wait_for(state="hidden")
        b.expect(p.locator("#ag-filter")).to_contain_text("Laura")
        b.navigate("inicio")
        rehearse(b, "Corte")
        b.capture("business")
        b.navigate("equipe")
        p.locator("[data-add]").click()
        b.expect(p.locator("#modal [name=role]")).to_have_value("agenda")


def test_register_channel_in_local_provider(line):
    with browser(line.store, web=line.web) as b:
        p = b.page
        b.create("beleza")
        b.navigate("whatsapp")
        p.locator("[data-register]").click()
        with line.store.control() as db:
            tenant = db.execute("SELECT id FROM tenants").fetchone()["id"]
        cfg = line.keys[tenant] = dict(
            number="+15550001661",
            verifier="+15550002771",
            waba="1200030",
            api=secrets.token_hex(20),
            secret=secrets.token_hex(22),
        )
        for name, value in cfg.items():
            p.locator(f'#modal [name="{name}"]').fill(value)
        p.locator("#modal [type=submit]").click()
        challenge = p.locator("[data-check]").inner_text()
        line.lines[tenant] = dict(url=p.locator("[name=url]").input_value())
        assert cfg["api"] not in p.content() and cfg["secret"] not in p.content()
        assert not p.locator("[data-control=request]").count()
        line.emit(tenant, text=challenge, peer=cfg["verifier"])
        p.locator("[data-check-state]").click()
        p.get_by_text("Número verificado", exact=True).wait_for()
        assert challenge not in p.content() and not p.locator("[data-control=request]").count()
        b.capture("connected")
        p.locator("[data-control=disconnect]").click()
        p.locator("#modal [type=submit]").click()
        p.get_by_text("Sem conexão", exact=True).wait_for()
        assert not line.sent


def test_google_in_local_frame(store):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    keys = SimpleNamespace(get_signing_key=lambda _: SimpleNamespace(key=key.public_key()))
    web = Web(store, google_client_id=CLIENT, keys=keys)

    def credential(nonce):
        now = int(time.time())
        return jwt.encode(
            dict(
                email="novo@empresa.test",
                email_verified=True,
                hd="empresa.test",
                iat=now,
                iss="https://accounts.google.com",
                exp=now + 600,
                sub="789",
                aud=CLIENT,
                nonce=nonce,
            ),
            key,
            algorithm="RS256",
            headers={"kid": "local"},
        )

    with browser(store, web=web, worker=False) as b:
        p = b.page
        p.expose_function("makeCredential", credential)
        p.route(
            "https://accounts.google.com/gsi/client**",
            lambda route: route.fulfill(
                status=200,
                content_type="text/javascript",
                body="""
              window.google={accounts:{id:{initialize(data){this.demo=data},
               renderButton(target){const b=document.createElement('button')
               b.textContent='Entrar no teste'
               b.onclick=async()=>this.demo.callback({
                   credential:await makeCredential(this.demo.nonce)})
               target.append(b)}}}};
            """,
            ),
        )
        p.goto(b.origin)
        p.frame_locator("iframe[data-google]").get_by_text("Entrar no teste").click()
        p.locator("#create").wait_for()
        assert "novo@empresa.test" not in p.evaluate("JSON.stringify(sessionStorage)")


@pytest.mark.parametrize(
    ("mode", "count", "drafts"), [("draft", 0, 1), ("answer", 0, 0), ("confirm", 2, 0)]
)
def test_simulation_separates_suggestions_and_sent_examples(web, mode, count, drafts):
    from tribel_lab import profile as publish
    from tribel_lab import staff

    _, owner = web.signup()
    publish(web, owner, autonomy=mode)
    staff(web, owner)
    # Enter with the existing synthetic session so the same owner reviews the setup.
    with browser(web.store, web=web) as b:
        p = b.page
        p.goto(b.origin)
        p.evaluate(
            """token=>sessionStorage.setItem('tribel.tab.v7',JSON.stringify({
           token,scope:"company",expires:new Date(Date.now()+60000).toISOString()
        }))""",
            owner,
        )
        p.reload()
        p.locator(".hero, .routine").wait_for()
        b.navigate("ensaio")
        p.locator("#scenario button").click()
        p.locator("#review").wait_for()
        assert p.locator(".bubble.mine").count() == count
        assert p.locator(".bubble.internal").count() == drafts
        if mode == "answer":
            assert p.get_by_text("Sem resposta automática.", exact=False).count() == 2
        if drafts:
            p.get_by_text("Sugestão interna · sem envio").wait_for()
        assert not web.request("agenda", owner)["visits"]


def test_zero_limit_never_offers_activation(line):
    from tribel_lab import check_business, offer, staff, subscribe
    from tribel_lab import profile as publish

    key, owner = line.setup()
    web = line.web
    admin = web.admin()
    web.request("tribel/plan", admin, offer(cap_microbrl=0))
    subscribe(web, admin, key)
    publish(web, owner)
    staff(web, owner)
    check_business(web, owner)
    with browser(web.store, web=web) as b:
        p = b.page
        p.goto(b.origin)
        p.evaluate(
            """token=>sessionStorage.setItem('tribel.tab.v7',JSON.stringify({
           token,scope:"company",expires:new Date(Date.now()+60000).toISOString()
        }))""",
            owner,
        )
        p.reload()
        p.locator(".hero, .routine").wait_for()
        b.navigate("whatsapp")
        p.get_by_text("não tem limite de IA", exact=False).wait_for()
        assert not p.locator("[data-control=request]").count() and not line.sent


def test_large_business_can_revise_its_registration_without_an_invalid_approval(web):
    from tribel_scale import catalogue, hire

    _, owner = web.signup()
    items = catalogue(web, owner, facts=100, characters=490)
    hire(web, owner, items, 3)
    with browser(web.store, "webkit", 390, web=web) as b:
        p = b.page
        p.goto(b.origin)
        p.evaluate(
            """token=>sessionStorage.setItem('tribel.tab.v7',JSON.stringify({
           token,scope:"company",expires:new Date(Date.now()+60000).toISOString()
        }))""",
            owner,
        )
        p.reload()
        p.locator(".hero, .routine").wait_for()
        b.navigate("ensaio")
        p.locator("#scenario button").click()
        p.get_by_text("Catálogo e Conhecimento", exact=False).wait_for()
        assert not p.locator("#review").count()
        assert not web.request("business", owner)["simulated"]
        catalogue(web, owner, facts=60, characters=320)
        p.reload()
        p.locator("#scenario button").click()
        p.locator("#review").wait_for()
        assert not web.request("agenda", owner)["visits"]
