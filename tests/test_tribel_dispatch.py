"""Synthetic end-to-end. Boot, browser, receipts, real authority, fake external HTTP."""

import os
from datetime import date, timedelta

import pytest

pytest.importorskip("psycopg")
from tribel_lab import Model, flush, isolated, line_fixture, operating, switch  # noqa: F401

from rj_studio_ai.tribel import dispatch

pytestmark = [isolated, pytest.mark.skipif(os.getenv("LIVIA_WORKER_TEST") != "1", reason="workerd")]


def turn(line, run):
    model = Model()
    return model, dispatch.Dispatcher(run, fixture=model.transport)


def incoming(line, key, engine, *messages):
    for text in messages:
        line.emit(key, text)
    flush(line, key)
    return engine.process(key)


def conversation(line, user):
    op = line.web.request
    return op("inbox/" + op("inbox", user)[0]["id"], user)


def test_signed_burst_dialogue_and_delivery(line):
    with operating(line) as (key, user, admin, lab, run):
        model, engine = turn(line, run)
        line.emit(key, text="Oi", wamid="a")
        line.emit(key, text="Oi", wamid="a")
        line.emit(key, text="tudo bem?")
        assert engine.process(key) == "idle"
        answer = "Oi, tudo bem e você? Como posso ajudar?"
        model.say(answer)
        flush(line, key)
        assert engine.process(key) == "accepted"
        assert len(line.sent) == 1 and len(model.seen) == 2 and not model.actions
        result = line.sent[0]
        assert result["to"] == "+15550003001" and result["from"] == line.keys[key]["number"]
        assert result["text"] == dict(body=answer, preview_url=False)
        assert [r["state"] for r in conversation(line, user)["messages"]] == [
            "answered",
            "answered",
            "accepted",
        ]
        assert engine.process(key) == "idle"
        for status in ("read", "delivered", "sent"):
            line.emit(key, kind="message.updated", identity=line.last, changes={"status": status})
        assert conversation(line, user)["messages"][-1]["state"] == "read"
        state = lab.runtime.command(key, "status")
        assert state["active"] and not state["pending"] and state["committed"] == 360
        report = line.web.request("tribel", admin)
        assert report["usage"][0]["settled_microbrl"] == 360
        assert "tudo bem" not in str(report)
        assert all(line.keys[key]["number"] not in str(req) for req in model.seen)


def booking(line, key, user, model, engine):
    data = line.web.request("agenda", user)
    tomorrow = date.fromisoformat(data["today"]) + timedelta(days=1)
    model.plan(
        "book",
        items=[dict(staff="p1", service="s1", start=540)],
        day=tomorrow.isoformat(),
        name="Lua Monte",
    )
    model.write(f"Lua, posso agendar a avaliação de R$ 120 com Lia, em {tomorrow:%d/%m} às 9h?")
    assert (
        incoming(line, key, engine, "Sou Lua Monte. Pode ser amanhã às 9h com a Lia?") == "accepted"
    )
    assert len(model.seen) == 3 and not model.actions
    assert not line.web.request("agenda", user)["visits"]
    return tomorrow


def test_verified_offer_then_one_actual_booking_and_usage_proof(line):
    with operating(line) as (key, user, _, lab, run):
        model, engine = turn(line, run)
        tomorrow = booking(line, key, user, model, engine)
        line.emit(key, kind="message.updated", identity=line.last, changes={"status": "delivered"})
        reply = (
            f"Tudo certo, Lua! Sua avaliação ficou marcada para {tomorrow:%d/%m} às 9h, com a Lia."
        )
        model.write(reply)
        line.emit(key, "sim", wamid="accept")
        flush(line, key)
        assert engine.process(key) == "accepted"
        assert not model.actions
        line.emit(key, "sim", wamid="accept")
        assert engine.process(key) == "idle"
        assert line.sent[-1]["text"]["body"] == reply
        data = line.web.request("agenda", user)
        assert len(data["visits"]) == len(data["customers"]) == 1
        assert data["visits"][0]["status"] == "confirmed"
        assert data["customers"][0]["phone"] == "+15550003001"
        with line.store.company(key) as db:
            assert db.execute(
                "SELECT count(*) FROM whatsapp_attempts WHERE settled_at IS NOT NULL"
            ).fetchone() == (7,)
        assert lab.runtime.command(key, "status")["committed"] == 900
        grouped = line.web.request("reports", user)["service"]["by_class"]
        assert set(grouped) == {"request", "decision"}
        for stats in grouped.values():
            assert stats["sample"] == 1 and stats["median_ms"] == stats["p95_ms"]


