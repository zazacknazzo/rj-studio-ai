"""The workspace binds existing salon operations to the selected membership."""

import os
from uuid import uuid4

import pytest

pytest.importorskip("psycopg")
from tribel_browser import browser, browser_only
from tribel_lab import isolated, line_fixture, profile, staff, visit, web_fixture  # noqa: F401

pytestmark = [isolated, browser_only]


def salon(web):
    _, owner = web.signup(name="Espaço Primavera")
    profile(web, owner)
    professional = staff(web, owner)
    email = "atendimento@primavera.test"
    web.request("team", owner, dict(email=email, role="manager"))
    return owner, professional, email


def enter(b, email):
    p = b.page
    p.goto(b.origin)
    b.enter(email)
    p.locator(".hero, .routine").wait_for()
    return p


def fill(p, values):
    for key, v in values.items():
        p.locator(f'#modal [name="{key}"]').fill(v)


def save(p):
    p.locator("#modal [type=submit]").click()
    p.locator("#modal").wait_for(state="hidden")


@pytest.mark.parametrize("engine,width", [("chromium", 1366), ("webkit", 390)])
def test_contact_custom_field_pipeline_and_duplicate_check(web, engine, width):
    owner, _, email = salon(web)
    with browser(web.store, engine, width, web=web) as b:
        p = enter(b, email)
        b.navigate("clientes")
        p.locator('[data-command="fields"]').click()
        fill(p, dict(name="Cor preferida", purpose="Referência interna da equipe"))
        save(p)
        p.locator('[data-command="new"]').click()
        fill(p, dict(name="Marina Exemplo", phone="11000000000", preferences="Segundas"))
        save(p)
        p.get_by_role("heading", name="Marina Exemplo").wait_for()
        p.locator('[data-command="edit"]').click()
        fill(p, dict(note="Observação de uso interno.", summary="Corte e cuidado."))
        p.locator('#modal input[name^="custom-"]').fill("Castanho")
        save(p)
        p.get_by_text("Castanho").wait_for()
        p.locator('[data-command="lead"]').click()
        p.locator("#modal [name=service]").select_option("av1")
        p.locator("#modal [name=stage]").select_option("requested")
        fill(
            p,
            dict(
                amount="130,40",
                action="Retornar sobre orçamento",
                due=web.request("crm", owner)["today"],
            ),
        )
        save(p)
        p.get_by_text("Retornar sobre orçamento", exact=False).wait_for()
        b.capture("contact")
        b.navigate("funil")
        b.expect(p.locator(".lead-card")).to_contain_text("130,40")
        p.locator(".searchbar select").select_option("c2")
        b.capture("opportunities")
        p.locator(".lead-card [data-edit]").click()
        p.locator("#modal [name=stage]").select_option("quoted")
        save(p)
        p.locator(".lead-card").get_by_text("Orçamento", exact=True).wait_for()
        b.navigate("clientes")
        p.locator('[data-command="new"]').click()
        fill(p, dict(name="Outra Pessoa", phone="(11) 00000-0000"))
        p.get_by_text("Telefone já cadastrado").wait_for()
        p.locator("#modal .ag-link").click()
        p.get_by_role("heading", name="Marina Exemplo").wait_for()
        state = web.request("crm", owner)
        assert (
            len(state["customers"]) == 1 and state["customers"][0]["leads"][0]["stage"] == "quoted"
        )
        assert state["customers"][0]["values"] == {state["fields"][0]["id"]: "Castanho"}
        assert state["fields"][0]["visibility"] == "internal"
        assert web.request("agenda", owner)["customers"][0]["name"] == "Marina Exemplo"


def test_refresh_after_conflict_and_no_cross_company_results(web):
    owner, person, email = salon(web)
    web.request("agenda", owner, visit(owner, web, person))
    _, second = web.signup(email="responsavel@outra.test", name="Outra Empresa")
    web.request(
        "contacts",
        second,
        dict(op="customer", key=uuid4().hex, name="Outro negócio", phone="11000000000"),
    )
    with browser(web.store, web=web) as b:
        p = enter(b, email)
        b.navigate("clientes")
        p.locator(".search-field input").fill("11000000000")
        p.locator("#customers .item").click()
        assert "Outro negócio" not in p.locator("main").inner_text()
        p.locator('[data-command="edit"]').click()
        row = web.request("crm", owner)["customers"][0]
        web.request(
            "crm",
            owner,
            dict(
                op="profile",
                key=uuid4().hex,
                id=row["id"],
                version=row["version"],
                note="Nova anotação",
            ),
        )
        fill(p, dict(note="Conteúdo obsoleto"))
        p.locator("#modal [type=submit]").click()
        p.locator("#modal .error:not(:empty)").wait_for()
        assert web.request("crm", owner)["customers"][0]["note"] == "Nova anotação"
        p.reload()
        p.get_by_text("Nova anotação", exact=True).wait_for()
        b.expect(p.locator("main a[href^='#agenda/visita/']")).to_be_visible()
        b.expect(p.locator("a[href^='#agenda/marcar/']")).to_be_visible()
        p.locator("a[href^='#agenda/marcar/']").click()
        p.locator(".ag-dialog[open]").wait_for()


