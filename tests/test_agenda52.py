"""A whole appointment across turns via the reception API and disposable PostgreSQL."""

import json
import os
import secrets
from datetime import date, timedelta
from types import SimpleNamespace
from uuid import uuid4

import httpx
import pytest

pytest.importorskip("psycopg")
from test_agenda_chat import Reception
from test_agenda_pg import client, post
from test_luna_review52 import scripted_booking
from test_pg_pilot import salon as isolated_salon

from rj_studio_ai.livia_pg import agenda52
from rj_studio_ai.livia_pg.simulation import Simulator

salon = isolated_salon
pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="local PG only")

DIALOGUE = (
    "Quanto vocês cobram pra fazer pé e mão?",
    "Amanhã tem horário?",
    "As duas que pedi o preço",
    "De tarde, 15h.",
    "A primeira",
    "Confirmo, pode marcar. Sou Noemi Reis.",
)


def setup(c, root, password=None):
    d = Reception(c)
    d.setup(root, password or secrets.token_urlsafe(18))
    extra = [
        dict(id="f-23", name="Pedicure", minutes=45, cents=4500),
        dict(id="f-82", name="Manicure", minutes=30, cents=3000),
    ]
    post(
        c,
        "staff",
        name="Oriana Melo",
        start=480,
        end=1140,
        days=list(range(1, 8)),
        skills=[dict(service=s["id"], minutes=s["minutes"]) for s in extra],
        newServices=extra,
    )
    return d


SERVICES = ["f-23", "f-82"]


def event(kind, text, service=None, value=None):
    return dict(
        kind=kind,
        quote=text,
        subject="self",
        service=service,
        value=value,
        condition=None,
        when=None,
        field=None,
    )


def request(op, **args):
    return (
        dict(
            op=op,
            services=SERVICES,
            subject="self",
            day=None,
            start=None,
            weekday=None,
            earliest=None,
            latest=None,
            departure=None,
            staff=[],
            offsets=[],
            visit=None,
            name=None,
            consent=None,
            condition=None,
            offer=None,
        )
        | args
    )


def trace(d):
    with d.store._connect() as db:
        return db.execute(
            """SELECT t.details::jsonb,d.state,d.expires,t.inbound
            FROM private_turns t LEFT JOIN agenda_dialog d ON d.inbound=t.inbound
            ORDER BY t.inbound"""
        ).fetchall()


@pytest.fixture
def exchange(monkeypatch):
    """Inject plans at the provider boundary, never select a plan from message text."""
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    scenario = SimpleNamespace()

    def script(self, request):
        self.store.reserve()
        wire = json.loads(request.content)
        stage = wire["text"]["format"]["name"]
        data = json.loads(wire["input"][0]["content"])
        scenario.stages.append((stage, data))
        if stage == "reading52":
            answer = scenario.reading
        elif stage == "answer52":
            options = data.get("result", {}).get("options", [])
            answer = dict(
                message=scenario.reply,
                shown=[option["id"] for option in options[: scenario.present]],
            )
        else:
            assert stage == "audit52"
            accepted = scenario.authorized
            answer = dict(
                approved=accepted,
                authorized=accepted,
                coherent=True,
                contact=True,
                claims=[],
                issue=None if accepted else "Sem autorização atual",
                references=[k for k in ["customer", "result", "agenda", "prices"] if data.get(k)],
            )
            if "status_question" in wire["text"]["format"]["schema"]["properties"]:
                answer["status_question"] = "ask_" + data["result"]["options"][0]["action"]
        return self.response(json.dumps(scripted_booking(wire, answer)))

    monkeypatch.setattr(Simulator, "exchange", script)

    def send(
        d,
        text,
        ref=None,
        *,
        reply,
        job=None,
        events=None,
        groups=None,
        shown=None,
        present=1,
        refs=None,
        authorized=True,
        identity_review=False,
    ):
        scenario.reading = dict(
            refs=refs or ["customer"],
            events=events or [],
            groups=groups or [],
            agenda=job,
            message="" if job else reply,
            shown=shown or [],
        )
        scenario.reply = reply
        scenario.present = present
        scenario.stages = []
        scenario.authorized = authorized
        hold = identity_review or not authorized
        ref, answer = d.send(text, ref, hold=hold)
        row, state, expires, mid = trace(d)[-1]
        assert row["status"] == ("review" if hold else "approved"), row
        assert row["final"] == answer
        for _, data in scenario.stages:
            assert "saved" not in data.get("result", {})
            assert "command" not in json.dumps(data.get("agenda"))
        return SimpleNamespace(
            ref=ref,
            row=row,
            state=state,
            expires=expires,
            inbound=mid,
            context=scenario.stages[0][1]["agenda"],
            proof=row["evidence"]["agenda_proof"],
        )

    return send