@pytest.mark.parametrize("receipt,ok", [(False, True), (True, False)])
def test_no_effect_when_offer_or_review_unproven(line, receipt, ok):
    with operating(line) as (key, user, _, lab, run):
        model, engine = turn(line, run)
        booking(line, key, user, model, engine)
        if receipt:
            line.emit(key, kind="message.updated", identity=line.last, changes={"status": "read"})
            model.write("Horário incorreto", ok)
        assert incoming(line, key, engine, "Sim") == "review"
        assert len(line.sent) == 1 and not line.web.request("agenda", user)["visits"]
        assert conversation(line, user)["mode"] == "human" and not model.actions


def test_follow_up_during_generation_batches_originals_and_supersedes_first(line):
    import json

    with operating(line) as (key, user, _, lab, run):
        model, engine = turn(line, run)

        def more(phase):
            assert phase == "plan7"
            assert line.store.active == dict(control=0, company=0)
            model.callback = None
            line.emit(key, "Na verdade quinta.")

        model.callback = more
        model.plan(speech="Resposta obsoleta")
        assert incoming(line, key, engine, "Pode ser terça?") == "review"
        assert not line.sent and not model.actions
        assert conversation(line, user)["mode"] == "auto"
        model.say("Quinta de manhã ou à tarde?")
        flush(line, key)
        assert engine.process(key) == "accepted"
        assert not model.actions
        assert json.loads(model.seen[1]["input"])["messages"] == [
            "Pode ser terça?",
            "Na verdade quinta.",
        ]
        assert len(line.sent) == 1 and "Quinta" in line.sent[0]["text"]["body"]
        service = line.web.request("reports", user)["service"]
        assert service["incoming"] == 2 and service["accepted"] == service["sample"] == 1
        assert service["timing"]["sample"] == 0
        assert service["timing"]["queue_ms"] is None


@pytest.mark.parametrize("late", ["stop", "pause", "taken", "arrival"])
def test_stop_and_intervention_final_guard(line, late):
    with operating(line) as (key, user, _, lab, run):
        model, engine = turn(line, run)

        def interrupt(phase):
            if phase != "review7":
                return
            if late == "pause":
                switch(line, user, "pause")
            elif late == "stop":
                line.emit(key, "PARE")
            elif late == "taken":
                line.emit(key, "Eu atendo agora", kind="smb.message.created")
            else:
                line.emit(key, "Mudei de ideia")

        model.callback = interrupt
        model.say()
        result = incoming(line, key, engine, "Oi")
        assert result in {"review", "paused"} and len(model.seen) == 2 and not line.sent
        assert not lab.runtime.command(key, "status")["pending"]
        assert (
            conversation(line, user)["mode"]
            == {"stop": "stopped", "taken": "human", "pause": "human", "arrival": "auto"}[late]
        )


@pytest.mark.parametrize(
    "failure", ["unfinished", "timeout", "rejected", "unknown", "lost", "balance", "limit"]
)
def test_failed_requests_never_retry_or_erase_costs(line, failure):
    options = {"calls": 1} if failure == "limit" else {"cap": 100} if failure == "balance" else {}
    with operating(line, **options) as (key, user, _, lab, run):
        model, engine = turn(line, run)
        if failure in {"unfinished", "timeout"}:
            model.actions.append(("plan7", failure))
        else:
            model.say()
        if failure in {"rejected", "unknown"}:
            line.behavior = "timeout" if failure == "unknown" else "rejected"
        if failure == "lost":
            lab.fail = "consume"
        result = incoming(line, key, engine, "Oi")
        assert result == ("review" if failure == "unfinished" else "paused")
        assert len(line.sent) == int(failure in {"rejected", "unknown"})
        assert (
            len(model.seen)
            == {
                "lost": 0,
                "balance": 0,
                "limit": 1,
                "rejected": 2,
                "unknown": 2,
                "timeout": 1,
                "unfinished": 1,
            }[failure]
        )
        before = len(model.seen), len(line.sent)
        lab.fail = None
        state = lab.runtime.command(key, "status")
        assert bool(state["pending"]) == (failure in {"unknown", "lost", "timeout"})
        assert state["committed"] > 0 if failure != "balance" else state["committed"] == 0
        assert conversation(line, user)["mode"] == "human"
        assert engine.process(key) in {"paused", "idle"}
        assert before == (len(model.seen), len(line.sent))
        if failure == "unknown":
            c = conversation(line, user)
            assert c["messages"][-1]["state"] == "unknown"
            line.web.request(
                "inbox/control",
                user,
                dict(
                    operation="d" * 32,
                    thread=c["id"],
                    revision=c["revision"],
                    resume=True,
                    reviewed=True,
                ),
                409,
            )