@pytest.mark.parametrize("engine,width", [("chromium", 1366), ("webkit", 375)])
def test_assign_a_task_and_close_it_without_sending(web, engine, width):
    from datetime import date, timedelta

    owner, person, email = salon(web)
    web.request("agenda", owner, visit(owner, web, person))
    with browser(web.store, engine, width, web=web) as b:
        p = enter(b, email)
        b.navigate("pendencias")
        p.locator('[data-command="create"]').click()
        p.locator("#picker .item").first.click()
        fill(p, dict(reason="Confirmar disponibilidade da sala"))
        p.locator("#modal [name=urgent]").check()
        save(p)
        item = p.locator("#queue [data-task]").filter(has_text="Confirmar disponibilidade")
        item.wait_for()
        p.locator(".searchbar [name=status]").select_option("urgent")
        item.click()
        p.locator('#modal [data-command="assign"]').click()
        p.locator("#modal [name=owner]").select_option(email)
        save(p)
        b.expect(item).to_contain_text(email)
        p.locator(".searchbar [name=who]").select_option("mine")
        b.capture("queue")
        item.click()
        p.locator('#modal [data-command="later"]').click()
        today = date.fromisoformat(web.request("tasks", owner)["today"])
        due = (today + timedelta(days=2)).isoformat()
        fill(p, dict(due=due))
        save(p)
        b.expect(item).not_to_contain_text("Hoje")
        p.locator(".searchbar [name=status]").select_option("future")
        item.click()
        p.locator("#modal summary").click()
        b.expect(p.locator("#modal")).to_contain_text("Criada")
        b.capture("queue-record")
        p.locator('#modal [data-command="done"]').click()
        save(p)
        b.expect(item).to_have_count(0)
        p.locator(".searchbar [name=status]").select_option("done")
        b.expect(item).to_contain_text("Resolvida")
        [row] = [x for x in web.request("tasks", owner)["items"] if x["kind"] == "manual"]
        assert (row["due"], row["owner"], row["status"], len(row["history"])) == (
            due,
            email,
            "done",
            4,
        )
        assert not web.request("inbox", owner)


@pytest.mark.parametrize("engine,width", [("chromium", 1366), ("webkit", 390)])
@pytest.mark.skipif(os.getenv("LIVIA_WORKER_TEST") != "1", reason="local worker")
def test_workspace_contact_to_human_review_and_stop(line, engine, width):
    from tribel_lab import Model, operating

    from rj_studio_ai.tribel.dispatch import Dispatcher

    with operating(line) as (key, user, _, lab, run):
        mail = "equipe@primavera.test"
        line.web.request("team", user, dict(email=mail, role="manager"))
        model = Model()
        dispatcher = Dispatcher(run, fixture=model.transport)
        line.emit(key, text="Olá, queria marcar um horário com a equipe.")
        with browser(line.store, engine, width, web=line.web) as b:
            p = enter(b, mail)
            b.navigate("conversas")
            p.locator("#threads .thread-item").wait_for()
            p.locator(".search-field input").fill("3001")
            p.locator("#threads .thread-item").wait_for()
            b.capture("threads")
            p.locator("#threads .thread-item").click()
            p.locator('[data-command="take"]').click()
            save(p)
            p.locator('[data-command="reply"]').click()
            fill(p, dict(body="Esta mensagem ficou desatualizada."))
            p.locator('#modal [type="checkbox"]').check()
            line.emit(key, text="Preciso de um corte. <img src=x>")
            p.locator("#modal [type=submit]").click()
            p.locator("#modal .error:not(:empty)").wait_for()
            p.locator("#modal .modal-head [data-dismiss]").click()
            p.locator('[data-command="refresh"]').click()
            p.get_by_text("Preciso de um corte. <img src=x>", exact=True).wait_for()
            assert not p.locator("#entries img").count()
            assert not line.sent
            p.locator('[data-command="reply"]').click()
            reply = "Oi, aqui é a equipe do salão. Você prefere de manhã ou de tarde?"
            fill(p, dict(body=reply))
            p.locator('#modal [type="checkbox"]').check()
            save(p)
            p.get_by_text("Aguardando envio", exact=True).wait_for()
            assert not p.locator('[data-command="resume"]').count()
            assert dispatcher.process(key) == "accepted"
            assert len(line.sent) == 1 and line.sent[0]["text"]["body"] == reply and not model.seen
            p.locator('[data-command="refresh"]').click()
            p.locator('[data-command="resume"]').wait_for()
            b.capture("thread")
            p.locator('[data-command="resume"]').click()
            p.locator("#modal [type=submit]").click()
            assert p.locator("#modal").is_visible()
            p.locator('#modal [type="checkbox"]').check()
            save(p)
            p.locator('[data-command="take"]').wait_for()
            line.emit(key, text="PARE")
            p.locator('[data-command="refresh"]').click()
            p.get_by_text("Contato interrompido", exact=True).wait_for()
            assert not p.locator("#thread-actions button").count()
            b.navigate("relatorios")
            p.get_by_text("Entrega confirmada entre as aceitas", exact=True).wait_for()
            b.capture("performance")
            assert line.web.request("reports", user)["service"]["accepted"] == 1
            assert len(line.sent) == 1 and not model.seen


