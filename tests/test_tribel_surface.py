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
        b.expect(p.locator("#auth .primary")).to_have_css("background-color", "rgb(7, 82, 63)")
        b.expect(p.locator(".livia-sign")).to_have_css("background-color", "rgb(7, 82, 63)")
        b.capture("login")
        p.locator("[data-install]").click()
        b.expect(p.locator("#modal")).to_be_visible()
        p.locator("[data-dismiss]").click()
        b.enter("novo@tribel.test")
        p.locator(".segment").first.wait_for()
        assert p.locator(".segment").count() == 4
        p.locator("input[value=agencia]").check()
        p.locator("#create input[name=name]").fill("Estúdio Aurora")
        b.expect(p.locator("#create button[type=submit]")).to_have_css(
            "background-color", "rgb(7, 82, 63)"
        )
        b.capture("register")
        p.get_by_role("button", name="Criar demonstração").click()
        p.get_by_text("Preparando", exact=False).first.wait_for()
        assert provision.provision_one(store)
        p.locator("#rail").wait_for()
        assert not p.locator('a[href="#agenda"]').count()
        p.locator(".hero, .routine").wait_for()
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
        p.locator(".hero, .routine").wait_for()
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
        p.locator(".hero, .routine").wait_for()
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


def test_etag_rechecks_agenda_grant_contact_revision_and_role_without_rebuilding(web, monkeypatch):
    from uuid import uuid4

    from tribel_lab import visit

    from rj_studio_ai.livia_pg import agenda

    key, owner = web.signup()
    profile(web, owner)
    pro = staff(web, owner)
    email = "agenda@solar.test"
    web.request("team", owner, dict(email=email, role="agenda"))
    reception = web.enter(web.login(email), key)
    original = agenda.snapshot
    seen = []

    def build(*args, **kw):
        seen.append(True)
        return original(*args, **kw)

    def read(user, tag=None, *, clock=True, expected=200):
        headers = {"Authorization": "Bearer " + user}
        if tag:
            headers["If-None-Match"] = tag
        if clock:
            headers["X-Tribel-Clock"] = "header"
        reply = web.client.get("/api/agenda", headers=headers)
        assert reply.status_code == expected
        assert "no-store" in reply.headers["cache-control"]
        if clock:
            assert 0 <= int(reply.headers["X-Tribel-Minute"]) < 1440
        if expected == 304:
            assert reply.headers["etag"] == tag and not reply.content
        else:
            assert ("now" in reply.json()) is not clock
        return reply

    monkeypatch.setattr(agenda, "snapshot", build)
    tag = read(owner).headers["etag"]
    read(owner, tag, expected=304)
    assert len(seen) == 1
    before = read(reception, tag)
    assert before.headers["etag"] != tag and before.json()["scheduleOnly"]
    read(reception, before.headers["etag"], expected=304)
    assert len(seen) == 2
    assert read(owner, tag, clock=False).headers["etag"] != tag
    result = web.request("agenda", owner, visit(owner, web, pro))
    refresh = read(owner, tag)
    assert refresh.headers["etag"] != tag and refresh.json()["visits"]
    current = refresh.headers["etag"]
    contact = result["customers"][0]
    web.request(
        "crm",
        owner,
        dict(
            op="profile",
            key=uuid4().hex,
            id=contact["id"],
            version=contact["version"],
            name="Outro Nome",
        ),
    )
    updated = read(owner, current)
    assert (
        updated.headers["etag"] != current
        and updated.json()["customers"][0]["name"] == "Outro Nome"
    )
    now = read(reception, before.headers["etag"])
    assert now.json()["visits"] and now.json()["customers"][0]["phone"].startswith("••••")
    # A legacy grant can be narrower than the generic V7 role. Its own
    # change must invalidate the validator even if the business revision did not move.
    from rj_studio_ai.livia_pg import cluster

    name, _ = cluster.credentials(*web.store.location(key))
    with cluster.owner(name) as db:
        db.execute("INSERT INTO inherited_calendar(actor) VALUES(%s)", (email,))
        db.execute(
            """INSERT INTO agenda_records(kind,id,body)
            VALUES('grants',%s,'{"rights":[]}')""",
            (email,),
        )
    restricted = read(reception, now.headers["etag"])
    assert not restricted.json()["visits"] and not restricted.json()["staff"]
    with cluster.owner(name) as db:
        db.execute(
            """UPDATE agenda_records SET body=jsonb_build_object(
                 'reception',true,'rights',jsonb_build_array(
                 jsonb_build_object('staff',%s::text,'read',true,'write',false)))
                 WHERE kind='grants' AND id=%s""",
            (pro, email),
        )
    restored = read(reception, restricted.headers["etag"])
    assert restored.json()["staff"] and restored.json()["scheduleOnly"]
    assert not restored.json()["reception"] and not restored.json()["staff"][0]["write"]


