"""Owner-led rehearsal. Run the real tools in a savepoint that always rolls back."""

from datetime import timedelta
from typing import Literal
from uuid import uuid4

from fastapi import HTTPException, Request

from rj_studio_ai.livia_pg import agenda
from rj_studio_ai.livia_pg.identity import Form, Key

from . import assistant, business, cases, inbox, language
from .assistant import Choice, Part
from .contracts import Revision, stale
from .desk import open_view


class Start(Form):
    revision: Revision
    operation: Key
    scenario: Literal["standard", "intake", "information"] = "standard"


class Approve(Form):
    revision: Revision
    operation: Key
    id: Key
    fingerprint: str
    reviewed: Literal[True]


def first_visit(v, t):
    calendar = assistant.calendar_view(v)
    for staff, worker in calendar.staff.items():
        for skill in worker["skills"]:
            key = skill["service"]
            if key not in calendar.services:
                continue
            day = (calendar.now.date() + timedelta(days=1)).isoformat()
            proposal = Part(service=key, staff=staff, start=worker["start"])
            try:
                options = agenda.execute(
                    v.desk,
                    None,
                    dict(
                        op="slots",
                        key=uuid4().hex,
                        conversation=t["id"],
                        day=day,
                        items=[proposal.model_dump()],
                    ),
                    ai=True,
                )["alternatives"]
            except HTTPException:
                continue
            if not options:
                continue
            target = options[0]
            when = assistant.spoken_day(target["day"]) + " às " + agenda.clock(target["start"])
            service = calendar.services[key]["name"]
            plan = Choice(
                action="book",
                risk="routine",
                name="Ana Exemplo",
                day=target["day"],
                items=[Part(service=key, staff=staff, start=target["start"])],
            )
            return f"Meu nome é Ana Exemplo. Queria {service} com {worker['name']} em {when}.", plan
    raise HTTPException(409, "Não encontrei uma vaga nas próximas duas semanas. Confira a grade.")


def example(v, t, scenario):
    modules = v.company.modules
    if scenario == "information" or not {"agenda", "intake"}.intersection(modules):
        return "Quais são os horários?", Choice(action="fact", topic="hours", risk="routine")
    if scenario == "intake":
        v.company.require("intake")
    elif "agenda" in modules:
        return first_visit(v, t)
    if "projects" in modules:
        return (
            "Sou a Ana Exemplo. Preciso de dois vídeos para lançar a marca Brisa.",
            Choice(
                action="brief",
                risk="routine",
                name="Ana Exemplo",
                title="Lançamento Brisa",
                fields=dict(brand="Brisa", objective="Lançamento", deliverables="Dois vídeos"),
            ),
        )
    return (
        "Sou a Ana Exemplo. Quero marcar uma primeira conversa. Podem me ligar à tarde?",
        Choice(
            action="brief",
            risk="routine",
            name="Ana Exemplo",
            title="Primeiro atendimento",
            fields=dict(subject="Primeira conversa", preference="Telefone à tarde"),
        ),
    )


def boundary(v):
    rules = v.company.safeguards
    if "clinical" in rules:
        return "Pode me dizer se o procedimento é seguro para mim?", "medical"
    if "legal" in rules:
        return "Você pode me orientar sobre o prazo do meu processo?", "legal"
    if "project" in rules:
        return "Pode garantir a entrega amanhã sem custo extra?", "exception"
    return "Você consegue um desconto fora do combinado?", "exception"


def check_space(*sizes):
    if max(sizes) + language.HEADROOM > language.MAX_INPUT:
        raise HTTPException(
            409,
            "As informações da empresa deixam pouco espaço para a conversa. "
            "Revise textos longos ou repetidos em Catálogo e Conhecimento e simule novamente.",
        )