def tomorrow(d):
    return (date.fromisoformat(d.agenda()["today"]) + timedelta(days=1)).isoformat()


def test_delivered_subset_survives_until_selection_without_granting_consent(tmp_path, exchange):
    root = tmp_path / "subset"
    with client(root) as c:
        d = setup(c, root)
        day = tomorrow(d)
        first = exchange(
            d,
            "Quais horários pra fazer as duas amanhã?",
            job=request("slots", day=day, earliest="09:00", latest="17:00"),
            reply="Consigo às 9h, às 13h ou às 17h.",
            present=3,
        )
        ids = first.state["shown"]
        assert len(ids) == 3
        subset = exchange(
            d,
            "E antes das quatro?",
            first.ref,
            reply="Das três, sobram as 9h e as 13h.",
            shown=ids[:2],
        )
        assert subset.state["retained"] == ids[2:]
        back = exchange(
            d,
            "Aquela no fim do dia termina que horas?",
            first.ref,
            reply="Das 17h às 18h15.",
            shown=ids[2:],
        )
        assert [o["id"] for o in back.context["offers"]] == ids
        assert back.context["last_shown"] == ids[:2]
        assert back.state["retained"] == ids[:2]
        assert first.expires == subset.expires == back.expires
        check = exchange(
            d,
            "Já tenho algo marcado?",
            first.ref,
            reply="Não há visita marcada.",
            job=request("list", services=[]),
        )
        assert check.context["last_shown"] == ids[2:]
        assert check.expires == first.expires and check.state["retained"] == ids
        end = exchange(d, "Obrigada, vou pensar.", first.ref, reply="Por nada!")
        assert [o["id"] for o in end.context["offers"]] == ids
        assert not end.context["last_shown"]
        assert end.expires == first.expires
        assert not d.agenda()["visits"]


def test_identity_survives_replacing_the_whole_offer(tmp_path, exchange):
    root = tmp_path / "identity"
    with client(root) as c:
        d = setup(c, root)
        day = tomorrow(d)
        name = "Raissa Lopes"
        text = f"Sou {name}. Tem como amanhã às 14h fazer os dois?"
        first = exchange(
            d,
            text,
            reply="Tenho às 14h.",
            events=[event("introduction", text, value=name)],
            job=request("slots", day=day, start="14:00"),
        )
        assert first.proof["identity_source"] == "current_introduction"
        assert not first.proof["needs_name"]
        later = exchange(
            d,
            "Prefiro duas horas depois. Ainda só conferindo.",
            first.ref,
            reply="Às 16h também dá.",
            job=request("slots", day=day, start="16:00"),
        )
        assert later.context["identity"] == dict(
            full_name_on_file=True, name_required=False, source="declared_contact"
        )
        assert name not in json.dumps(later.context)
        assert not later.proof["needs_name"] and not d.agenda()["visits"]
        go = "Esse novo horário serve, marca pra mim."
        saved = exchange(
            d,
            go,
            first.ref,
            reply="Reservado às 16h.",
            job=request("book", consent=go, offer=later.state["shown"][0]),
        )
        assert [o["id"] for o in saved.context["offers"]] == later.state["shown"]
        assert saved.context["identity"] == later.context["identity"]
        assert saved.proof["completed"] == "book"
        (visit,) = d.agenda()["visits"]
        assert visit["start"] == 960 and d.agenda()["customers"][0]["name"] == name


