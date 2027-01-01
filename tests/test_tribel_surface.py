"""Check origin, cache exclusions and actual installed browser behavior on loopback."""

import pytest

pytest.importorskip("psycopg")
from tribel_browser import browser, browser_only
from tribel_lab import isolated, platform_fixture, profile, staff, web_fixture  # noqa: F401

from rj_studio_ai.tribel import provision, surface

pytestmark = isolated


def test_closed_asset_list_cache_and_google_frame(web):
    get = web.client.get
    v, files, _ = surface.bundle()
    home = get("/")
    assert home.status_code == 200 and v in home.text
    assert "no-store" in home.headers["cache-control"]
    assert "accounts.google.com" not in home.headers["content-security-policy"]
    assert home.headers["x-frame-options"] == "DENY"
    frame = get("/entrar/google")
    assert frame.headers["x-frame-options"] == "SAMEORIGIN"
    assert "accounts.google.com" in frame.headers["content-security-policy"]
    assert frame.headers["cache-control"] == "no-store"
    manifest = get("/manifest.webmanifest").json()
    assert manifest["start_url"] == "/" and len(manifest["icons"]) == 2
    worker = get("/sw.js")
    assert worker.headers["cache-control"] == "no-store"
    assert "/api/" not in worker.text and "__ASSETS__" not in worker.text
    for path in files:
        obj = get(path)
        assert obj.status_code == 200 and "immutable" in obj.headers["cache-control"]
    for p in [
        "/assets/wrong/ui.js",
        f"/assets/{v}/config.json",
        "/assets/../key",
        f"/assets/{v}/%2e%2e/%2e%2e/config",
        "/index.html",
        "/sw.js?account=1",
    ]:
        assert get(p).status_code in (403, 404)
    assert not any("/api/" in f for f in files)


def test_etag_is_scoped_and_cannot_bypass_membership(web):
    key, owner = web.signup()

    def read(token, **extra):
        return web.client.get("/api/agenda", headers={"Authorization": "Bearer " + token, **extra})

    first = read(owner)
    cache = {"If-None-Match": first.headers["etag"]}
    assert read(owner, **cache).status_code == 304
    profile(web, owner)
    assert read(owner, **cache).status_code == 200
    grant = dict(email="agenda@solar.test", role="agenda")
    web.request("team", owner, grant)
    user = web.enter(web.login(grant["email"]), key)
    etag = read(user).headers["etag"]
    assert etag != read(owner).headers["etag"]
    web.request("team", owner, grant | dict(enabled=False, revision=1))
    assert read(user, **{"If-None-Match": etag}).status_code in (401, 403)


@browser_only
@pytest.mark.parametrize("engine,width", [("chromium", 1366), ("webkit", 390)])
def test_first_access_and_pwa(store, engine, width):
    with browser(store, engine, width) as b:
        p = b.page
        p.goto(b.origin)
        p.locator("#email").wait_for()
        b.capture("login")
        p.locator("[data-install]").click()
        b.expect(p.locator("#modal")).to_be_visible()
        p.locator("[data-dismiss]").click()
        b.enter("novo@tribel.test")
        p.locator(".segment").first.wait_for()
        assert p.locator(".segment").count() == 4
        p.locator("input[value=agencia]").check()
        p.locator("#create input[name=name]").fill("Estúdio Aurora")
        b.capture("register")
        p.get_by_role("button", name="Criar demonstração").click()
        p.get_by_text("Preparando", exact=False).first.wait_for()
        assert provision.provision_one(store)
        p.locator("#rail").wait_for()
        assert not p.locator('a[href="#agenda"]').count()
        p.locator(".hero").wait_for()
        b.capture("company")
        if engine == "chromium":
            p.evaluate("navigator.serviceWorker.ready")
            p.evaluate("""() => navigator.serviceWorker.controller ? true :
                 new Promise(done=>navigator.serviceWorker.addEventListener(
                     "controllerchange", ()=>done(true), {once:true}))""")
            urls = p.evaluate("""async()=> (await Promise.all((await caches.keys()).map(async key=>
                (await (await caches.open(key)).keys()).map(r=>new URL(r.url).pathname)))).flat()
                """)
            assert urls and all(x.startswith("/assets/") or x == "/offline" for x in urls)
            assert "novo@" not in p.evaluate("JSON.stringify(sessionStorage)")
            b.ctx.set_offline(True)
            p.reload()
            p.get_by_text("Estamos sem conexão.").wait_for()
            assert "Aurora" not in p.locator("body").inner_text()
            b.ctx.set_offline(False)
            p.locator("main a").click()
            p.locator("#rail").wait_for()
        menu = "[data-account]" if width > 759 else "[data-menu]"
        p.locator(menu).click()
        p.locator("#modal [data-exit]").click()
        p.locator("#email").wait_for()
        assert not p.evaluate("sessionStorage.getItem('tribel.tab.v7')")


@browser_only
@pytest.mark.parametrize("engine,width", [("chromium", 1366), ("webkit", 375)])
def test_calendar_access_revocation(web, engine, width):
    tenant, owner = web.signup()
    profile(web, owner)
    staff(web, owner)
    grant = dict(email="agenda@equipe.test", role="agenda")
    web.request("team", owner, grant)
    with browser(web.store, engine, width, web=web) as b:
        p = b.page
        p.goto(b.origin)
        b.enter(grant["email"])
        p.locator("#ag-new").wait_for()
        assert p.locator('#rail a[href="#clientes"],#ag-team,#ag-search').count() == 0
        b.capture("reception")
        web.request("team", owner, grant | dict(enabled=False, revision=1))
        p.evaluate('document.dispatchEvent(new Event("livia:retry"))')
        p.locator("#email").wait_for()
        assert not p.locator("#ag-new").count()