@pytest.mark.parametrize("engine,width", [("chromium", 1366), ("webkit", 390)])
@pytest.mark.skipif(os.getenv("LIVIA_WORKER_TEST") != "1", reason="local worker")
def test_whatsapp_queue_reaches_the_oldest_waiting_conversation_without_taking_over(
    line, engine, width
):
    from tribel_lab import operating, switch

    with operating(line) as (key, user, _, lab, run):
        mail = "equipe@primavera.test"
        line.web.request("team", user, dict(email=mail, role="manager"))
        for i, text in enumerate(
            [
                "Oi! Tem horário no sábado?",
                "Pode ser de manhã?",
                "Vocês abrem na segunda?",
                "Quero marcar um corte.",
            ]
        ):
            line.emit(key, text=text, peer=f"+1555000300{max(1, i)}")
        with line.store.company(key, write=True) as db:
            db.execute("""UPDATE whatsapp_entries e SET seen_at=seen_at-
                          CASE right(t.peer,1) WHEN '1' THEN interval '36 seconds'
                              WHEN '2' THEN interval '19 seconds' ELSE interval '6 seconds' END
                          FROM whatsapp_threads t WHERE e.thread=t.id AND e.state='queued'""")
        with browser(line.store, engine, width, web=line.web) as b:
            p = enter(b, mail)
            p.locator('a[href="#conversas/fila"]').click()
            b.expect(p.locator("#thread-title")).to_have_text("Maior espera primeiro")
            b.expect(p.locator("[name=mode]")).to_have_value("waiting")
            b.expect(p.locator("#queue")).to_contain_text("3 conversas na fila")
            b.expect(p.locator("#queue")).to_contain_text("4 mensagens")
            rows = p.locator("#threads .thread-item")
            b.expect(rows).to_have_count(3)
            b.expect(rows.first).to_contain_text("Pode ser de manhã?")
            b.expect(rows.nth(2)).to_contain_text("Quero marcar um corte.")
            b.capture("waiting")
            p.locator("[name=mode]").select_option("all")
            p.locator('[data-command="show-queue"]').click()
            b.expect(p.locator("[name=mode]")).to_have_value("waiting")
            p.locator(".search-field input").fill("3002")
            b.expect(rows).to_have_count(1)
            b.expect(rows.first).to_contain_text("na segunda?")
            b.navigate("relatorios")
            p.locator('a[href="#conversas/fila"]').click()
            b.expect(rows).to_have_count(3)
            switch(line, user, "pause")
            p.locator('[data-command="refresh"]').click()
            p.get_by_text("Fila em dia").wait_for()
            b.expect(p.locator("#queue")).to_be_hidden()
            assert not line.sent