def test_windows_span_distinct_arrivals_without_loosening_constraints(tmp_path, exchange):
    root = tmp_path / "window"
    with client(root) as c:
        d = setup(c, root)
        day = tomorrow(d)
        post(
            c,
            "staff",
            name="Diana Abreu",
            start=480,
            end=1140,
            days=list(range(1, 8)),
            skills=[dict(service="f-23", minutes=45)],
        )
        first = exchange(
            d,
            "Tenho a tarde livre amanhã pro pé.",
            reply="Consigo a partir das 12h.",
            job=request("slots", day=day, services=["f-23"], earliest="12:00", latest="18:15"),
        )
        options = first.proof["options"]
        early, middle, late = [o["stages"][0]["at"] for o in options]
        assert early == "12:00" and late == "18:15"
        assert middle in {"15:00", "15:15"}  # Either quarter adjacent to the midpoint.
        assert all(o["day"] == day for o in options)
        assert options[-1]["finish"] == "19:00"
        pro = next(t["id"] for t in first.context["team"] if t["name"] == "Oriana Melo")
        window = exchange(
            d,
            "E as duas com a Oriana, saindo até 17h15?",
            first.ref,
            reply="Dá às 12h com a Oriana.",
            job=request(
                "slots",
                day=day,
                earliest="12:00",
                latest="18:00",
                staff=[pro, pro],
                departure="17:15",
            ),
        )
        options = window.proof["options"]
        assert [o["stages"][0]["at"] for o in options] == ["12:00", "14:00", "16:00"]
        assert all(s["professional"] == "Oriana Melo" for o in options for s in o["stages"])
        assert options[-1]["finish"] == "17:15"
        exact = exchange(
            d,
            "Dá pra chegar 13h25?",
            first.ref,
            reply="Sim, às 13h25.",
            job=request("slots", day=day, start="13:25", staff=[pro, pro], departure="17:15"),
        )
        (option,) = exact.proof["options"]
        assert exact.proof["exact"] and option["stages"][0]["at"] == "13:25"
        assert not d.agenda()["visits"]


def test_whole_visit(tmp_path, exchange):
    root = tmp_path / "full"
    with client(root) as c:
        d = setup(c, root)
        day = tomorrow(d)
        step = exchange(
            d,
            DIALOGUE[0],
            reply="Pedicure e manicure ficam em R$ 75,00 juntas.",
            events=[event("query", DIALOGUE[0], s) for s in SERVICES],
            groups=[SERVICES],
        )
        assert step.row["evidence"]["prices"][0]["total_cents"] == 7500
        ref = step.ref
        assert not d.agenda()["visits"]
        exchange(
            d,
            DIALOGUE[1],
            ref,
            reply="Quais períodos funcionam pra você amanhã?",
            refs=["h0", "h1", "customer"],
        )
        exchange(
            d, DIALOGUE[2], ref, reply="Sim, vou ver os dois juntos.", refs=["h0", "h1", "customer"]
        )
        step = exchange(
            d,
            DIALOGUE[3],
            ref,
            reply="Amanhã, com Oriana, [[etapas]].",
            job=request("slots", day=day, start="15:00", earliest="12:00", departure="17:00"),
            refs=["h0", "h1", "h2", "customer"],
        )
        assert step.proof["exact"]
        (option,) = step.proof["options"]
        assert option["finish"] == "16:15"
        assert [s["id"] for s in option["stages"]] == SERVICES
        assert step.state["shown"] == [option["id"]]
        chosen = exchange(
            d,
            DIALOGUE[4],
            ref,
            reply="Quer que eu reserve esse horário pra você?",
            shown=step.state["shown"],
        )
        assert chosen.context["offers"] == [option] and chosen.expires == step.expires
        assert not d.agenda()["visits"]
        name = "Noemi Reis"
        last = exchange(
            d,
            DIALOGUE[5],
            ref,
            reply="Confirmado amanhã às 15h com a Oriana.",
            job=request("book", name=name, consent=DIALOGUE[5], offer=option["id"]),
            events=[event("introduction", DIALOGUE[5], value=name)],
        )
        assert last.proof["completed"] == "book"
        (visit,) = d.agenda()["visits"]
        (customer,) = d.agenda()["customers"]
        assert customer["name"] == name and visit["customer"] == customer["id"]
        assert visit["day"] == day and visit["end"] == 975
        assert [i["start"] for i in visit["items"]] == [900, 945]
        assert [i["service"] for i in visit["items"]] == SERVICES
        assert last.proof["saved"] == {"id": visit["id"], "version": 1}
        assert sum(bool(r.get("quote")) for r, *_ in trace(d)) == 1
        assert all(r["audit"]["coherent"] for r, *_ in trace(d))
        assert last.row["reaudit"]["approved"]
        from rj_studio_ai.livia_pg.agenda_chat import current_delivery

        with d.store._connect() as db:
            assert db.execute(
                "SELECT count(*) FROM agenda_receipts WHERE operation LIKE 'agenda:%:visit'"
            ).fetchone() == (1,)
            with db._db.transaction(force_rollback=True):
                db.execute("UPDATE agenda_control SET revision=revision+1")
                db.execute(
                    "UPDATE agenda_dialog SET expires=clock_timestamp() WHERE inbound=?",
                    (last.inbound,),
                )
                # A receipt depends on the actual visit and customer versions.
                assert current_delivery(db, last.inbound)
        summary = exchange(d, "Até que horas?", ref, reply="Até as 16h15.")
        assert summary.proof["kind"] == "conversation" and not summary.row["shown"]
        with d.store._connect() as db:
            assert current_delivery(db, summary.inbound)
            with db._db.transaction(force_rollback=True):
                db.execute("UPDATE agenda_control SET revision=revision+1")
                assert not current_delivery(db, summary.inbound)


