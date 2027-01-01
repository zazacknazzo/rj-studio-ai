"""Administrative workflows operate on platform aggregates only."""

import pytest

pytest.importorskip("psycopg")
from tribel_browser import browser, browser_only
from tribel_lab import Web, isolated, platform, profile, staff, visit

from rj_studio_ai.tribel import observe

pytestmark = [isolated, browser_only]


@pytest.fixture
def web(tmp_path):
    with platform(tmp_path, samples=False) as store:
        web = Web(store)
        with web.client:
            yield web


def submit(p):
    p.locator("#modal [type=submit]").click()
    p.locator("#modal").wait_for(state="hidden")


def confirm(p):
    p.locator('#modal input[type="checkbox"]:not([name])').check()
    submit(p)


def enter(web, b):
    p = b.page
    p.goto(b.origin)
    b.enter()
    p.locator("[data-admin]").click()
    p.locator("#modal input[name=key]").fill(web.settings.admin_key.get_secret_value())
    submit(p)
    p.locator("#risks").wait_for()
    return p


def make_plan(p, title, code, monthly):
    p.locator('[data-command="new"]').click()
    for key, value in dict(name=title, code=code, monthly=monthly, cap="30,00").items():
        p.locator(f"#modal [name={key}]").fill(value)
    submit(p)
    p.get_by_role("heading", name=title, exact=True).wait_for()


@pytest.mark.parametrize("engine,width", [("chromium", 1366), ("webkit", 390)])
def test_from_new_account_to_plan_receipt_suspend_resume(web, engine, width):
    key, owner = web.signup(name="Espaço Primavera")
    profile(web, owner)
    pro = staff(web, owner)
    web.request("agenda", owner, visit(owner, web, pro))
    import time

    from rj_studio_ai.tribel import supervisor

    with web.store.control() as db:
        now = int(time.time())
        supervisor.readings(db, now - 120, False, True)
        supervisor.readings(db, now, True, True)
    assert not observe.monitor(web.store)
    with browser(web.store, engine, width, web=web) as b:
        p = enter(web, b)
        b.expect(p.locator("main")).not_to_contain_text("Pessoa de exemplo")
        b.expect(p.locator("main")).not_to_contain_text("@")
        b.capture("admin")
        p.locator("main details summary").filter(has_text="Aplicativo").click()
        b.expect(p.locator("main details[open]")).to_contain_text("Sem leitura")
        b.expect(p.locator("main details[open]")).to_contain_text("Com falha")
        p.get_by_role("heading", name="Disponibilidade interna").scroll_into_view_if_needed()
        b.capture("monitor")
        b.navigate("planos")
        make_plan(p, "Jardim", "jardim", "123,45")
        make_plan(p, "Jardim Mais", "jardim-mais", "230")
        b.capture("plans")
        b.navigate("empresas")
        p.locator("#businesses .firm").click()
        p.locator('[data-command="activate"]').click()
        p.locator("#modal [name=plan]").select_option("jardim")
        confirm(p)
        p.locator('[data-command="plan"]').wait_for()
        b.expect(p.locator("main")).to_contain_text("Jardim")
        assert web.request("subscription", owner)["subscription"]["monthly_cents"] == 12345
        b.capture("enterprise")
        p.locator('[data-command="plan"]').click()
        confirm(p)
        p.locator('[data-command="cancel_change"]').click()
        confirm(p)
        b.expect(p.locator('[data-command="cancel_change"]')).to_have_count(0)
        p.locator(f'main a[href="#financeiro/{key}"]').click()
        p.locator("#bills .bill").click()
        p.locator("#modal [name=amount]").fill("20,00")
        p.locator('#modal [type="checkbox"]').check()
        p.locator("#modal [type=submit]").click()
        p.locator("#modal .error:not(:empty)").wait_for()
        assert web.request("subscription", owner)["invoices"][0]["status"] == "open"
        p.locator("#modal [name=amount]").fill("123,45")
        submit(p)
        b.expect(p.locator("#bills")).to_contain_text("Paga")
        b.capture("ledger")
        assert web.request("subscription", owner)["invoices"][0]["status"] == "paid"
        b.navigate("empresas")
        p.locator("#businesses .firm").click()
        p.locator('[data-command="suspend"]').click()
        confirm(p)
        p.locator('[data-command="resume"]').wait_for()
        web.request("context", owner, status=403)
        p.locator('[data-command="resume"]').click()
        confirm(p)
        p.locator('[data-command="suspend"]').wait_for()
        web.request("context", owner, status=401)
        b.navigate("eventos")
        b.expect(p.locator("#events")).to_contain_text("Pagamento registrado")
        b.expect(p.locator("#events")).to_contain_text("Empresa retomada")
        assert "Pessoa de exemplo" not in p.locator("main").inner_text()
        b.navigate("incidentes")
        p.locator("#alerts [data-alert]").first.click()
        submit(p)
        b.expect(p.locator("#alerts")).to_contain_text("Em análise")
        b.capture("alerts")
        b.navigate("consumo")
        b.expect(p.locator("#models")).to_contain_text("Nenhuma chamada")
        b.navigate("segmentos")
        b.expect(p.locator("main .contract")).to_have_count(1)
        b.expect(p.locator("main")).to_contain_text("Salão e beleza")
        b.capture("segments")