@pytest.mark.skipif(os.getenv("LIVIA_WORKER_TEST") != "1", reason="local worker")
def test_admin_queue_is_an_aggregate_without_a_transcript_link(line):
    from tribel_lab import operating

    from rj_studio_ai.tribel import observe

    with operating(line) as (key, user, admin, lab, run):
        for peer in ("+15550003001", "+15550003002", "+15550003003"):
            line.emit(key, text="Anotação da cliente", peer=peer)
        with line.store.company(key, write=True) as db:
            db.execute("""UPDATE whatsapp_entries SET seen_at=now()-interval '11 seconds'
                          WHERE state='queued'""")
        assert observe.scan_business(line.store, key)
        with browser(line.store, "webkit", 390, web=line.web) as b:
            p = b.resume_admin(admin)
            b.navigate("empresas")
            p.locator("#businesses .firm").click()
            b.expect(p.locator("main")).to_contain_text("Conversas na fila")
            b.expect(p.locator("main")).to_contain_text("Maior espera")
            b.expect(p.locator("main")).not_to_contain_text("Anotação da cliente")
            b.expect(p.locator("main")).not_to_contain_text("+15550003001")
            assert not p.locator('a[href^="#conversas"]').count()
            p.locator('main a[href^="#incidentes/"]').click()
            b.expect(p.locator("#alerts")).to_contain_text("Conversas acumulando na fila")
            b.capture("pressure")


def test_stopped_contact_shows_cancelled_not_completed_followup(line):
    key, user = line.setup()
    web = line.web
    profile(web, user)
    manager = "atendimento@primavera.test"
    web.request("team", user, dict(email=manager, role="manager"))
    line.emit(key)
    contact = web.request("crm", user)["customers"][0]
    web.request(
        "crm",
        user,
        dict(
            op="lead",
            key=uuid4().hex,
            customer=contact["id"],
            customerVersion=contact["version"],
            service="ret",
            stage="requested",
            action="Retornar pelo WhatsApp",
        ),
    )
    assert web.request("tasks", user)["items"][0]["status"] == "open"
    line.emit(key, "PARE")
    with browser(line.store, web=web) as b:
        p = enter(b, manager)
        b.navigate("pendencias")
        p.locator(".searchbar [name=status]").select_option("done")
        assert not p.locator("#queue [data-task]").count()
        p.locator(".searchbar [name=status]").select_option("cancelled")
        b.expect(p.locator("#queue .pill")).to_have_text("Cancelada")
        p.locator("#queue [data-task]").click()
        p.locator("#modal summary").click()
        b.expect(p.locator("#modal")).to_contain_text("Contato recusado")
        assert not p.locator("#modal [data-command=done]").count()
    assert not line.sent


def test_owner_reviews_exact_delivery_outside_latest_history(line):
    from rj_studio_ai.tribel import inbox

    key, user = line.setup()
    web = line.web
    profile(web, user)
    line.emit(key)
    tid = web.request("inbox", user)[0]["id"]
    with line.store.company(key, write=True) as db:
        channel = inbox.thread(db, tid)["channel"]
        db.execute(
            """INSERT INTO whatsapp_entries(thread,channel,actor,identity,
            happened_at,body,state,external_id) SELECT %s,%s,'assistant','sim'||n,
            now(),'Confirmação '||n,'sent','referencia'||n FROM generate_series(1,103) n""",
            (tid, channel),
        )
    for delivery in ("read", "failed"):
        line.emit(key, identity="referencia1", kind="message.updated", changes={"status": delivery})
    current = web.request("inbox/" + tid, user)
    [conflict] = current["conflicts"]
    assert conflict["entry"] < current["earlier"]
    manager = "nao-titular@primavera.test"
    web.request("team", user, dict(email=manager, role="manager"))
    another = web.enter(web.login(manager), key)
    assert web.request("inbox/" + tid, another)["conflicts"][0]["provider_reference"] is None
    with browser(line.store, "webkit", 390, web=web) as b:
        p = b.page
        p.goto(b.origin)
        p.evaluate(
            """token=>sessionStorage.setItem('tribel.tab.v7',JSON.stringify({
                   token,scope:"company",expires:new Date(Date.now()+600000).toISOString()
                 }))""",
            user,
        )
        p.reload()
        p.locator(".hero, .routine").wait_for()
        b.navigate("conversas")
        p.locator("#threads .thread-item").click()
        p.locator("[data-conflict]").click()
        b.expect(p.locator("#modal")).to_contain_text("referencia1")
        p.get_by_text("Confirmação 1", exact=True).wait_for()
        b.expect(p.locator("#modal")).to_contain_text("confirmação de leitura")
        fill(p, dict(resolution="Recibos conferidos pela equipe"))
        p.locator("#modal [type=checkbox]").check()
        save(p)
        p.locator('[data-command="resume"]').wait_for()
        assert not p.locator('[data-command="reply"]').count()
        b.expect(p.locator("main")).to_contain_text("pausado")
    assert not line.sent