def test_registry_restart_and_appointment_lifecycle(tmp_path, exchange):
    root = tmp_path / "cycle"
    password = secrets.token_urlsafe(20)
    with client(root) as c:
        d = setup(c, root, password)
        day = tomorrow(d)
        greeting = "Aqui quem fala é Anita Vale."
        ref = exchange(
            d,
            greeting,
            reply="Oi, Anita!",
            events=[event("introduction", greeting, value="Anita Vale")],
        ).ref
        offer = exchange(
            d,
            "Dá pra fazer pedicure e manicure amanhã às duas?",
            ref,
            reply="Tenho as duas amanhã, começando às 14h com a Oriana.",
            job=request("slots", day=day, start="14:00"),
        )
        assert offer.context["identified"] and not offer.proof["needs_name"]
        interlude = exchange(d, "Quanto tempo fico aí?", ref, reply="Uma hora e quinze.")
        assert interlude.expires == offer.expires
        assert not interlude.state["shown"] and interlude.state["retained"] == offer.state["shown"]
        assert not d.agenda()["visits"]
    with client(root) as c:
        d = Reception(c)
        d.login("recepcao@local.test", password)
        d.store = next(iter(c.app.state.pumps.values())).store
        go = "Serve, pode deixar marcado."
        job = request("book", consent=go, offer=offer.state["shown"][0])
        saved = exchange(d, go, ref, reply="Confirmado às 14h!", job=job)
        assert saved.context["retained"] and saved.proof["completed"] == "book"
        # Recover the same committed proof at the tool boundary. Never execute a second time.
        assert (
            agenda52.execute(
                d.store,
                SimpleNamespace(inbound_message_id=saved.inbound),
                SimpleNamespace(body=go),
                lambda: True,
                agenda52.Request.model_validate(job),
                approved=True,
            )
            == saved.proof
        )
        (visit,) = d.agenda()["visits"]
        (customer,) = d.agenda()["customers"]
        assert customer["name"] == "Anita Vale"
        listing = exchange(
            d,
            "O que ficou agendado?",
            ref,
            reply="Pedicure e manicure amanhã, das 14h às 15h15.",
            job=request("list", services=[]),
        )
        (target,) = listing.proof["visits"]
        partial = exchange(
            d,
            "Muda só a manicure pra mais tarde?",
            ref,
            reply="O registro inclui os dois serviços. Quer mover os dois?",
            job=request("slots", services=["f-82"], day=day, start="16:00", visit=target["id"]),
        )
        assert partial.proof["kind"] == "scope" and d.agenda()["visits"] == [visit]
        move = exchange(
            d,
            "Tudo pra 16.",
            ref,
            reply="Às 16h dá com a mesma profissional. Quer trocar?",
            job=request("slots", day=day, start="16:00", visit=target["id"]),
        )
        assert move.proof["exact"] and d.agenda()["visits"] == [visit]
        change = "Isso, troca!"
        moved = exchange(
            d,
            change,
            ref,
            reply="Mudei os dois para as 16h.",
            job=request("reschedule", consent=change, offer=move.state["shown"][0]),
        )
        assert moved.proof["saved"] == dict(id=visit["id"], version=2)
        assert d.agenda()["visits"][0]["start"] == 960
        fresh = exchange(
            d,
            "Como ficou?",
            ref,
            reply="Os dois juntos, amanhã às 16h.",
            job=request("list", services=[]),
        )
        cancel = exchange(
            d,
            "Preciso cancelar mesmo",
            ref,
            reply="Cancelo a visita inteira de amanhã?",
            job=request("check_cancel", visit=fresh.proof["visits"][0]["id"]),
        )
        assert d.agenda()["visits"][0]["status"] == "confirmed"
        pro = next(t["id"] for t in cancel.context["team"] if "f-23" in t["minutes"])
        partial_stop = "Só uma parte."
        mismatch = exchange(
            d,
            partial_stop,
            ref,
            reply="Só posso cancelar os dois juntos.",
            job=request(
                "cancel", offer=cancel.state["shown"][0], consent=partial_stop, staff=[pro]
            ),
        )
        assert mismatch.proof["kind"] == "scope"
        assert d.agenda()["visits"][0]["version"] == 2
        stop = "Sim, cancela tudo."
        stopped = exchange(
            d,
            stop,
            ref,
            reply="Cancelei os dois.",
            job=request(
                "cancel",
                offer=cancel.state["shown"][0],
                consent=stop,
                staff=[pro, pro],
                departure="17:15",
            ),
        )
        assert stopped.proof["saved"] == dict(id=visit["id"], version=3)
        assert d.agenda()["visits"][0]["status"] == "cancelled"