def test_etag_clock_change_does_not_reload_schedule_but_midnight_does(web, monkeypatch):
    from datetime import datetime

    from rj_studio_ai.livia_pg import agenda
    from rj_studio_ai.tribel import workspace

    _, user = web.signup()
    profile(web, user)
    headers = {"Authorization": "Bearer " + user, "X-Tribel-Clock": "header"}

    class Clock(datetime):
        minute_now = 58
        tomorrow = False

        @classmethod
        def now(cls, zone=None):
            return cls(
                2027,
                1,
                3 if cls.tomorrow else 2,
                0 if cls.tomorrow else 23,
                cls.minute_now,
                tzinfo=zone,
            )

    monkeypatch.setattr(agenda, "datetime", Clock)
    monkeypatch.setattr(workspace, "datetime", Clock)
    get = web.client.get
    initial = get("/api/agenda", headers=headers)
    assert initial.status_code == 200 and initial.headers["X-Tribel-Minute"] == "1438"
    headers["If-None-Match"] = initial.headers["etag"]
    Clock.minute_now = 59
    next_minute = get("/api/agenda", headers=headers)
    assert next_minute.status_code == 304 and next_minute.headers["X-Tribel-Minute"] == "1439"
    Clock.minute_now = 0
    Clock.tomorrow = True
    midnight = get("/api/agenda", headers=headers)
    assert midnight.status_code == 200 and midnight.headers["X-Tribel-Minute"] == "0"
    assert midnight.headers["etag"] != initial.headers["etag"]
    assert midnight.json()["today"] == "2027-01-03"


@browser_only
@pytest.mark.parametrize("engine,width", [("chromium", 1366), ("webkit", 390)])
def test_agenda_poll_moves_clock_then_renders_new_visit(web, engine, width, monkeypatch):
    from datetime import datetime

    from tribel_lab import visit

    from rj_studio_ai.livia_pg import agenda
    from rj_studio_ai.tribel import workspace

    _, owner = web.signup()
    profile(web, owner)
    pro = staff(web, owner)
    team = "grade@teste.test"
    web.request("team", owner, dict(email=team, role="agenda"))

    class Clock(datetime):
        tick = 5

        @classmethod
        def now(cls, zone=None):
            today = super().now(zone)
            return today.replace(hour=11, minute=cls.tick, second=0, microsecond=0)

    monkeypatch.setattr(agenda, "datetime", Clock)
    monkeypatch.setattr(workspace, "datetime", Clock)
    observed = []
    original = workspace.calendar_response

    advance = False

    def spy(req, *args, **kwargs):
        if advance and req.headers.get("if-none-match"):
            Clock.tick = 6
        result = original(req, *args, **kwargs)
        if req.headers.get("x-tribel-clock") == "header":
            observed.append((result.status_code, bool(req.headers.get("if-none-match"))))
        return result

    monkeypatch.setattr(workspace, "calendar_response", spy)
    with browser(web.store, engine, width, web=web) as b:
        p = b.page
        p.goto(b.origin)
        b.enter(team)
        b.expect(p.locator(".ag-clock")).to_have_text("11:05", timeout=9000)
        advance = True
        b.expect(p.locator(".ag-clock")).to_have_text("11:06", timeout=9000)
        assert (304, True) in observed, observed
        form = visit(owner, web, pro, at=840)
        form.update(day=web.request("agenda", owner)["today"])
        web.request("agenda", owner, form)
        p.locator("[data-visit]").first.wait_for(timeout=11000)
        assert (200, True) in observed
        assert (200, False) in observed