def test_emergency_and_consent_do_not_spend_and_drafts_do_not_send(line):
    with operating(line, autonomy="draft") as (key, user, _, lab, run):
        model, engine = turn(line, run)
        assert incoming(line, key, engine, "Quero falar com uma pessoa") == "review"
        assert not model.seen
        model.say("Posso preparar uma sugestão.")
        line.emit(key, peer="+15550003002")
        flush(line, key)
        assert engine.process(key) == "draft"
        assert not line.sent and len(model.seen) == 2
        rows = line.web.request("inbox", user)
        assert {t["mode"] for t in rows} == {"human"}
        assert {t["reason"] for t in rows} == {"draft", "job.sensitive"}


@pytest.mark.parametrize("revoke", [False, True])
def test_team_approval_is_scoped_and_rechecked_before_transmission(line, revoke):
    from uuid import uuid4

    with operating(line) as (key, user, _, lab, run):
        model, engine = turn(line, run)
        call = line.web.request
        line.emit(key, "Queria falar com alguém")
        t = conversation(line, user)
        form = dict(
            operation=uuid4().hex,
            thread=t["id"],
            revision=t["revision"],
            body="Oi! Como posso ajudar?",
        )
        call("inbox/reply", user, form, 409)
        take = call(
            "inbox/control",
            user,
            dict(operation=uuid4().hex, thread=t["id"], revision=t["revision"], resume=False),
        )
        access = dict(email="atendimento@empresa.test", role="manager")
        call("team", user, access)
        manager = line.web.enter(line.web.login(access["email"]), key)
        form["revision"] = take["revision"]
        queued = call("inbox/reply", manager, form)
        assert queued["queued"] and call("inbox/reply", manager, form) == queued
        held = conversation(line, user)
        assert not held["canReply"] and held["replyBlock"] == "pending"
        call(
            "inbox/reply",
            manager,
            form | dict(revision=held["revision"], operation=uuid4().hex),
            409,
        )
        if revoke:
            call("team", user, access | dict(enabled=False, revision=1))
        assert engine.process(key) == ("review" if revoke else "accepted")
        assert not model.seen
        assert len(line.sent) == int(not revoke)
        if line.sent:
            assert line.sent[0]["text"]["body"] == form["body"]
        assert conversation(line, user)["mode"] == "human"
        assert engine.process(key) == "idle"


@pytest.mark.parametrize(
    "refusal",
    [
        ["PARE"],
        ["Não quero mais receber mensagens.\nObrigada."],
        ["Não quero mais", "receber mensagens."],
    ],
)
def test_stop_in_last_authority_round_trip_fences_submission(line, monkeypatch, refusal):
    with operating(line) as (key, user, _, lab, run):
        model, engine = turn(line, run)
        actual = lab.runtime.consume

        def gate(grant, claim):
            actual(grant, claim)
            if claim.kind == "send":
                for part in refusal:
                    line.emit(key, part)

        monkeypatch.setattr(lab.runtime, "consume", gate)
        model.say()
        assert incoming(line, key, engine, "Oi") == "review"
        assert not line.sent
        assert conversation(line, user)["mode"] == "stopped"
        assert not lab.runtime.command(key, "status")["pending"]


def test_last_one_wins_while_writing_no_success_message_or_partial_contact(line):
    from tribel_lab import visit

    with operating(line) as (key, user, _, lab, run):
        model, engine = turn(line, run)
        booking(line, key, user, model, engine)
        line.emit(key, kind="message.updated", identity=line.last, changes={"status": "read"})

        def occupy(phase):
            if phase != "review7":
                return
            assert line.store.active == dict(control=0, company=0)
            call = line.web.request
            professional = call("agenda", user)["staff"][0]["id"]
            call("agenda", user, visit(user, line.web, professional))

        model.callback = occupy
        model.write("Era para as 9h.")
        assert incoming(line, key, engine, "Sim") == "review"
        assert len(line.sent) == 1 and not model.actions
        data = line.web.request("agenda", user)
        assert len(data["visits"]) == len(data["customers"]) == 1
        assert data["customers"][0]["name"] == "Pessoa de exemplo"


