"""One uninterrupted salon journey. Browser, real local worker, simulated external effects."""

import os
import secrets
from time import monotonic

import pytest

pytest.importorskip("psycopg")
from tribel_browser import browser, browser_only
from tribel_lab import Line, Model, authority, isolated, offer, permit, platform, subscribe

from rj_studio_ai.tribel import activation, dispatch, observe, scheduler
from rj_studio_ai.tribel import authority as ledger

pytestmark = [
    isolated,
    browser_only,
    pytest.mark.skipif(os.getenv("LIVIA_WORKER_TEST") != "1", reason="local workerd"),
]
FRONT = "recepcao@primavera.test"


def configure(b):
    p = b.page
    p.locator('.hero a[href="#assistente"]').click()
    b.expect(p.locator("#assistant [name=assistant]")).to_have_value("Lívia")
    for name, value in dict(
        assistant="Elisa",
        summary="Cortes e cuidados para cabelos naturais.",
        address="Rua das Flores, 15",
        hours="Todos os dias, das 8h às 19h.",
        expressions="Que bom te receber!",
        rules="Confirmar antes de agendar.",
        fallback="Consultar a equipe da recepção.",
    ).items():
        p.locator(f'#assistant [name="{name}"]').fill(value)
    p.locator("#assistant [name=autonomy]").select_option("confirm")
    p.locator("#assistant [name=tone]").select_option("elegante")
    p.evaluate("window.scrollTo(0,0)")
    b.capture("first-identity")
    p.locator("#assistant button[type=submit]").click()
    b.expect(p.locator(".hero h1")).to_contain_text("Elisa")
    p.locator('.hero a[href="#servicos"]').click()
    p.locator("[data-add]").click()
    for name, value in dict(name="Corte", minutes="45", value="95,00", category="Cabelo").items():
        p.locator(f'#modal [name="{name}"]').fill(value)
    p.locator("#modal [type=submit]").click()
    b.expect(p.locator("#services")).to_contain_text("95,00")
    b.capture("first-menu")
    b.navigate("agenda")
    p.locator("#ag-team").click()
    p.locator('[data-at="new"]').click()
    b.expect(p.locator("#at-edit")).to_contain_text("Todos os dias, das 8h às 19h.")
    p.locator("#at-edit [name=person]").fill("Laura")
    p.locator("#at-edit [name=specialty]").fill("Cabeleireira")
    p.locator('#at-edit input[name=weekday][value="7"]').check()
    p.locator("#at-edit [name=enabled]").check()
    p.locator('button[form="at-edit"]').click()
    b.expect(p.locator("#ag-filter")).to_contain_text("Laura")
    b.navigate("equipe")
    p.locator("[data-add]").click()
    p.locator("#modal [name=email]").fill(FRONT)
    b.expect(p.locator("#modal [name=role]")).to_have_value("agenda")
    p.locator("#modal [type=checkbox]").check()
    p.locator("#modal button[type=submit]").click()
    p.get_by_text(FRONT).wait_for()
    b.navigate("inicio")
    p.locator('.hero a[href="#ensaio"]').click()
    p.locator("#scenario button").click()
    p.locator("#review").wait_for()
    b.expect(p.locator("#transcript")).to_contain_text("Corte")
    b.expect(p.locator("#transcript")).to_contain_text("Elisa")
    b.expect(p.locator("#transcript")).to_contain_text("equipe assume")
    b.capture("first-simulation")
    p.locator("#review input").check()
    p.locator("#review button").click()
    p.locator(".routine").wait_for()