@pytest.mark.parametrize("engine,width", [("chromium", 1366), ("webkit", 390)])
@pytest.mark.skipif(os.getenv("LIVIA_WORKER_TEST") != "1", reason="local worker")
def test_waiting_pages_recheck_changed_conversations_and_recover_from_empty_tail(
    line, engine, width
):
    from tribel_lab import operating, switch

    with operating(line) as (key, user, _, lab, run):
        call = line.web.request
        mail = "gestora@primavera.test"
        call("team", user, dict(email=mail, role="manager"))

        def arrivals(first, last):
            for i in range(first, last + 1):
                line.emit(key, text=f"Consulta {i:02d}", peer=f"+15550003{i:03d}")

        arrivals(1, 60)
        with browser(line.store, engine, width, web=line.web) as b:
            p = enter(b, mail)
            p.locator('a[href="#conversas/fila"]').click()
            rows = p.locator("#threads .thread-item")
            queue = p.locator("#queue")
            older = p.locator('[data-command="older"]')
            previous = p.locator('[data-command="previous"]')
            b.expect(rows).to_have_count(40)
            b.expect(rows.first).to_contain_text("Consulta 01")
            b.expect(queue).to_contain_text("60 conversas na fila")
            for t in call("inbox/search", user, dict(mode="waiting", limit=20))["items"]:
                call(
                    "inbox/control",
                    user,
                    dict(
                        thread=t["id"], revision=t["revision"], operation=uuid4().hex, resume=False
                    ),
                )
            older.click()
            b.expect(queue).to_contain_text("40 conversas na fila")
            b.expect(rows).to_have_count(40)
            b.expect(rows.first).to_contain_text("Consulta 21")
            b.expect(rows.last).to_contain_text("Consulta 60")
            assert not older.count() and not previous.count()
            arrivals(61, 80)
            p.locator('[data-command="refresh"]').click()
            b.expect(queue).to_contain_text("60 conversas na fila")
            older.click()
            b.expect(rows).to_have_count(20)
            b.expect(rows.first).to_contain_text("Consulta 61")
            b.expect(rows.last).to_contain_text("Consulta 80")
            b.capture("waiting-page")
            # A periodic refresh on page two must re-read this page, not jump back.
            with p.expect_response("**/api/inbox/search"):
                p.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
            b.expect(rows.first).to_contain_text("Consulta 61")
            previous.click()
            b.expect(rows.first).to_contain_text("Consulta 21")
            switch(line, user, "pause")
            older.click()
            p.get_by_text("Fila em dia").wait_for()
            assert not rows.count() and not older.count() and not previous.count()
            b.expect(queue).to_be_hidden()
            assert not line.sent