@pytest.mark.parametrize("early_proof", [False, True])
def test_only_proof_seen_before_confirmation_allows_booking(line, early_proof):
    with operating(line) as (key, user, admin, lab, run):
        model, engine = turn(line, run)
        booking(line, key, user, model, engine)
        if early_proof:
            line.emit(
                key, kind="message.updated", identity=line.last, changes={"status": "delivered"}
            )
            model.write("Confirmado.")
        line.emit(key, "Sim")
        line.emit(key, kind="message.updated", identity=line.last, changes={"status": "read"})
        flush(line, key)
        assert engine.process(key) == ("accepted" if early_proof else "review")
        assert len(model.seen) == (5 if early_proof else 3)
        assert len(line.web.request("agenda", user)["visits"]) == int(early_proof)


def test_agency_confirmation_preserves_noncanonical_order_across_jsonb(line):
    with operating(line, vertical="agencia") as (key, user, admin, lab, run):
        model, engine = turn(line, run)
        fields = {"objective": "Mais vendas", "brand": "Sol"}
        model.plan(
            "brief",
            name="Lua Monte",
            title="Campanha Sol",
            fields=[dict(key=k, value=v) for k, v in fields.items()],
        )
        model.write("Lua, posso encaminhar o pedido da marca Sol para aumentar vendas?")
        assert (
            incoming(line, key, engine, "Sou Lua Monte. Quero vender mais com a marca Sol.")
            == "accepted"
        )
        line.emit(key, kind="message.updated", identity=line.last, changes={"status": "delivered"})
        model.write("Deixei sua solicitação com a equipe.")
        assert incoming(line, key, engine, "Sim") == "accepted"
        cases = line.web.request("cases", user)["items"]
        assert len(cases) == 1 and cases[0]["history"][0]["fields"] == fields
        assert not cases[0]["history"][0]["accepted"]


def test_private_preferences_survive_promotion_unchanged_and_outside_model(line):
    from uuid import uuid4

    with operating(line) as (key, user, admin, lab, run):
        model, engine = turn(line, run)
        call = line.web.request
        line.emit(key, "Tudo bem?")

        def update(value):
            row = call("crm", user)["customers"][0]
            assert row["provisional"]
            call(
                "crm",
                user,
                dict(
                    op="profile",
                    key=uuid4().hex,
                    id=row["id"],
                    version=row["version"],
                    preferences=value,
                ),
            )
            return row["id"]

        ref = update("Nota privada 1")
        booking(line, key, user, model, engine)
        assert ref == update("Nota privada 2")
        line.emit(key, kind="message.updated", identity=line.last, changes={"status": "delivered"})
        model.write("Agendei para você.")
        assert incoming(line, key, engine, "Pode confirmar") == "accepted"
        for path in ("crm", "agenda"):
            row = call(path, user)["customers"][0]
            assert row["id"] == ref and row["preferences"] == "Nota privada 2"
        assert "Nota privada" not in str(model.seen)


@pytest.mark.parametrize("stop", ["resume", "disconnect", "request"])
def test_team_job_fences_resume_and_ordinary_pause_cancels_without_replay(line, stop):
    import json
    from uuid import uuid4

    from tribel_lab import permit

    with operating(line) as (key, user, admin, lab, run):
        model, engine = turn(line, run)
        call = line.web.request
        model.say("Sou a Lívia.")
        assert incoming(line, key, engine, "Mensagem anterior") == "accepted"

        def payload():
            row = conversation(line, user)
            return dict(operation=uuid4().hex, thread=row["id"], revision=row["revision"])

        call("inbox/control", user, payload() | dict(resume=False))
        call("inbox/reply", user, payload() | dict(body="Atendimento humano"))
        resume = payload() | dict(resume=True, reviewed=True)
        call("inbox/control", user, resume, 409)
        if stop != "resume":
            switch(line, user, "pause")
            assert conversation(line, user)["messages"][-1]["state"] == "held"
            run.flush_revocations()
            switch(line, user, stop)
            if stop == "request":
                permit(line, key, lab)
                assert run.activate(key)
                assert engine.process(key) == "idle"
            assert len(line.sent) == 1
            return
        assert engine.process(key) == "accepted"
        call("inbox/control", user, payload() | dict(resume=True, reviewed=True))
        model.say("Oi, vamos lá!")
        assert incoming(line, key, engine, "Outro assunto") == "accepted"
        assert json.loads(model.seen[-2]["input"])["previous"] == []
        assert len(line.sent) == 3