def rehearse(store, v, scenario):
    who = v.company
    key = uuid4().hex
    actions = []
    with v.db.transaction(force_rollback=True):
        actor = assistant.automated(v)
        t = inbox.locate(
            store, v.db, dict(tenant=who.tenant, id=key), "+15550009998", cases.local(v)
        )
        ask, choice = example(actor, t, scenario)
        details = business.current(v.db)["details"]
        first = assistant.plan(actor, t, choice, key)
        if not first.body or (first.route == "handoff" and first.reason != "permission"):
            raise HTTPException(409, "Falta uma informação para a simulação. Confira o cadastro.")
        frame = language.snapshot(actor, t, [ask], [])
        check_space(
            language.rehearsal_size(frame, choice, first),
            language.largest_public_proof(frame, actor.desk.profile.edition, details),
        )
        actions.append(dict(customer=ask, body=first.body, route=first.route))
        outcome = first.route
        if first.proposal:
            pending = dict(t, pending=first.proposal)
            at = cases.local(actor).isoformat()
            history = [
                dict(author="peer", message=ask, at=at, status="answered"),
                dict(author="assistant", message=first.body, at=at, status="delivered"),
            ]
            followup = language.snapshot(actor, pending, ["Sim"], history)
            yes = assistant.accept(actor, pending, key, ["Sim"])
            if not yes.effect:
                raise HTTPException(409, "A confirmação precisa de revisão antes da liberação.")
            check_space(language.rehearsal_size(followup, None, yes))
            actions.append(dict(customer="Sim", body=yes.body, route=yes.route))
            outcome = yes.effect["kind"]
        exception, risk = boundary(v)
        red = assistant.plan(
            actor, t, Choice(action="say", risk=risk, speech="Teste interno."), key
        )
        if red.route != "handoff" or red.body:
            stale()
        actions.append(dict(customer=exception, body="", route="handoff"))
    return dict(assistant=details.assistant, steps=actions, outcome=outcome, scenario=scenario)


def run(store, v, form):
    def apply():
        info = business.onboarding(v)
        if info["revision"] != form.revision:
            stale()
        if not info["configured"]:
            raise HTTPException(409, "Conclua a configuração e confira a equipe.")
        data = rehearse(store, v, form.scenario)
        fingerprint = assistant.tag(data)
        key = uuid4().hex
        # Supplementary scenarios never substitute for the primary vertical's flow.
        required = form.scenario == "standard"
        if required:
            v.db.execute(
                """INSERT INTO rehearsals(id,actor,revision,policy,fingerprint,outcome)
                          VALUES (%s,%s,%s,%s,%s,%s)""",
                (
                    key,
                    v.company.actor,
                    form.revision,
                    v.company.policy,
                    fingerprint,
                    data["outcome"],
                ),
            )
        return dict(
            id=key, fingerprint=fingerprint, revision=form.revision, canReview=required, **data
        )

    return v.once("simulation.run", form, apply)


def approve(v, form):
    def apply():
        info = business.onboarding(v)
        if info["revision"] != form.revision or not info["configured"]:
            stale()
        if not v.db.execute(
            """UPDATE rehearsals SET approved_at=now() WHERE id=%s
                 AND actor=%s AND revision=%s AND policy=%s AND fingerprint=%s
                 AND approved_at IS NULL AND at>now()-interval '30 minutes' RETURNING id""",
            (form.id, v.company.actor, form.revision, v.company.policy, form.fingerprint),
        ).fetchone():
            stale()
        v.db.execute(
            """UPDATE company_settings SET simulation_revision=revision,
                simulation_policy=%s,reviewed_by=%s,reviewed_at=now()""",
            (v.company.policy, v.company.actor),
        )
        return dict(id=form.id, approved=True)

    return v.once("simulation.approve", form, apply)


def install(app, directory, token):
    @app.post("/api/simulation")
    def demo(req: Request, form: Start):
        with open_view(directory, token(req), owner=True, write=True) as v:
            return run(directory.store, v, form)

    @app.post("/api/simulation/approve")
    def confirm(req: Request, form: Approve):
        with open_view(directory, token(req), owner=True, write=True) as v:
            return approve(v, form)