@pytest.mark.parametrize("engine,width", [("chromium", 1366), ("webkit", 390)])
@pytest.mark.skipif(os.getenv("LIVIA_WORKER_TEST") != "1", reason="local worker")
def test_existing_appointment_requires_reviewed_link_and_a_new_message(line, engine, width):
    from tribel_lab import Model, flush, operating

    from rj_studio_ai.tribel.dispatch import Dispatcher

    with operating(line) as (key, user, _, lab, run):
        call = line.web.request
        email = "gerente@primavera.test"
        call("team", user, dict(email=email, role="manager"))
        pro = call("agenda", user)["staff"][0]["id"]
        booking = visit(user, line.web, pro)
        booking["customer"]["name"] = "Ana Exemplo"
        call("agenda", user, booking)
        (prior,) = call("crm", user)["customers"]
        call(
            "contacts",
            user,
            dict(op="customer", key=uuid4().hex, name="Ana Diferente", phone="11000000001"),
        )
        model = Model()
        engine_local = Dispatcher(run, fixture=model.transport)
        peer = "+5511000000000"
        line.emit(key, "Tenho um horário para amanhã?", peer=peer)
        flush(line, key)
        assert engine_local.process(key) == "review"
        assert not model.seen and not line.sent
        (thread,) = call("inbox", user)
        assert thread["mode"] == "human"
        assert len(call("crm", user)["customers"]) == 3
        current = call("inbox/" + thread["id"], user)
        assert current["identityReview"]
        call(
            "inbox/control",
            user,
            dict(
                thread=thread["id"],
                revision=current["revision"],
                operation=uuid4().hex,
                resume=True,
                reviewed=True,
            ),
            409,
        )

        with browser(line.store, engine, width, web=line.web) as b:
            p = enter(b, email)
            b.navigate("conversas")
            p.locator("#threads .thread-item").click()
            b.expect(p.locator("#entries")).to_contain_text("amanhã?")
            b.expect(p.locator("[data-identity]")).to_contain_text("Vincular ficha")
            b.expect(p.locator('[data-command="resume"]')).to_have_count(0)
            b.expect(p.locator('[data-command="reply"]')).to_have_count(1)
            b.capture("before-link")
            p.get_by_role("link", name="Ver ficha").click()
            p.locator('[data-command="link"]').click()
            p.locator("#modal input[type=search]").fill("Ana")
            b.expect(p.locator("#modal [data-options] button")).to_have_count(1)
            b.expect(p.locator("#modal")).not_to_contain_text("Ana Diferente")
            p.locator("#modal [data-options] button").filter(has_text="Ana Exemplo").click()
            b.capture("check-link")
            p.locator("#modal [type=submit]").click()
            assert p.locator("#modal").is_visible()
            p.locator("#modal [name=verified]").check()
            save(p)
            p.get_by_role("heading", name="Ana Exemplo", exact=True).wait_for()
            cards = call("crm", user)["customers"]
            assert len(cards) == 2 and not any(c["provisional"] for c in cards)
            (current,) = [c for c in cards if c["conversation"]]
            assert current["id"] == prior["id"] and current["conversation"] == thread["id"]
            assert current["nextVisit"] == prior["nextVisit"]
            p.get_by_role("link", name="Abrir conversa").click()
            p.locator('[data-command="resume"]').wait_for()
            b.expect(p.locator("[data-identity]")).to_have_count(0)
            p.locator('[data-command="resume"]').click()
            p.locator("#modal [type=checkbox]").check()
            save(p)
            p.locator('[data-command="take"]').wait_for()
            assert engine_local.process(key) == "idle" and not model.seen and not line.sent
        model.say("Olá, como posso ajudar?")
        line.emit(key, "Olá!", peer=peer)
        flush(line, key)
        assert engine_local.process(key) == "accepted"
        assert len(line.sent) == 1 and len(model.seen) == 2
        assert "Tenho um horário" not in str(model.seen)
        assert len(call("agenda", user)["visits"]) == 1


@browser_only
def test_shared_number_never_offers_one_arbitrary_contact(line):
    key, user = line.setup()
    call = line.web.request
    email = "gerente@primavera.test"
    call("team", user, dict(email=email, role="manager"))
    for name in ("Ana Exemplo", "Bia Exemplo"):
        call("contacts", user, dict(op="customer", key=uuid4().hex, name=name, phone="11000000000"))
    line.emit(key, "Oi", peer="+5511000000000")
    (source,) = [p for p in call("crm", user)["customers"] if p["provisional"]]
    with browser(line.store, "webkit", 390, web=line.web) as b:
        p = enter(b, email)
        b.navigate("conversas")
        p.locator("#threads .thread-item").click()
        p.get_by_role("link", name="Ver ficha").click()
        p.locator('[data-command="link"]').click()
        b.expect(p.locator("#modal")).to_contain_text("mais de uma ficha")
        b.expect(p.locator("#modal a.contact")).to_have_count(2)
        b.expect(p.locator("#modal [type=submit],#modal [data-options] button")).to_have_count(0)
        b.capture("ambiguous")
        target = next(c for c in call("crm", user)["customers"] if c["name"] == "Ana Exemplo")
        call(
            "crm",
            user,
            dict(
                op="link",
                key=uuid4().hex,
                id=target["id"],
                version=target["version"],
                sourceId=source["id"],
                sourceVersion=source["version"],
                conversation=source["conversation"],
                verified=True,
                threadRevision=source["threadRevision"],
            ),
            409,
        )
        assert len(call("crm", user)["customers"]) == 3 and not line.sent


def test_customer_withdraws_while_manager_is_reviewing_the_two_cards(line):
    key, user = line.setup()
    call = line.web.request
    email = "plantao@exemplo.test"
    call("team", user, dict(email=email, role="manager"))
    call(
        "contacts",
        user,
        dict(op="customer", key=uuid4().hex, name="Ana Exemplo", phone="11000000000"),
    )
    peer = "+5511000000000"
    line.emit(key, "Estou conferindo meu horário", peer=peer)
    with browser(line.store, "webkit", 390, web=line.web) as b:
        p = enter(b, email)
        b.navigate("conversas")
        p.locator("#threads .thread-item").click()
        p.get_by_role("link", name="Ver ficha").click()
        p.locator('[data-command="link"]').click()
        p.locator("#modal [data-options] button").click()
        p.locator("#modal [name=verified]").check()
        line.emit(key, "PARE", peer=peer)
        p.locator("#modal [type=submit]").click()
        b.expect(p.locator("#modal .error")).to_contain_text("interrompido")
        cards = call("crm", user)["customers"]
        assert len(cards) == 2 and all(c["contactStopped"] for c in cards)
        assert all(c["destinationStopped"] is (not c["provisional"]) for c in cards)
        assert all(not c["conversation"] or c["provisional"] for c in cards)
        assert call("inbox", user)[0]["mode"] == "stopped"
        p.reload()
        b.expect(p.locator("main")).to_contain_text("Contato recusado")
        b.expect(p.locator('[data-command="link"]')).to_have_count(0)
        assert not line.sent