def test_pause_between_provider_acceptance_and_commit_preserves_receipt(line, monkeypatch):
    from rj_studio_ai.tribel import delivery

    with operating(line) as (key, user, admin, lab, run):
        model, engine = turn(line, run)
        model.say()
        original = delivery.Submission.record

        def close(tx, outcome, external):
            assert outcome == "accepted"
            switch(line, user, "pause")
            switch(line, user, "disconnect", 409)
            return original(tx, outcome, external)

        monkeypatch.setattr(delivery.Submission, "record", close)
        assert incoming(line, key, engine, "Olá") == "accepted"
        assert len(line.sent) == 1
        assert [e["state"] for e in conversation(line, user)["messages"]] == [
            "answered",
            "accepted",
        ]
        assert run.flush_revocations() == 1
        assert not lab.runtime.command(key, "status")["pending"]
        switch(line, user, "disconnect")


@pytest.mark.parametrize("phase", ["seen", "prepared", "renamed"])
def test_identity_correction_invalidates_confirmation_and_team_queue(line, phase):
    from uuid import uuid4

    with operating(line) as (key, user, _, lab, run):
        model, engine = turn(line, run)
        call = line.web.request
        line.emit(key, "Quero tirar uma dúvida.", peer="+5511000000000")
        row = conversation(line, user)
        call(
            "inbox/control",
            user,
            dict(thread=row["id"], revision=row["revision"], operation=uuid4().hex, resume=False),
        )

        def rename(name):
            person = call("crm", user)["customers"][0]
            call(
                "crm",
                user,
                dict(
                    op="profile",
                    key=uuid4().hex,
                    id=person["id"],
                    version=person["version"],
                    name=name,
                    verified=True,
                    threadRevision=person.get("threadRevision"),
                ),
            )

        if phase == "renamed":
            rename("Primeira Pessoa")
        row = conversation(line, user)
        form = dict(
            thread=row["id"],
            revision=row["revision"],
            operation=uuid4().hex,
            body="Confirmei a sua reserva.",
        )
        if phase != "seen":
            call("inbox/reply", user, form)
        before = conversation(line, user)
        rename("Titular Corrigida")
        if phase == "seen":
            call("inbox/reply", user, form, 409)
        else:
            assert engine.process(key) == "review"
        after = conversation(line, user)
        assert after["revision"] > before["revision"] and after["stamp"] != before["stamp"]
        assert after["mode"] == "human" and after["name"] == "Titular Corrigida"
        assert not line.sent and not model.seen


def test_team_eligibility_follows_pause_and_age(line):
    with operating(line) as (key, user, _, lab, run):
        from uuid import uuid4

        call = line.web.request
        line.emit(key, "Oi")
        row = conversation(line, user)
        call(
            "inbox/control",
            user,
            dict(thread=row["id"], revision=row["revision"], operation=uuid4().hex, resume=False),
        )
        before = conversation(line, user)
        assert before["canReply"] and not before["replyBlock"]
        with line.store.company(key, write=True) as db:
            db.execute("UPDATE whatsapp_threads SET last_inbound=now()-interval '1 day'")
        old = conversation(line, user)
        assert not old["canReply"] and old["replyBlock"] == "window"
        assert (
            call("inbox/" + row["id"] + "/pulse", user)["stamp"] == old["stamp"] != before["stamp"]
        )
        switch(line, user, "pause")
        paused = conversation(line, user)
        assert not paused["canReply"] and paused["replyBlock"] == "channel"
        assert not line.sent


def test_extreme_history_holds_only_this_thread_before_any_new_spend(line):
    with operating(line) as (key, user, _, lab, run):
        model, engine = turn(line, run)
        for _ in range(10):
            line.emit(key, text="🌷" * 1750)
        with line.store.company(key, write=True) as db:
            assert (
                db.execute("""UPDATE whatsapp_entries SET state='answered'
                WHERE state='queued'""").rowcount
                == 10
            )
        assert incoming(line, key, engine, "Quanto custa?") == "review"
        assert not model.seen and not line.sent
        current = lab.runtime.command(key, "status")
        assert current["active"] and not current["pending"] and current["committed"] == 0
        (thread,) = line.web.request("inbox", user)
        assert thread["mode"] == "human" and thread["reason"] == "model.context"
        model.say("Olá, como posso ajudar?")
        line.emit(key, peer="+15550003333")
        flush(line, key)
        assert engine.process(key) == "accepted" and len(line.sent) == 1
        assert line.sent[0]["to"] == "+15550003333"