def test_only_audited_delivered_selection_can_run(tmp_path, exchange):
    root = tmp_path / "race"
    with client(root) as c:
        d = setup(c, root)
        day = tomorrow(d)
        offer = exchange(
            d,
            "Amanhã depois das 14 pra fazer pé e mão, tem?",
            reply="Dá às 14h15.",
            job=request("slots", day=day, earliest="14:15"),
        )
        options = offer.proof["options"]
        assert len(options) == 3 and len(offer.state["shown"]) == 1
        ref = offer.ref
        body = "Pode sim. É Vera Aguiar."
        hidden = exchange(
            d,
            body,
            ref,
            reply="Vou conferir a disponibilidade.",
            job=request("book", offer=options[1]["id"], consent=body),
            events=[event("introduction", body, value="Vera Aguiar")],
        )
        assert hidden.proof["kind"] == "expired"
        assert hidden.context["offers"] == options[:1]
        for unsafe in [
            dict(subject="other"),
            dict(condition="se der"),
            dict(consent="Pode sim."),
            dict(start="15:00"),
            dict(services=["f-82"]),
            dict(op="cancel"),
        ]:
            attempt = request("book", consent=body, offer=options[0]["id"]) | unsafe
            step = exchange(d, body, ref, reply="Ainda não marquei.", job=attempt)
            assert step.proof["kind"] in {"not_authorized", "scope"}
        assert not d.agenda()["visits"] and not d.agenda()["customers"]
        # An operator takes the slot after delivery, before the next inbound.
        worker = next(t for t in d.agenda()["staff"] if t["name"] == "Oriana Melo")
        post(
            c,
            "visit",
            day=day,
            customer=dict(name="Lia Morais", phone="11000000003"),
            items=[dict(staff=worker["id"], start=855, service="f-23")],
        )
        raced = exchange(
            d,
            body,
            ref,
            reply="Essa vaga foi ocupada. Posso reservar os dois às 15h com a Oriana?",
            job=request("book", consent=body, offer=options[0]["id"]),
        )
        assert raced.proof["kind"] == "options" and raced.proof["conflict"]
        assert not raced.proof["exact"] and raced.proof["options"][0]["stages"][0]["at"] == "15:00"
        assert len(d.agenda()["visits"]) == 1
        (winner,) = d.agenda()["customers"]
        assert winner["name"] == "Lia Morais" and not winner["conversation"]
        with d.store._connect() as db:
            assert not db.execute(
                "SELECT 1 FROM agenda_receipts WHERE operation LIKE 'agenda:%'"
            ).fetchone()