def test_turning_the_provisional_contact_into_a_new_customer_also_needs_confirmation(line):
    key, user = line.setup()
    call = line.web.request
    email = "plantao@exemplo.test"
    call("team", user, dict(email=email, role="manager"))
    line.emit(key, "Quero deixar meu nome", peer="+5511000000000")
    with browser(line.store, "chromium", 1366, web=line.web) as b:
        p = enter(b, email)
        b.navigate("conversas")
        p.locator("#threads .thread-item").click()
        p.get_by_role("link", name="Ver ficha").click()
        p.locator('[data-command="edit"]').click()
        confirm = p.locator("#modal [name=verified]")
        b.expect(confirm).to_be_hidden()
        fill(p, dict(name="Ana Exemplo"))
        b.expect(confirm).to_be_visible()
        p.locator("#modal [type=submit]").click()
        assert p.locator("#modal").is_visible()
        confirm.check()
        fill(p, dict(name="Ana Paula Exemplo"))
        b.expect(confirm).not_to_be_checked()
        confirm.check()
        save(p)
        p.get_by_role("heading", name="Ana Paula Exemplo", exact=True).wait_for()
        (card,) = call("crm", user)["customers"]
        assert not card["provisional"] and card["conversation"] and not line.sent


@pytest.mark.parametrize("engine,width", [("webkit", 390), ("chromium", 1366)])
def test_service_terms_and_variant_price_survive_the_publication(web, engine, width):
    with browser(web.store, engine, width, web=web) as b:
        b.create("beleza")
        p = b.page
        b.navigate("servicos")
        p.locator("[data-add]").click()
        fill(p, dict(name="Hidratação", category="Cuidados", minutes="45"))
        p.locator("#modal [name=kind]").select_option("variant")
        p.locator("#modal [data-variant]").click()
        variants = p.locator("#modal [data-part]")
        terms = [
            ("Curto", "95,00", "Até o queixo.\nNão inclui escova."),
            ("Longo", "140,00", "Abaixo do queixo."),
        ]
        for i, item in enumerate(terms):
            for field, value in zip(("vname", "vprice", "vterms"), item, strict=True):
                variants.nth(i).locator(f"[name={field}]").fill(value)
        p.locator("#modal [data-variants]").scroll_into_view_if_needed()
        b.capture("service-variants")
        assert p.locator("#modal").evaluate("el=>el.scrollWidth<=el.clientWidth+1")
        p.locator(".service-terms summary").click()
        public = dict(
            description="Máscara hidratante.",
            inclusions="Lavagem e massagem.",
            exclusions="Escova.",
            conditions="Valor por sessão.",
            restrictions="Não acumula com pacote.",
        )
        fill(p, public)
        save(p)
        b.expect(p.locator("#services")).to_contain_text("2 variações")
        p.reload()
        p.locator("#services [data-edit]").click()
        p.locator(".service-terms summary").click()
        for field, value in public.items():
            b.expect(p.locator(f"#modal [name={field}]")).to_have_value(value)
        for i, item in enumerate(terms):
            b.expect(variants.nth(i).locator("[name=vterms]")).to_have_value(item[2])
        assert p.locator("#modal").evaluate("el=>el.scrollWidth<=el.clientWidth+1")
        b.capture("service-conditions")
        variants.first.locator("[name=vprice]").fill("96,00")
        save(p)
        p.reload()
        p.locator("#services [data-edit]").click()
        b.expect(variants.first.locator("[name=vterms]")).to_have_value(terms[0][2])
        b.expect(variants.first.locator("[name=vprice]")).to_have_value("96,00")