def test_admin_huge_names_and_no_unverified_cross_role_controls(web):
    a, owner = web.signup("outro@cadastro.test", name="A" * 90)
    web.signup("cadastro@cadastro.test", name="A" * 90)
    with browser(web.store, "webkit", 360, web=web) as b:
        p = enter(web, b)
        b.navigate("empresas")
        b.expect(p.locator("#businesses a")).to_have_count(2)
        b.capture("long-list")
        p.locator(".search-field input").fill(a[:8])
        b.expect(p.locator("#businesses a")).to_have_count(1)
        p.locator("#businesses a").click()
        p.locator('[data-command="activate"]').click()
        p.get_by_text("Sem outro plano disponível", exact=True).wait_for()
        b.capture("no-contract")
        submit(p)
        b.navigate("financeiro")
        p.locator("#bills .empty").wait_for()
        b.capture("ledger-long")
        web.request("tribel", owner, status=403)


def test_admin_separates_unsettled_from_accounted_usage(web):
    from test_tribel_costs import METRIC, active, claim
    from tribel_lab import live_plan

    from rj_studio_ai.tribel import costs

    admin, key, _ = live_plan(web)
    active(web, key)
    hold = claim(web, key)
    with web.store.control() as db:
        assert costs.settle(db, hold, METRIC, 215) == 180
    pending = claim(web, key)
    with web.store.control() as db:
        assert costs.settle(db, pending, None, 380) is None
    assert not observe.monitor(web.store)
    with browser(web.store, "webkit", 390, web=web) as b:
        p = b.resume_admin(admin)
        b.navigate("consumo")
        b.expect(p.locator("#totals")).to_contain_text("0,00618")
        b.expect(p.locator("#totals")).to_contain_text("0,00018")
        p.locator("#models [data-model]").click()
        b.expect(p.locator("#modal")).to_contain_text("0,22 s")
        b.capture("usage-record")
        p.locator("#modal [data-dismiss]").first.click()
        b.navigate("empresas")
        p.locator("#businesses .firm").click()
        p.locator('main a[href^="#incidentes/"]').click()
        b.expect(p.locator("#alerts")).to_contain_text("Conferir o custo")
        b.expect(p.locator("#alerts")).not_to_contain_text("Cópia de segurança")


def test_admin_second_page_on_first_open(web):
    with web.store.control() as db:
        db.execute("""INSERT INTO incidents(id,code,level) SELECT lpad(n::text,32,'0'),
               'lab.'||n,'critical' FROM generate_series(1,47) n""")
    with browser(web.store, web=web) as b:
        p = enter(web, b)
        b.navigate("incidentes")
        b.expect(p.locator("#alerts .item")).to_have_count(40)
        p.locator('[data-command="more"]').click()
        b.expect(p.locator("#alerts .item")).to_have_count(47)


def test_activation_rejects_new_price_in_other_tab(web):
    web.signup()
    with browser(web.store, web=web) as b:
        p = enter(web, b)
        b.navigate("planos")
        make_plan(p, "Jardim", "plano-base", "80")
        b.navigate("empresas")
        p.locator("#businesses .firm").click()
        p.locator('[data-command="activate"]').click()
        b.expect(p.locator("#modal select")).to_contain_text("80,00")
        # Same synthetic admin, two distinct views of the same approved catalogue.
        other = p.context.new_page()
        other.goto(b.origin)
        other.evaluate(
            "v=>sessionStorage.setItem('tribel.tab.v7',v)",
            p.evaluate("sessionStorage.getItem('tribel.tab.v7')"),
        )
        other.goto(b.origin + "/#planos")
        other.reload()
        other.locator(".contract [data-offer]").first.click(timeout=4000)
        other.locator('#modal [name="monthly"]').fill("200")
        submit(other)
        other.get_by_text("R$ 200,00", exact=True).wait_for(timeout=5000)
        other.close()
        p.locator("#modal input[type=checkbox]").check()
        p.locator("#modal [type=submit]").click()
        b.expect(p.locator("#modal .error")).to_contain_text("mud")
        with web.store.control() as db:
            assert db.execute("SELECT state FROM tenants").fetchone()["state"] == "trial"
            assert db.execute("SELECT count(*) n FROM invoices").fetchone()["n"] == 0


def test_admin_remembers_this_browser(web):
    with browser(web.store, "chromium", 1366, web=web) as b:
        p = b.page
        p.goto(b.origin)
        b.enter()
        p.locator("[data-admin]").click()
        p.locator("#modal input[name=key]").fill(web.settings.admin_key.get_secret_value())
        remember = p.locator("#modal input[name=remember]")
        assert not remember.is_checked()
        remember.check()
        submit(p)
        p.locator("#risks").wait_for()
        assert "tribel-admin" not in p.evaluate("document.cookie")
        p.locator("[data-account]").click()
        p.locator("[data-exit]").click()
        with web.store.control() as db:
            db.execute("DELETE FROM rate_windows")
        b.enter()
        p.locator("[data-admin]").click()
        p.locator("#risks").wait_for()
        p.locator("[data-account]").click()
        p.locator("[data-forget]").click()
        submit(p)
        assert not any(c["name"] == "__Host-tribel-admin" for c in p.context.cookies())