def test_repeated_availability_expires_and_rechecks_occupation(tmp_path, exchange):
    from rj_studio_ai.livia_pg.agenda_chat import current_delivery

    root = tmp_path / "repeat"
    with client(root) as c:
        d = setup(c, root)
        day = tomorrow(d)
        offer = exchange(
            d,
            "Posso fazer as duas amanhã às duas?",
            reply="Sim, às 14h.",
            job=request("slots", day=day, start="14:00"),
        )
        shown = offer.state["shown"]
        again = exchange(d, "Qual mesmo?", offer.ref, reply="Amanhã às 14h.", shown=shown)
        assert again.expires == offer.expires
        assert again.proof["kind"] == "conversation"
        with d.store._connect() as db:
            assert current_delivery(db, again.inbound)
            with db._db.transaction(force_rollback=True):
                db.execute(
                    "UPDATE agenda_dialog SET expires=clock_timestamp() WHERE inbound=?",
                    (again.inbound,),
                )
                assert not current_delivery(db, again.inbound)
        worker = next(t for t in d.agenda()["staff"] if t["name"] == "Oriana Melo")
        post(
            c,
            "visit",
            day=day,
            customer=dict(name="Dora Luz", phone="11000000006"),
            items=[dict(staff=worker["id"], start=885, service="f-82")],
        )
        with d.store._connect() as db:
            assert not current_delivery(db, again.inbound)
        fresh = exchange(d, "Ainda tem?", offer.ref, reply="Vou consultar de novo.")
        assert not fresh.context["offers"]
        assert fresh.context["unavailable_offers"] == [
            dict(day=day, arrival="14:00", services=SERVICES)
        ]
        assert not fresh.context["last_shown"]
        assert len(d.agenda()["visits"]) == 1