@pytest.mark.parametrize("engine,width", [("chromium", 1366), ("webkit", 390)])
def test_contact_restriction_cancels_return_in_funnel_and_queue_without_linking(
    line, engine, width
):
    key, user = line.setup()
    web = line.web
    call = web.request
    profile(web, user)
    manager = "plantao@exemplo.test"
    call("team", user, dict(email=manager, role="manager"))
    call(
        "contacts",
        user,
        dict(op="customer", key=uuid4().hex, name="Ana Exemplo", phone="11000000000"),
    )
    (person,) = call("crm", user)["customers"]
    lead = dict(
        op="lead",
        customer=person["id"],
        customerVersion=person["version"],
        service="ret",
        stage="requested",
        action="Ligar à tarde",
        due=call("crm", user)["today"],
        key=uuid4().hex,
    )
    call("crm", user, lead)
    assert call("tasks", user)["items"][0]["status"] == "open"
    line.emit(key, "PARE", peer="+5511000000000")
    with browser(line.store, engine, width, web=web) as b:
        p = enter(b, manager)
        b.navigate("pendencias")
        p.locator(".searchbar [name=status]").select_option("cancelled")
        b.expect(p.locator("#queue .pill")).to_have_text("Cancelada")
        b.expect(p.locator("#queue")).not_to_contain_text(lead["action"])
        p.locator("#queue [data-task]").click()
        b.expect(p.locator("#modal")).to_contain_text("Não envie mensagens")
        p.locator("#modal summary").click()
        b.expect(p.locator("#modal details")).to_contain_text("Ação cancelada · Ligar à tarde")
        p.locator("#modal a[href^='#clientes/']").click()
        p.get_by_role("heading", name="Ana Exemplo").wait_for()
        b.expect(p.locator("main")).to_contain_text("Número com restrição")
        b.expect(p.get_by_role("link", name="Abrir conversa")).to_have_count(0)
        p.locator('[data-command="lead"]').click()
        b.expect(p.locator('#modal option[value="requested"]')).to_be_disabled()
        b.expect(p.locator("#modal [name=action]")).to_be_hidden()
        p.locator('#modal form [data-action="close"]').click()
        b.navigate("funil")
        card = p.locator(".lead-card").filter(has_text="Ana Exemplo")
        b.expect(card).to_contain_text("Número com restrição")
        b.expect(card).not_to_contain_text(lead["action"])
        card.locator("[data-edit]").click()
        b.expect(p.locator("#modal")).to_contain_text("O retorno foi cancelado")
        stage = p.locator("#modal [name=stage]")
        b.expect(stage).to_have_value("")
        p.locator("#modal [type=submit]").click()
        b.expect(p.locator("#modal")).to_be_visible()
        stage.select_option("lost")
        save(p)
        b.expect(card).to_contain_text("Encerrada")
        saved = next(c for c in call("crm", user)["customers"] if c["id"] == person["id"])
        assert not saved["conversation"] and saved["leads"][0]["stage"] == "lost"
        assert call("tasks", user)["items"][0]["status"] == "cancelled"
        assert not line.sent


@pytest.mark.parametrize("engine,width", [("chromium", 1366), ("webkit", 390)])
def test_review_named_import_without_promoting_before_link(line, engine, width):
    from test_tribel_channels import pair

    key, user, body = pair(line)
    call = line.web.request
    email = "plantao@exemplo.test"
    call("team", user, dict(email=email, role="manager"))
    with line.store.company(key, write=True) as db:
        db.execute("UPDATE crm_contacts SET name='Ana Exemplo' WHERE id=%s", (body["sourceId"],))
        db.execute(
            """INSERT INTO crm_profiles(id,body) VALUES(%s,'{"identityReview":true}')""",
            (body["sourceId"],),
        )
    with browser(line.store, engine, width, web=line.web) as b:
        p = enter(b, email)
        b.navigate("conversas")
        p.locator("#threads .thread-item").click()
        p.get_by_role("link", name="Ver ficha").click()
        b.expect(p.locator('[data-command="link"]')).to_have_count(0)
        p.locator('[data-command="edit"]').click()
        b.expect(p.locator("#modal [name=name]")).to_have_value("Ana Exemplo")
        p.locator("#modal [name=verified]").check()
        save(p)
        p.locator('[data-command="link"]').wait_for()
        cards = call("crm", user)["customers"]
        assert len(cards) == 2 and not any(c["identityReview"] for c in cards)
        (provisional,) = [c for c in cards if c["provisional"]]
        assert provisional["name"] == "Ana Exemplo" and provisional["id"] == body["sourceId"]
        p.locator('[data-command="link"]').click()
        p.locator("#modal [data-options] button").click()
        p.locator("#modal [name=verified]").check()
        save(p)
        (contact,) = call("crm", user)["customers"]
        assert contact["id"] == body["id"] and contact["conversation"] == body["conversation"]
        assert not line.sent