def connect(b, line, key, runner, service):
    p = b.page
    b.navigate("whatsapp")
    p.locator("[data-register]").click()
    cfg = line.keys[key] = dict(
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
    line.lines[key] = dict(url=p.locator("[name=url]").input_value())
    assert cfg["api"] not in p.content() and cfg["secret"] not in p.content()
    assert not p.locator("[data-control=request]").count()
    line.emit(key, text=challenge, peer=cfg["verifier"])
    p.locator("[data-check-state]").click()
    p.get_by_text("Número verificado", exact=True).wait_for()
    assert challenge not in p.content() and not line.sent
    p.locator("[data-control=request]").click()
    p.locator("#modal [type=submit]").click()
    p.get_by_text("Aguardando autorização", exact=True).wait_for()
    assert not line.sent
    cancel = p.locator("[data-control=pause]")
    b.expect(cancel).to_have_text("Cancelar solicitação")
    b.capture("first-authority")
    pending = activation.request_packet(
        line.store, key, expires_ms=activation.now_ms() + 60000, cap=50000, calls=20, sends=10
    )
    cancel.click()
    b.expect(p.locator("#modal")).to_contain_text("O número continua conectado")
    p.locator("#modal [type=submit]").click()
    p.get_by_text("Em pausa", exact=True).wait_for()
    assert runner.flush_revocations() == 1
    with pytest.raises(ledger.Denied):
        activation.authorize(
            service.operator, pending, revision=service.operator.command(key, "status")["revision"]
        )
    assert not line.sent
    p.locator("[data-control=request]").click()
    p.locator("#modal [type=submit]").click()
    p.get_by_text("Aguardando autorização", exact=True).wait_for()


def wait_for(pool, key, expected):
    until = monotonic() + 15
    while monotonic() < until:
        for company, output in pool.step().items():
            assert company == key
            if output == "idle" and expected != "idle":
                continue
            assert output == expected
            return
        pool.wait()
    pytest.fail("No expected scheduler result")


def schedule(b, line, key, worker, service):
    p = b.page
    model = Model()
    with scheduler.Scheduler(
        dispatch.Dispatcher(worker, fixture=model.transport), workers=2
    ) as pool:
        permit(line, key, service)
        wait_for(pool, key, "activated")
        p.locator("[data-refresh]").click()
        p.get_by_text("Atendimento ativo", exact=True).wait_for()
        b.expect(p.locator("[data-control=pause]")).to_have_text("Pausar atendimento")
        assert not line.sent
        with line.store.company(key) as db:
            tomorrow = db.execute(
                "SELECT (now() AT TIME ZONE zone)::date+1 FROM agenda_control"
            ).fetchone()[0]
        model.plan(
            "book",
            items=[dict(staff="p1", service="s1", start=540)],
            day=tomorrow.isoformat(),
            name="Lua Monte",
        )
        offer_text = (
            f"Lua, posso reservar o corte de R$ 95 com a Laura para {tomorrow:%d/%m} às 9h?"
        )
        model.write(offer_text)
        line.emit(key, "Meu nome é Lua Monte. Tem corte amanhã às 9h com a Laura?", wamid="first")
        wait_for(pool, key, "accepted")
        assert len(line.sent) == 1 and line.sent[0]["text"]["body"] == offer_text
        with line.store.company(key) as db:
            assert not db.execute("SELECT 1 FROM agenda_records WHERE kind='visits'").fetchone()
        line.emit(key, kind="message.updated", identity=line.last, changes={"status": "delivered"})
        reply = f"Combinado, Lua! Seu corte com a Laura ficou para {tomorrow:%d/%m} às 9h."
        model.write(reply)
        for _ in range(2):
            line.emit(
                key, "Sim", wamid="confirmation", identity="confirmation", event="confirmation"
            )
        wait_for(pool, key, "accepted")
        assert not model.actions and len(line.sent) == 2 and line.sent[-1]["text"]["body"] == reply
        line.emit(key, kind="message.updated", identity=line.last, changes={"status": "read"})
        b.navigate("conversas")
        p.locator("#threads .thread-item").click()
        b.expect(p.locator("#entries")).to_contain_text(reply)
        b.expect(p.locator("#entries")).to_contain_text("Lida")
        b.expect(p.locator("#entries")).to_contain_text(offer_text)
        b.capture("first-confirmation")
        p.locator('[data-command="take"]').click()
        p.locator("#modal [type=submit]").click()
        p.locator('[data-command="resume"]').wait_for()
        calls = len(model.seen)
        assert calls == 5
        question = "Posso pegar aquele produto na hora do corte?"
        line.emit(key, question, wamid="pickup")
        p.locator('[data-command="refresh"]').click()
        b.expect(p.locator("#entries")).to_contain_text(question)
        b.expect(p.locator("main")).to_contain_text("Com a equipe")
        b.capture("first-human")
        # Force the normal safety sweep and join it. An empty step may only
        # mean that a new task has just been scheduled.
        with line.store.control() as db:
            db.execute("UPDATE channels SET last_scan=NULL WHERE tenant=%s", (key,))
        wait_for(pool, key, "idle")
        b.navigate("agenda")
        p.locator("#ag-next").click()
        b.expect(p.locator("#ag-daylist")).to_have_text("1 visita")
        b.capture("first-result")
        b.navigate("relatorios")
        info = p.locator(".response-classes")
        info.locator("summary").click()
        b.expect(info.locator(".response-kind h3")).to_have_text(
            ["Agenda e pedidos", "Decisão sobre a proposta"]
        )
        b.expect(info.locator("progress")).to_have_count(2)
        info.evaluate("el => el.scrollIntoView({block:'center'})")
        b.capture("first-types")
        info.locator("summary").click()
        p.locator(".response-timing summary").click()
        b.expect(p.locator(".response-timing")).to_contain_text("2 respostas com todas as etapas")
        b.expect(p.locator(".response-timing")).to_contain_text("Chamadas de IA")
        p.locator(".response-timing").evaluate("el => el.scrollIntoView({block:'center'})")
        b.capture("first-latency")
        with line.store.company(key) as db:
            assert db.execute(
                "SELECT count(*) FROM agenda_records WHERE kind='visits'"
            ).fetchone() == (1,)
            assert db.execute(
                "SELECT count(*) FROM whatsapp_attempts WHERE settled_at IS NOT NULL"
            ).fetchone() == (7,)
        assert service.runtime.command(key, "status")["committed"] == 900
    assert len(line.sent) == 2 and len(model.seen) == calls
    with line.store.company(key) as db:
        assert db.execute(
            "SELECT state, job FROM whatsapp_entries WHERE actor='peer' AND body=%s",
            (question,),
        ).fetchall() == [("held", None)]


@pytest.mark.parametrize("engine,width", [("chromium", 1366), ("webkit", 390)])
def test_owner_to_real_calendar_in_a_single_fictional_business(tmp_path, engine, width):
    with platform(tmp_path, samples=False) as store:
        line = Line(store)
        with line.web.client, line.hooks, browser(store, engine, width, web=line.web) as b:
            b.create("beleza", "Espaço Primavera", registration="first-join")
            b.capture("first-business")
            with store.control(snapshot=True) as db:
                key = db.execute("SELECT id FROM tenants").fetchone()["id"]
            admin = line.web.admin()
            line.web.request("tribel/plan", admin, offer(cap_microbrl=100000))
            subscribe(line.web, admin, key)
            b.page.reload()
            b.page.locator(".hero, .routine").wait_for()
            configure(b)
            with (
                authority(store.instance) as service,
                activation.Run(store, service.runtime, client=line.client) as run,
            ):
                connect(b, line, key, run, service)
                schedule(b, line, key, run, service)
                assert observe.scan_business(store, key)
                data = line.web.request("tribel", admin)
                assert data["usage"][0]["settled_microbrl"] == 900
                aggregate = data["statistics"][0]["service"]
                assert aggregate["accepted"] == 2
                assert set(aggregate["by_class"]) == {"request", "decision"}
                assert "Lua Monte" not in str(data) and "Combinado, Lua" not in str(data)
                assert "aquele produto" not in str(data)
        with browser(store, engine, width, web=line.web) as b:
            p = b.resume_admin(admin)
            b.navigate("empresas")
            p.locator("#businesses .firm").click()
            info = p.locator(".response-classes")
            info.locator("summary").click()
            b.expect(info.locator(".response-kind h3")).to_have_text(
                ["Agenda e pedidos", "Decisão sobre a proposta"]
            )
            b.expect(info.locator("progress")).to_have_count(2)
            b.expect(p.locator("main")).not_to_contain_text("Lua Monte")
            info.evaluate("el => el.scrollIntoView({block:'center'})")
            b.capture("first-admin-types")
        with browser(store, engine, width, web=line.web) as b:
            p = b.page
            p.goto(b.origin)
            b.enter(FRONT)
            p.locator("#ag-next").click()
            b.expect(p.locator("#ag-daylist")).to_have_text("1 visita")
            assert not p.locator(
                '#rail a[href="#clientes"],#ag-team,#ag-search,a[href="#conversas"]'
            ).count()
            b.expect(p.locator("main")).to_contain_text("Lua Monte")
            b.capture("first-reception")