@browser_only
@pytest.mark.parametrize("engine,width", [("chromium", 1366), ("webkit", 390)])
def test_previous_calendar_reader_cannot_release_a_newer_get(web, engine, width):
    from tribel_lab import visit

    _, owner = web.signup()
    profile(web, owner)
    pro = staff(web, owner)
    who = "manager@solar.test"
    web.request("team", owner, dict(email=who, role="manager"))
    with browser(web.store, engine, width, web=web) as b:
        p = b.page
        p.goto(b.origin)
        b.enter(who)
        p.locator(".hero, .routine").wait_for()
        # Delay two completed GETs in two successive displays. Finishing A
        # must neither paint nor release B's in-flight guard.
        p.evaluate("""() => {
            const real = window.fetch;
            window.countReads = 0;
            window.fetch = async (...args) => {
                if(args[0] !== "/api/agenda" || args[1]?.method === "POST")
                    return real(...args);
                const i = ++window.countReads;
                const result = await real(...args);
                if(i <= 2) {
                    await result.clone().arrayBuffer();
                    document.body.setAttribute("data-got-"+i, result.status);
                    await new Promise(ok => window["finishRead"+i] = ok);
                }
                return result;
            };
        }""")
        b.navigate("agenda")
        b.expect(p.locator("body")).to_have_attribute("data-got-1", "200")
        b.navigate("inicio")
        p.locator(".hero, .routine").wait_for()
        b.navigate("agenda")
        b.expect(p.locator("body")).to_have_attribute("data-got-2", "200")
        # Tomorrow remains valid regardless of the wall time during this test.
        form = visit(owner, web, pro, at=840)
        web.request("agenda", owner, form)
        total = p.evaluate("""async () => {
           window.finishRead1();
           await new Promise(ok => requestAnimationFrame(() => requestAnimationFrame(ok)));
           document.dispatchEvent(new Event('livia:retry'));
           return window.countReads;
        }""")
        assert total == 2
        assert p.locator("#ag-new").count() == 0
        p.evaluate("window.finishRead2()")
        p.locator("#ag-new").wait_for()
        p.locator("#ag-next").click()
        p.evaluate("document.dispatchEvent(new Event('livia:retry'))")
        p.locator("[data-visit]").first.wait_for()
        b.expect(p.locator("#ag-daylist")).to_have_text("1 visita")
        assert p.evaluate("window.countReads") >= 3


@browser_only
@pytest.mark.parametrize("engine,width", [("chromium", 1366), ("webkit", 390)])
def test_find_page_and_guide_during_setup(web, engine, width):
    with browser(web.store, engine, width, web=web) as b:
        b.create("beleza")
        p = b.page
        if width > 759:
            p.locator("[data-collapse]").click()
            b.expect(p.locator("body")).to_have_class("work compact-rail")
            p.keyboard.press("Control+k")
        else:
            p.locator("[data-menu]").click()
        search = p.locator('#modal [type="search"]')
        search.fill("preco")
        search.press("ArrowDown")
        b.expect(p.locator('#modal a[href="#servicos"]')).to_be_focused()
        p.keyboard.press("ArrowUp")
        b.expect(search).to_be_focused()
        if width <= 759:
            search.press("Escape")
            p.locator('.mobile-nav [href="#agenda"]').click()
        else:
            search.fill("horario")
            b.expect(p.locator("#modal a:visible")).to_have_count(1)
            search.press("Enter")
        p.locator("[data-start-guide]").click()
        b.expect(p.locator(".checklist")).to_contain_text("Primeiros passos")
        b.navigate("clientes")
        p.locator('[data-command="new"]').click()
        phone = p.locator('#modal input[name="phone"]')
        phone.press_sequentially("11000000000")
        b.expect(phone).to_have_value("(11) 00000-0000")
        phone.press("Backspace")
        b.expect(phone).to_have_value("(11) 0000-0000")
        phone.evaluate("el => el.setSelectionRange(3, 3)")
        phone.press("Delete")
        phone.press("Delete")
        b.expect(phone).to_have_value("(11) 0000-000")
        phone.fill("1")
        phone.press("Backspace")
        b.expect(phone).to_have_value("")
        phone.fill("+55 (55) 00000-0000")
        b.expect(phone).to_have_value("+55 (55) 00000-0000")
        phone.fill("+1 202 555 0100")
        b.expect(phone).to_have_value("+1 202 555 0100")
        phone.fill("11000000000")
        b.capture("contact-create")
        phone.fill("+1 202 555 0100")
        p.locator('#modal input[name="name"]').fill("Contato Exemplo")
        p.locator("#modal [type=submit]").click()
        p.get_by_role("heading", name="Contato Exemplo").wait_for()
        p.locator('[data-command="edit"]').click()
        b.expect(phone).to_have_value("+1 202 555 0100")