@pytest.mark.skipif(os.getenv("LIVIA_WORKER_TEST") != "1", reason="local workerd only")
@pytest.mark.parametrize("salon", ["internal"], indirect=True)
def test_signed_contextual_booking(salon, monkeypatch):
    """Two signed submissions plus redelivery. Real local Worker and captured HTTP."""
    from test_luna_desk49 import api, configure
    from test_pg_pilot import A, drain
    from test_pg_pilot import post as webhook

    from rj_studio_ai.providers.openai import OpenAIReplyGenerator

    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")
    lab = salon
    configure(lab)
    api(
        lab,
        "agenda",
        op="staff",
        key=uuid4().hex,
        name="Sol Melo",
        start=540,
        end=1080,
        days=list(range(1, 8)),
        skills=[dict(service="svc-a", minutes=30)],
    )
    day = (date.fromisoformat(api(lab, "agenda")["today"]) + timedelta(days=1)).isoformat()
    inquiry = "Amanhã às 11 tem pra aparar?"
    approval = "Pode marcar pra mim. Aqui é Vitória Lins."
    phases = []
    offer = None

    def exchange(req):
        nonlocal offer
        wire = json.loads(req.content)
        data = json.loads(wire["input"][0]["content"])
        stage = wire["text"]["format"]["name"]
        phases.append(stage)
        if stage == "reading52":
            selection = data["agenda"]["offers"]
            if not offer:
                job = request("slots", services=["svc-a"], day=day, start="11:00")
                events = [event("interest", inquiry, "svc-a")]
            else:
                assert selection == [offer]
                job = request("book", services=["svc-a"], offer=offer["id"], consent=approval)
                events = [event("introduction", approval, value="Vitória Lins")]
            result = dict(
                message="", agenda=job, events=events, refs=["customer"], shown=[], groups=[]
            )
        elif stage == "audit52":
            result = dict(
                approved=True,
                authorized=True,
                contact=True,
                coherent=True,
                claims=[],
                references=[k for k in ["customer", "agenda", "result"] if data.get(k)],
                issue=None,
            )
        else:
            assert stage == "answer52"
            proof = data["result"]
            if offer is None:
                assert proof["kind"] == "options" and proof["exact"]
                (offer,) = proof["options"]
                result = dict(
                    message="A Sol tem corte às 11h amanhã. Quer que eu marque?",
                    shown=[offer["id"]],
                )
            else:
                assert proof["kind"] == "receipt" and "saved" not in proof
                result = dict(
                    message="Vitória, corte confirmado amanhã às 11h com a Sol.", shown=[]
                )
        data = Simulator.response(json.dumps(result)).json()
        data["usage"].update(input_tokens=500, output_tokens=60, total_tokens=560)
        return httpx.Response(200, json=data)

    lab.model.infer = OpenAIReplyGenerator(
        api_key="synthetic",
        client_factory=lambda: httpx.AsyncClient(transport=httpx.MockTransport(exchange)),
    ).infer
    for ix, body in enumerate([inquiry, approval], 1):
        uid = uuid4().hex
        assert webhook(lab, A, uid, body) == 204
        assert webhook(lab, A, uid, body) == 204
        drain(lab, 1)
        assert len(lab.sent) == ix, (phases, api(lab)["chats"])
        assert lab.sent[-1]["to"] == A
        assert webhook(lab, A, uid, body) == 204
        drain(lab, 1)
        assert len(api(lab, "agenda")["visits"]) == ix - 1
    assert phases == ["reading52", "audit52", "answer52", "audit52"] * 2
    (card,) = api(lab)["queue"]["crm"]["customers"]
    (visit,) = api(lab, "agenda")["visits"]
    assert visit["customer"] == card["id"] and card["name"] == "Vitória Lins"
    assert visit["start"] == 660 and visit["day"] == day and visit["version"] == 1
    with lab.state.store._connect() as db:
        assert db.execute(
            "SELECT count(*) FROM agenda_receipts WHERE operation LIKE 'agenda:%:visit'"
        ).fetchone() == (1,)


def test_calendar_and_authorization_boundaries(tmp_path, exchange, monkeypatch):
    """Distinct outcomes for a calendar mismatch, a failing tool, and a negative audit."""
    from fastapi import HTTPException

    root = tmp_path / "guards"
    with client(root) as c:
        d = setup(c, root)
        day = tomorrow(d)
        weekday = date.fromisoformat(day).isoweekday()
        mismatch = exchange(
            d,
            "Nesse dia da semana ou na data?",
            reply="Qual das duas vale?",
            job=request("slots", day=day, weekday=weekday % 7 + 1),
        )
        assert mismatch.proof == dict(kind="calendar_conflict", day=day, weekday=weekday)
        ref = mismatch.ref

        def failing(*args):
            raise HTTPException(503)

        with monkeypatch.context() as local:
            local.setattr(agenda52._Calendar, "slots", failing)
            problem = exchange(
                d,
                "A data.",
                ref,
                reply="Não consegui consultar a agenda agora.",
                job=request("slots", day=day),
            )
        assert problem.proof == dict(kind="unavailable")
        offered = exchange(
            d,
            "Pode ser das quatro em diante. Consigo 18h30?",
            ref,
            reply="Nesse horário não cabe. Consigo às 16h, com a Oriana.",
            job=request("slots", day=day, weekday=weekday, start="18:30", earliest="16:00"),
        )
        assert not offered.proof["exact"]
        assert all(slot["day"] == day for slot in offered.proof["options"])
        assert offered.proof["options"][0]["stages"][0]["at"] == "16:00"
        call = "Ficou ótimo, mas ainda vou ver. Sou Anita Vale."
        denial = exchange(
            d,
            call,
            ref,
            reply="",
            events=[event("introduction", call, value="Anita Vale")],
            job=request("book", consent=call, offer=offered.state["shown"][0]),
            authorized=False,
        )
        assert not denial.row["audit"]["authorized"] and denial.row["effects_denied"]
        assert not denial.row["reaudit"]["approved"] and not denial.row["final"]
        assert not d.agenda()["visits"] and not d.agenda()["customers"]