@pytest.mark.parametrize("action,compete", [("slots", True), ("book", True), ("slots", False)])
def test_availability_is_still_current_after_last_authority_grant(
    line, monkeypatch, action, compete
):
    from tribel_lab import visit

    with operating(line) as (key, user, _, lab, run):
        model, engine = turn(line, run)
        call = line.web.request
        pro = call("agenda", user)["staff"][0]["id"]
        other = visit(user, line.web, pro, at=540 if compete else 900)
        model.plan(
            action,
            day=other["day"],
            name="Lua Monte",
            items=[dict(staff="p1", service="s1", start=540 if action == "slots" else 480)],
        )
        words = "A primeira opção para amanhã é às 9h com a Lia. Funciona para você?"
        model.write(words)
        actual = lab.runtime.consume
        inserted = []

        def gate(grant, claim):
            actual(grant, claim)
            if claim.kind == "send":
                inserted.append(call("agenda", user, other)["result"]["id"])

        monkeypatch.setattr(lab.runtime, "consume", gate)
        outcome = incoming(line, key, engine, "Queria amanhã de manhã, o que tem disponível?")
        assert len(model.seen) == 3 and not model.actions
        assert "09:00" in model.seen[1]["input"]
        assert len(inserted) == 1
        assert [r["id"] for r in call("agenda", user)["visits"]] == inserted
        assert outcome == ("review" if compete else "accepted")
        thread = conversation(line, user)
        if compete:
            assert not line.sent and thread["mode"] == "human"
            assert thread["reason"] == "delivery.not_started"
            assert [r["state"] for r in thread["messages"]] == ["held", "held"]
        else:
            assert thread["mode"] == "auto"
            assert [r["text"]["body"] for r in line.sent] == [words]
        assert engine.process(key) == "idle"
        state = lab.runtime.command(key, "status")
        assert state["active"] and not state["pending"]


@pytest.mark.parametrize("race", ["competing", "original", "same-facts"])
def test_last_authority_grant_rechecks_alternatives_for_existing_visit(line, monkeypatch, race):
    from tribel_lab import visit

    with operating(line) as (key, user, _, lab, run):
        model, engine = turn(line, run)
        tomorrow = booking(line, key, user, model, engine)
        line.emit(key, kind="message.updated", identity=line.last, changes={"status": "read"})
        model.write("Confirmado o seu horário de amanhã às 9h.")
        assert incoming(line, key, engine, "Sim") == "accepted"
        call = line.web.request
        old = call("agenda", user)
        before = old["visits"][0]
        other = visit(user, line.web, old["staff"][0]["id"])
        other["day"] = (tomorrow + timedelta(days=1)).isoformat()
        model.plan(
            "move", day=other["day"], visit="v1", items=[dict(staff="p1", service="s1", start=480)]
        )
        model.write("Sua visita de amanhã às 9h pode passar para depois de amanhã às 9h?")
        actual = lab.runtime.consume

        def gate(grant, claim):
            actual(grant, claim)
            if claim.kind == "send":
                if race != "competing":
                    other.update(
                        day=before["day"],
                        id=before["id"],
                        version=before["version"],
                        customer=before["customer"],
                        sender=before["sender"],
                        status=before["status"],
                        note="Alteração da equipe",
                    )
                    if race == "original":
                        other["items"][0]["start"] = 660
                call("agenda", user, other)

        monkeypatch.setattr(lab.runtime, "consume", gate)
        assert incoming(line, key, engine, "Pode trocar para depois de amanhã às 8h?") == "review"
        assert "09:00" in model.seen[-2]["input"] and not model.actions
        assert len(line.sent) == 2
        assert conversation(line, user)["reason"] == "delivery.not_started"
        visits = call("agenda", user)["visits"]
        if race == "competing":
            assert len(visits) == 2 and before in visits
        else:
            assert len(visits) == 1 and visits[0]["id"] == before["id"]
            assert visits[0]["version"] == before["version"] + 1
            assert visits[0]["start"] == (660 if race == "original" else 540)
        assert not lab.runtime.command(key, "status")["pending"]