@browser_only
@pytest.mark.parametrize("engine,width", [("chromium", 1366), ("webkit", 390)])
def test_report_date_opens_the_selected_day(web, engine, width):
    _, owner = web.signup()
    profile(web, owner)
    staff(web, owner)
    email = "gestao@solar.test"
    web.request("team", owner, dict(email=email, role="manager"))
    with browser(web.store, engine, width, web=web) as b:
        p = b.page
        p.goto(b.origin)
        b.enter(email)
        p.locator(".hero, .routine").wait_for()
        b.navigate("relatorios")
        info = web.request("reports", owner)
        day = "15" if info["today"][-2:] != "15" else "16"
        selected = info["month"][:8] + day
        button = p.locator(f'.month-days a[href="#agenda/dia/{selected}"]')
        button.wait_for()
        b.capture("month-report")
        button.click()
        if width > 759:
            b.expect(p.locator("#ag-date")).to_contain_text(day + " de")
        else:
            b.expect(p.locator(".ag-weekstrip [aria-pressed=true]")).to_have_attribute(
                "data-date", selected
            )
        b.expect(p.locator(".ag-grid")).to_be_visible()
        assert p.url.endswith("#agenda")


@browser_only
@pytest.mark.parametrize("engine,width", [("chromium", 1366), ("webkit", 390)])
def test_daily_home(web, engine, width):
    from uuid import uuid4

    from tribel_lab import check_business, visit

    _, owner = web.signup()
    profile(web, owner)
    pro = staff(web, owner)
    data = web.request("agenda", owner, visit(owner, web, pro))
    check_business(web, owner)
    email = "gerente@solar.test"
    web.request("team", owner, dict(email=email, role="manager"))
    for urgent in [False, True]:
        web.request(
            "tasks",
            owner,
            dict(
                op="create",
                key=uuid4().hex,
                customer=data["customers"][0]["id"],
                reason="Revisar orçamento" if urgent else "Conferir horário",
                urgent=urgent,
                due=data["today"],
            ),
        )
    tasks = web.request("tasks/today", owner)
    assert len(tasks["items"]) == 1 and tasks["items"][0]["urgent"]
    assert tasks["items"][0]["extra"] == 1 and "phone" not in str(tasks)
    assert web.request("agenda/day", owner)["visits"] == []
    assert web.request("channel/state", owner) == dict(state="empty")
    with browser(web.store, engine, width, web=web) as b:
        p = b.page
        p.goto(b.origin)
        b.enter(email)
        p.locator(".routine").wait_for()
        tabs = p.locator(".mobile-nav a span" if width < 760 else ".nav-list a span")
        b.expect(tabs).to_have_text(["Início", "Agenda", "Conversas", "Pendências", "Clientes"])
        assert all(label.is_visible() for label in tabs.all())
        p.locator('.routine [href^="#pendencias/tarefa-"]').click()
        b.expect(p.locator("#modal")).to_contain_text("Revisar orçamento")
        p.keyboard.press("Escape")
        b.navigate("agenda")
        p.locator(".ag-grid").wait_for()
        if width > 759:
            day = p.locator(".lv-days button[aria-pressed=false]:not(.outside)").first
            target = day.get_attribute("data-date")
            day.click()
            b.expect(p.locator(".lv-days button[aria-pressed=true]")).to_have_attribute(
                "data-date", target
            )
        b.navigate("clientes")
        p.locator('main a[href="#funil"]').first.click()
        p.locator(".board").wait_for()