@browser_only
def test_membership_change_clears_existing_content_on_return(web):
    _, owner = web.signup()
    grant = dict(email="a@equipe.test", role="manager")
    web.request("team", owner, grant)
    with browser(web.store, web=web) as b:
        p = b.page
        p.goto(b.origin)
        b.enter(grant["email"])
        p.locator(".hero").wait_for()
        p.evaluate("""() => {
          Object.defineProperty(document, "hidden", {value:true,configurable:true});
          document.dispatchEvent(new Event("visibilitychange"));
        }""")
        b.expect(p.locator(".hero")).to_be_hidden()
        web.request("team", owner, grant | dict(enabled=False, revision=1))
        p.evaluate("""() => {
          delete document.hidden;
          document.dispatchEvent(new Event("visibilitychange"));
        }""")
        p.locator("#email").wait_for()
        assert not p.locator(".hero").count() and not p.evaluate(
            "sessionStorage.getItem('tribel.tab.v7')"
        )


def test_bootstrap_exposes_only_the_current_product(tmp_path):
    from uuid import uuid4

    from tribel_lab import Web, platform

    with platform(tmp_path, samples=False) as store:
        web = Web(store)
        identity = web.login("primeiro@aurora.test")
        data = web.request("account", identity)
        assert [v["code"] for v in data["verticals"]] == ["beleza"]
        web.request(
            "account/signup",
            identity,
            dict(operation=uuid4().hex, name="Estúdio Aurora", vertical="agencia"),
            422,
        )
        with store.control() as db:
            assert db.execute("SELECT count(*) n FROM tenants").fetchone()["n"] == 0


@browser_only
def test_one_enabled_vertical_does_not_require_an_extra_choice(tmp_path):
    from tribel_lab import platform

    with platform(tmp_path, samples=False) as store, browser(store, "webkit", 390) as b:
        b.page.goto(b.origin)
        b.enter("equipe@espaco.test")
        b.expect(b.page.locator('input[name="vertical"]')).to_be_checked()
        b.expect(b.page.locator('input[name="vertical"]')).to_have_value("beleza")
        b.page.locator('#create [name="name"]').fill("Espaço Primavera")
        b.capture("business-signup")
        b.page.locator("#create button[type=submit]").click()
        b.page.locator("[data-check]").wait_for()


@browser_only
def test_old_check_never_unlocks_a_new_visibility_session(web):
    _, owner = web.signup()
    grant = dict(email="colega@solar.test", role="manager")
    web.request("team", owner, grant)
    with browser(web.store, web=web) as b:
        p = b.page
        p.goto(b.origin)
        b.enter(grant["email"])
        p.locator(".hero").wait_for()
        # Delay the previous 200 and the next 403 independently. The cached
        # authorization must not uncover content for even one rendering cycle.
        p.evaluate("""() => {
            const real=window.fetch;
            window.calls=0;
            window.fetch=async(...args)=>{
                const result=await real(...args);
                if(args[0]==="/api/context"){
                    const pos=++window.calls;
                    document.body.setAttribute("data-called-"+pos,result.status);
                    await new Promise(resolve=>window['release'+pos]=resolve);
                }
                return result;
            };
            window.dispatchEvent(new Event('online'));
        }""")
        b.expect(p.locator("body")).to_have_attribute("data-called-1", "200")
        p.evaluate("""()=>{
           Object.defineProperty(document,'hidden',{configurable:true,value:true});
           document.dispatchEvent(new Event("visibilitychange"));
        }""")
        web.request("team", owner, grant | dict(revision=1, enabled=False))
        p.evaluate("""()=>{
           delete document.hidden;
           document.dispatchEvent(new Event("visibilitychange"));
           window.release1();
        }""")
        b.expect(p.locator("body")).to_have_attribute("data-called-2", "403")
        b.expect(p.locator(".hero")).to_be_hidden()
        p.evaluate("window.release2()")
        p.locator("#email").wait_for()


@browser_only
def test_identity_picker_is_rechecked_on_return(web):
    from tribel_lab import ADMIN

    _, owner = web.signup()
    grant = dict(email=ADMIN, role="manager")
    web.request("team", owner, grant)
    with browser(web.store, web=web) as b:
        p = b.page
        p.goto(b.origin)
        b.enter(ADMIN)
        p.locator("[data-enter]").wait_for()
        p.evaluate("""() => {
          Object.defineProperty(document,"hidden",{value:true,configurable:true});
          document.dispatchEvent(new Event("visibilitychange"));
        }""")
        b.expect(p.locator("[data-enter]")).to_be_hidden()
        web.request("team", owner, grant | dict(revision=1, enabled=False))
        p.evaluate("""() => {
          delete document.hidden;
          document.dispatchEvent(new Event("visibilitychange"));
        }""")
        b.expect(p.locator("[data-enter]")).to_have_count(0)
        p.locator("[data-admin]").wait_for()
        assert "Solar" not in p.locator("body").inner_text()


def test_signup_form_tracks_disabled_sandbox_plan(web):
    token = web.login("outro@solar.test")
    assert web.request("account", token)["verticals"]
    with web.store.control() as db:
        db.execute("UPDATE plans SET enabled=false WHERE code='sandbox'")
    assert not web.request("account", token)["verticals"]