def test_last_authority_grant_cannot_say_fully_booked_after_cancellation(line, monkeypatch):
    from uuid import uuid4

    from tribel_lab import visit

    with operating(line) as (key, user, _, lab, run):
        model, engine = turn(line, run)
        call = line.web.request
        data = call("agenda", user)
        other = visit(user, line.web, data["staff"][0]["id"], at=1020)
        other["day"] = (date.fromisoformat(data["today"]) + timedelta(days=366)).isoformat()
        row = call("agenda", user, other)["visits"][0]
        model.plan("slots", day=other["day"], items=[dict(staff="p1", service="s1", start=1020)])
        model.write("Não tenho esse horário disponível.")
        actual = lab.runtime.consume

        def gate(grant, claim):
            actual(grant, claim)
            if claim.kind == "send":
                call(
                    "agenda",
                    user,
                    dict(
                        op="status",
                        key=uuid4().hex,
                        id=row["id"],
                        version=row["version"],
                        status="cancelled",
                    ),
                )

        monkeypatch.setattr(lab.runtime, "consume", gate)
        assert incoming(line, key, engine, "Quais os horários a partir das 17h?") == "review"
        assert "Não encontrei vaga" in model.seen[-2]["input"]
        assert not line.sent and not model.actions
        assert call("agenda", user)["visits"][0]["status"] == "cancelled"
        assert conversation(line, user)["reason"] == "delivery.not_started"
        assert not lab.runtime.command(key, "status")["pending"]


@pytest.mark.parametrize("expires", ["grant", "inbound"])
def test_window_must_survive_the_last_availability_read(line, monkeypatch, expires):
    from datetime import datetime

    from rj_studio_ai.tribel import activation, assistant, delivery, queue

    with operating(line) as (key, user, _, lab, run):
        model, engine = turn(line, run)
        data = line.web.request("agenda", user)
        next_day = (date.fromisoformat(data["today"]) + timedelta(days=1)).isoformat()
        model.plan("slots", day=next_day, items=[dict(staff="p1", service="s1", start=540)])
        model.write("Uma opção para amanhã é às 9h. Funciona?")
        consume = lab.runtime.consume
        plan = assistant.plan
        after = []
        advanced = []

        class Later(datetime):
            @classmethod
            def now(cls, tz=None):
                return super().now(tz) + timedelta(minutes=5)

        def gate(grant, claim):
            consume(grant, claim)
            if claim.kind == "send":
                after.append(grant)

        def stalled(*args, **kwargs):
            result = plan(*args, **kwargs)
            if after:
                advanced.append(True)
                if expires == "grant":
                    for module in [activation, delivery]:
                        patch.setattr(module, "now_ms", lambda: after[0].expires_ms)
                else:
                    patch.setattr(queue, "datetime", Later)
            return result

        with monkeypatch.context() as patch:
            patch.setattr(lab.runtime, "consume", gate)
            patch.setattr(assistant, "plan", stalled)
            outcome = incoming(line, key, engine, "O que tem amanhã?")
        assert advanced and outcome in {"paused", "review"}
        assert not line.sent and not model.actions
        assert conversation(line, user)["mode"] == "human"
        assert not lab.runtime.command(key, "status")["pending"]


def test_team_message_clock_is_checked_at_the_post_boundary(line, monkeypatch):
    from datetime import datetime
    from uuid import uuid4

    from rj_studio_ai.tribel import delivery, queue

    with operating(line) as (key, user, _, lab, run):
        model, engine = turn(line, run)
        call = line.web.request
        line.emit(key)
        t = conversation(line, user)
        form = dict(thread=t["id"], revision=t["revision"], operation=uuid4().hex, resume=False)
        manual = call("inbox/control", user, form)
        call(
            "inbox/reply",
            user,
            dict(
                thread=t["id"],
                operation=uuid4().hex,
                revision=manual["revision"],
                body="Resposta da equipe",
            ),
        )
        latest = delivery.message
        advanced = []

        class Later(datetime):
            @classmethod
            def now(cls, tz=None):
                return super().now(tz) + timedelta(hours=23, minutes=59)

        def delayed(run, s, task, prepared):
            msg = latest(run, s, task, prepared)
            if s.job["state"] == "submitting":
                advanced.append(True)
                patch.setattr(queue, "datetime", Later)
            return msg

        with monkeypatch.context() as patch:
            patch.setattr(delivery, "message", delayed)
            assert engine.process(key) == "review"
        assert advanced and not model.seen and not line.sent
        assert not lab.runtime.command(key, "status")["pending"]
        assert conversation(line, user)["reason"] == "delivery.not_started"