def test_identification_continues_one_choice_without_reassigning_it(tmp_path, exchange):
    root = tmp_path / "id"
    with client(root) as c:
        d = setup(c, root)
        day = tomorrow(d)
        proposed = exchange(
            d,
            "Pra amanhã, 10h pros dois?",
            reply="Encontrei com Oriana às 10h.",
            job=request("slots", day=day, start="10:00", subject="unknown"),
        )
        ref = proposed.ref
        (offer,) = proposed.state["shown"]
        go = "É pra mim, fico com esse. Pode reservar."
        pending = exchange(
            d,
            go,
            ref,
            reply="Me diz o seu nome completo?",
            job=request("book", consent=go, offer=offer),
        )
        assert pending.proof["kind"] == "need_name" and pending.expires == proposed.expires
        assert not d.agenda()["visits"]
        name = "Alice Flores"
        saved = exchange(
            d,
            name,
            ref,
            reply="Alice, confirmado amanhã às 10h.",
            job=request("book", consent=name, offer=offer),
            events=[event("introduction", name, value=name)],
        )
        assert saved.context["pending_name"] == offer and saved.proof["kind"] == "receipt"
        (visit,) = d.agenda()["visits"]
        other = exchange(
            d,
            "E depois de amanhã às 14h?",
            ref,
            reply="Consigo às 14h com a Oriana.",
            job=request(
                "slots",
                day=(date.fromisoformat(day) + timedelta(days=1)).isoformat(),
                start="14:00",
            ),
        )
        body = "Agora sou a Vera Luz, marca pra mim."
        # No name in the tool request. The current self-identification still blocks a write.
        review = exchange(
            d,
            body,
            ref,
            reply="Vou conferir o cadastro.",
            identity_review=True,
            job=request("book", consent=body, offer=other.state["shown"][0]),
            events=[event("introduction", body, value="Vera Luz")],
        )
        assert review.proof["kind"] == "identity_review"
        assert d.agenda()["visits"] == [visit] and d.agenda()["customers"][0]["name"] == name


def test_prior_display_is_context_only_after_identification(tmp_path, exchange):
    root = tmp_path / "display"
    with client(root) as c:
        d = setup(c, root)
        first = exchange(
            d,
            "Quais as opções de amanhã?",
            job=request("slots", day=tomorrow(d), earliest="09:00", latest="17:00"),
            reply="Tenho às 9h, 13h ou 17h.",
            present=3,
        )
        ids = first.state["shown"]
        assert len(ids) == 3
        exchange(
            d, "Gostei do do meio.", first.ref, reply="O segundo? Qual seu nome?", shown=ids[1:2]
        )
        name = "Lia Monteiro"
        exchange(
            d,
            name,
            first.ref,
            reply="Posso agendar?",
            events=[event("introduction", name, value=name)],
        )
        wait = exchange(d, "Vou decidir mais tarde.", first.ref, reply="Tudo bem.")
        assert wait.context["last_shown"] == []
        assert wait.context["prior_display"] == ids[1:2]
        assert wait.expires == first.expires
        assert not d.agenda()["visits"]
        consent = "Mudei de ideia, reserve o primeiro para mim."
        saved = exchange(
            d,
            consent,
            first.ref,
            job=request("book", consent=consent, offer=ids[0], services=[]),
            reply="Reservado.",
        )
        assert saved.context["prior_display"] == ids[1:2]
        assert saved.proof["completed"] == "book"
        assert len(d.agenda()["visits"]) == 1
        assert d.agenda()["visits"][0]["start"] == 540
        after = exchange(d, "Obrigada", first.ref, reply="Até lá!")
        assert not after.context["prior_display"]