@pytest.mark.parametrize(
    "boundary", ["after_scene", "after_visit", "proposal", "contact", "after_proof"]
)
def test_expiry_after_review_cannot_persist_a_local_confirmation(line, monkeypatch, boundary):
    from datetime import datetime

    from rj_studio_ai.tribel import activation, assistant, queue

    with operating(line) as (key, user, _, lab, run):
        model, engine = turn(line, run)
        booking(line, key, user, model, engine)
        line.emit(key, kind="message.updated", identity=line.last, changes={"status": "read"})
        model.write("Confirmado!")
        original_scene = queue.scene
        evidence = queue.delivery_context
        execute = assistant.agenda.execute
        local = assistant.cases.local
        calls = []
        shifted = []

        class Later(datetime):
            @classmethod
            def now(cls, tz=None):
                return super().now(tz) + timedelta(minutes=5)

        def delayed_proof(s):
            result = evidence(s)
            if len(calls) == 2 and boundary == "after_proof":
                patch.setattr(assistant.cases, "local", lambda v: local(v) + timedelta(minutes=11))
                shifted.append(boundary)
            return result

        def current(s):
            result = original_scene(s)
            calls.append(s.grant.expires_ms)
            if len(calls) == 2 and boundary == "after_scene":
                patch.setattr(activation, "now_ms", lambda: calls[-1])
                shifted.append(boundary)
            return result

        def delayed(where, member, form, **kwargs):
            result = execute(where, member, form, **kwargs)
            if len(calls) == 2 and form["op"] == "visit":
                if boundary == "after_visit":
                    patch.setattr(activation, "now_ms", lambda: calls[-1])
                elif boundary == "contact":
                    patch.setattr(queue, "datetime", Later)
                elif boundary == "proposal":
                    patch.setattr(
                        assistant.cases, "local", lambda v: local(v) + timedelta(minutes=11)
                    )
                if boundary != "after_proof":
                    shifted.append(boundary)
            return result

        with monkeypatch.context() as patch:
            patch.setattr(queue, "delivery_context", delayed_proof)
            patch.setattr(queue, "scene", current)
            patch.setattr(assistant.agenda, "execute", delayed)
            outcome = incoming(line, key, engine, "Sim")
        assert shifted and not model.actions
        original = line.web.request("agenda", user)
        assert not original["visits"] and not original["customers"]
        assert outcome in {"review", "paused"} and len(line.sent) == 1
        with line.store.company(key) as db:
            assert db.execute("""SELECT count(*) FROM whatsapp_jobs
                WHERE effect IS NOT NULL
                OR state IN ('prepared','working','submitting')""").fetchone() == (0,)
            assert not db.execute(
                """SELECT 1 FROM company_events WHERE event='assistant.book'"""
            ).fetchone()
        assert not lab.runtime.command(key, "status")["pending"]


def test_response_groups_use_actions_even_when_customer_declines(line):
    with operating(line) as (key, user, admin, lab, run):
        model, engine = turn(line, run)
        booking(line, key, user, model, engine)
        line.emit(key, kind="message.updated", identity=line.last, changes={"status": "read"})
        model.write("Tudo bem, não reservei esse horário.")
        assert incoming(line, key, engine, "Não") == "accepted"
        line.emit(key, kind="message.updated", identity=line.last, changes={"status": "read"})
        model.plan("price", service="s1")
        model.write("A avaliação custa R$ 120,00.")
        assert incoming(line, key, engine, "Quanto custa a avaliação mesmo?") == "accepted"
        assert len(model.seen) == 8 and not model.actions
        assert not line.web.request("agenda", user)["visits"]
        service = line.web.request("reports", user)["service"]
        assert service["sample"] == 3
        assert {k: v["sample"] for k, v in service["by_class"].items()} == {
            "information": 1,
            "request": 1,
            "decision": 1,
        }
        assert (
            sum(x["under_eight_seconds"] for x in service["by_class"].values())
            == service["under_eight_seconds"]
        )
        assert "avaliação" not in str(service)


def test_explicit_stop_across_adjacent_events_precedes_the_first_call(line):
    with operating(line) as (key, user, _, lab, run):
        model, engine = turn(line, run)
        for text in ("Oi\nNão quero", "mais", "receber", "suas mensagens.\nObrigada."):
            line.emit(key, text)
        assert conversation(line, user)["mode"] == "stopped"
        flush(line, key)
        assert engine.process(key) == "idle"
        assert not line.sent and not model.seen
        with line.store.company(key) as db:
            assert db.execute(
                "SELECT count(*) FROM whatsapp_entries WHERE actor='peer' AND state='held'"
            ).fetchone() == (4,)
        assert not lab.runtime.command(key, "status")["pending"]
