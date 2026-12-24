"""Adversarial turns at the delivery, CRM and persistent booking boundaries."""

import os
import secrets

import pytest

pytest.importorskip("psycopg")
from test_agenda_chat import Reception
from test_agenda_pg import client, post

from rj_studio_ai.livia_pg import agenda_chat as chat
from rj_studio_ai.livia_pg import crm_leads

pg = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="disposable PG only")
claims = [dict(references=["agenda_proof"])]
services = [dict(name=n, id=n.lower()) for n in ("Corte", "Escova", "Luzes")]


@pytest.mark.parametrize(
    "text,wanted",
    [
        ("quero luzes, escova nao", ["luzes"]),
        ("corte nao, quero so escova", ["escova"]),
        ("corte talvez, quero luzes", ["luzes"]),
        ("quero corte e escova nao sei ainda", ["corte"]),
        ("nao quero escova nem corte, so luzes", ["luzes"]),
        ("quero luzes e corte, talvez escova", ["luzes", "corte"]),
        ("quero corte, mas nao agora", ["corte"]),
        ("quero luzes, escova e corte nao quero", ["luzes"]),
        ("quero corte e nao escova", ["corte"]),
        ("escova nao quero e corte sim", ["corte"]),
        ("quero luzes, corte quem sabe", ["luzes"]),
        ("escova nao tenho certeza. corte sim", ["corte"]),
    ],
)
def test_scoped_interest(text, wanted):
    assert [s["id"] for s in crm_leads.interests(text, services)] == wanted


def test_beginning_only():
    action = dict(op="visit", items=[dict(start=840, staff="a"), dict(start=780, staff="b")])
    for command in (action, dict(action, id="existing")):
        for later in ("pode reservar as 14h", "pode remarcar as 14h", "14h", "14h com bia"):
            assert not chat._matching_choices(
                later, [command], dict(staff=[dict(id="a", name="Bia")])
            )
        assert chat._matching_choices("13h", [command], dict(staff=[])) == [command]


def setup(root, c, password):
    desk = Reception(c)
    desk.setup(root, password)
    extra = [
        dict(id="esc", name="Escova", minutes=60, cents=6500),
        dict(id="luz", name="Luzes", minutes=90, cents=32000),
    ]
    post(
        c,
        "staff",
        name="Mara Rosa",
        start=480,
        end=1140,
        days=list(range(1, 8)),
        skills=[dict(service=s["id"], minutes=s["minutes"]) for s in extra],
        newServices=extra,
    )
    return desk


@pg
def test_combined_restart_and_move(tmp_path):
    root = tmp_path / "visit"
    password = secrets.token_urlsafe(20)
    with client(root) as c:
        d = setup(root, c, password)
        ref, _ = d.send("Me chamo Alina Ramos")
        _, offer = d.send("Escova e corte amanhã às 13h", ref)
        print("oferta", offer)
        assert "13h00" in offer and "14h00" in offer
        _, reply = d.send("Pode reservar às 14h", ref)
        print("depois", reply, [(v["start"], v["version"]) for v in d.agenda()["visits"]])
        assert not d.agenda()["visits"] and "13h" in reply
        with d.store._connect() as db:
            assert db.execute(
                "SELECT count(*) FROM agenda_receipts WHERE operation LIKE 'agenda:%:visit'"
            ).fetchone() == (0,)
    with client(root) as c:
        d = Reception(c)
        d.login("recepcao@local.test", password)
        d.store = next(iter(c.app.state.pumps.values())).store
        for _ in range(2):
            d.send("Pode reservar às 13h", ref)
        assert receipt_actions(d) == ["book", "book"]
        (visit,) = d.agenda()["visits"]
        assert [i["start"] for i in visit["items"]] == [780, 840]
        d.send("Quero remarcar para amanhã às 16h", ref)
        _, reply = d.send("Pode remarcar às 17h", ref)
        assert d.agenda()["visits"] == [visit] and "16h" in reply
        for _ in range(2):
            d.send("Pode remarcar às 16h", ref)
        assert receipt_actions(d) == ["book", "book", "reschedule", "reschedule"]
        (moved,) = d.agenda()["visits"]
        assert moved["id"] == visit["id"] and moved["version"] == 2
        assert [i["start"] for i in moved["items"]] == [960, 1020]
        with next(iter(c.app.state.pumps.values())).store._connect() as db:
            assert db.execute(
                "SELECT count(*) FROM agenda_receipts WHERE operation LIKE 'agenda:%:visit'"
            ).fetchone() == (2,)


@pg
def test_interest_and_return(tmp_path):
    root = tmp_path / "crm"
    with client(root) as c:
        d = setup(root, c, secrets.token_urlsafe(20))
        for text, wanted in [
            ("Quero luzes, escova não", "Luzes"),
            ("Corte não, quero só escova", "Escova"),
            ("Quero corte, luzes talvez", "Corte"),
        ]:
            ref, _ = d.send(text + ". Me chama amanhã")
            queue = d.state()["queue"]
            card = next(p for p in queue["crm"]["customers"] if p["conversation"] == ref)
            tasks = [
                t for t in queue["items"] if t["customer"] == card["id"] and t["status"] == "open"
            ]
            print(text, [(lead["name"], lead["stage"]) for lead in card["leads"]], len(tasks))
            assert [(lead["name"], lead["stage"]) for lead in card["leads"]] == [
                (wanted, "requested")
            ]
            assert len(tasks) == 1 and tasks[0]["kind"] == "return"


@pg
def test_one_exact_offer(tmp_path):
    root = tmp_path / "one"
    with client(root) as c:
        d = setup(root, c, secrets.token_urlsafe(20))
        ref, reply = d.send("Corte amanhã às 14h com Helena?")
        with d.store._connect() as db:
            state = db.execute(
                "SELECT state FROM agenda_dialog ORDER BY inbound DESC LIMIT 1"
            ).fetchone()[0]
        proof = state["offer"]
        natural = "Tenho corte amanhã às 14h com a Helena. Quer reservar?"
        print(reply, chat.proof_error(proof, natural, claims))
        assert len(state["choices"]) == 1 and "14h15" not in reply
        assert chat.supported(proof, natural, claims)
        for wrong in ("15h", "14h ou 14h15", "14h30"):
            assert not chat.supported(proof, natural.replace("14h", wrong), claims)
        assert not chat.supported(proof, natural.replace("Helena", "Mara"), claims)
        assert not chat.supported(proof, natural.replace("amanhã", "hoje"), claims)
        d.send("Pode reservar às 14h15", ref)
        assert not d.agenda()["visits"]


def test_continuation_retrieves_customer_source_not_an_echo():
    from rj_studio_ai.livia_pg import memory

    anchor = "lembra do esmalte que usei na manicure?"
    history = [dict(role="user", content=anchor), dict(role="assistant", content="Vermelho")]
    assert memory._episode_query("Quero algo parecido mas mais claro", history) == anchor
    assert not memory._episode_query("só queria saber mesmo", history)
    assert not memory._episode_query("preciso pagar antes de ir?", history)
    assert not chat._repeated_service("vou pensar mais um pouco", services)
    assert crm_leads.callback("nao quero corte. me chama amanha")
    assert not crm_leads.callback("nao me chama amanha")
    assert not memory._episode_query("mais claro", history[1:])
    assert memory._episode_query("qual foi o penteado que fiz?", history) != anchor


def test_agreement_checks_terms_instead_of_layout():
    from rj_studio_ai.livia_pg.visible_visit import visible

    options = [
        dict(
            day="2027-01-05",
            stages=[
                dict(at="13h00", professional="Sofia Silva"),
                dict(at="14h00", professional="Eva Luz"),
            ],
        )
    ]

    def valid(text):
        return visible(text, "2027-01-04", "Escova + Corte", options, clarification=True)

    assert valid("a escova com a sofia é às 13h, o corte às 14h com eva. consegue vir às 13h?")
    assert valid("amanha escova 13h00 com sofia e corte 14:00 com eva")
    for wrong in (
        "escova 13h com sofia e corte 14h com eva. venha as 14h",
        "corte 13h com sofia e escova 14h com eva",
        "escova 13h com eva e corte 14h com sofia",
        "escova 13h com sofia ou corte 15h com eva",
    ):
        assert not valid(wrong)


def test_scope_of_beneficiaries_and_quotes():
    for text in (
        "quanto sai corte e escova juntos?",
        "ficou pra que horas mesmo?",
        "so pra tirar as pontas, quanto fica o corte?",
    ):
        assert not chat._third_party(text, services)
        assert chat._third_party(text + " pra joana", services)
    assert chat._third_party("minha irma quer corte e escova juntos", services)
    prices = [dict(name="Corte", price="R$ 90,00"), dict(name="Escova", price="R$ 65,00")]
    proof = dict(kind="price", prices=prices)
    assert chat.supported(proof, "Fica R$ 155.", claims)
    assert not chat.supported(proof, "Fica R$ 145.", claims)
    assert crm_leads.quoted_in("Dá R$ 155", dict(prices[0], cents=9000), prices)


@pg
def test_fragments_window_and_declined_service_do_not_reappear(tmp_path):
    root = tmp_path / "window"
    with client(root) as c:
        desk = setup(root, c, secrets.token_urlsafe(20))
        ref, _ = desk.send("Quero luzes, escova não")
        _, price = desk.send("Quanto fica?", ref)
        assert "320" in price and "65" not in price
        ref, _ = desk.send("Amanhã")
        desk.send("Depois das 15h", ref)
        _, options = desk.send("corte", ref)
        assert "15h00" not in options and "15h15" in options and "15h30" in options
        assert not desk.agenda()["visits"]
        ref, _ = desk.send("Corte amanhã às 18h45")
        with desk.store._connect() as db:
            state = db.execute(
                "SELECT state FROM agenda_dialog ORDER BY inbound DESC LIMIT 1"
            ).fetchone()[0]
        assert not state["offer"]["exact"] and len(state["choices"]) > 1
        desk.send("pode reservar às 18h45", ref)
        assert not desk.agenda()["visits"]


def test_luna_sees_next_action_without_grant_and_can_clarify_briefly():
    import json

    from rj_studio_ai.livia_pg import luna

    options = [
        dict(
            day="2027-01-05",
            stages=[
                dict(at="13h00", professional="Sofia Silva"),
                dict(at="14h00", professional="Eva Luz"),
            ],
        )
    ]
    proof = dict(
        kind="options",
        moving=True,
        unchanged_original=True,
        today="2027-01-04",
        service="Escova + Corte",
        options=options,
        clarify_start=True,
    )
    question = "A gente começa às 13h. Você consegue chegar nesse horário?"

    def call(purpose, wire):
        if purpose == "generation":
            return question, None
        e = json.loads(wire["input"][0]["content"])["evidence"]
        cap = e["sources"]["capabilities"]
        assert cap["operations"] == [] and cap["after_explicit_choice"] == "reschedule"
        return json.dumps(
            dict(
                company="salon",
                version="4",
                approved=True,
                claims=[
                    dict(
                        excerpt=1,
                        category="agenda",
                        references=["agenda_proof"],
                        reason="Início",
                        status="supported",
                    )
                ],
            )
        ), None

    result = luna.run_turn(
        company="salon",
        version="4",
        facts=dict(agenda_proof=proof),
        voice={},
        history=[],
        message="pode remarcar às 14h",
        call=call,
    )
    assert result["final"] == question and not result.get("appointment")
    for invalid in [
        question.replace("13h", "14h"),
        question + " Não consigo confirmar a reserva por aqui.",
        question + " Ou às 11h?",
        "Ok.",
    ]:
        assert not chat.supported(proof, invalid, claims)
    assert not chat.supported(dict(proof, clarify_start=False), question, claims)


def test_memory_and_booking_share_purpose_without_losing_another_person():
    from rj_studio_ai.livia_pg import memory_extract

    for body in ["tem o mesmo pra vender?", "pra que horas ficou?", "pra comprar o esmalte"]:
        assert not chat._third_party(body, services) and not memory_extract.ambiguous(body)
        mixed = body + " minha filha quer corte"
        assert chat._third_party(mixed, services) and memory_extract.ambiguous(mixed)


def test_absence_is_not_a_fourth_choice():
    proof = dict(
        kind="options",
        today="2026-12-23",
        service="Escova",
        not_found=dict(at="18h45", day="2026-12-24"),
        options=[
            dict(day="2026-12-25", stages=[dict(at=t, professional="Mara Rosa")])
            for t in ("08h00", "08h15", "08h30")
        ],
    )
    text = (
        "Não encontrei escova amanhã às 18h45. Tenho sexta, dia 25, às 8h, 8h15 ou 8h30 com Mara."
    )
    assert chat.supported(proof, text, claims)
    for wrong in (
        text.replace("Não encontrei", "Tenho"),
        text.replace("8h15", "8h45"),
        text.replace("25", "26"),
        text.replace("amanhã", "hoje"),
        text.replace("8h15 ou ", ""),
    ):
        assert not chat.supported(proof, wrong, claims)


def receipt_actions(desk):
    with desk.store._connect() as db:
        return sorted(
            row[0]
            for row in db.execute(
                """SELECT details::jsonb->'evidence'->'agenda_proof'->>'completed'
                   FROM private_turns WHERE
                   details::jsonb->'evidence'->'agenda_proof'->>'kind'='receipt'"""
            )
        )


def test_committed_move_reaches_auditor_without_authority_or_internal_keys():
    import json

    from rj_studio_ai.livia_pg import luna

    proof = dict(
        kind="receipt",
        saved=dict(id="private-row", version=2),
        completed="reschedule",
        today="2026-12-23",
        service="Escova + Corte",
        cancelled=False,
        slot=dict(
            day="2026-12-24",
            stages=[
                dict(at="14h00", professional="Mara Rosa"),
                dict(at="15h00", professional="Helena Lima"),
            ],
        ),
    )
    answer = (
        "Remarcado pra amanhã, quinta: escova às 14h com Mara Rosa e corte às 15h com Helena Lima."
    )

    def call(purpose, wire):
        assert "private-row" not in json.dumps(wire)
        if purpose == "generation":
            return answer, None
        sources = json.loads(wire["input"][0]["content"])["evidence"]["sources"]
        assert sources["agenda_proof"]["completed"] == "reschedule"
        assert sources["capabilities"]["operations"] == []
        assert "after_explicit_choice" not in sources["capabilities"]
        return json.dumps(
            dict(
                company="salon",
                version="4",
                approved=True,
                claims=[
                    dict(
                        excerpt=1,
                        category="agenda",
                        references=["agenda_proof"],
                        reason="Remarcação gravada",
                        status="supported",
                    )
                ],
            )
        ), None

    result = luna.run_turn(
        company="salon",
        version="4",
        facts=dict(agenda_proof=proof),
        voice={},
        history=[],
        message="pode remarcar às 14h",
        call=call,
    )
    assert result["final"] == answer and not result.get("appointment")
    for completed in ["book", "confirm", "cancel", None]:
        assert not chat.supported(dict(proof, completed=completed), answer, claims)


def test_unsolicited_price_requires_delivered_verdict_and_unique_customer_interest():
    service = dict(id="luz", name="Luzes", price="R$ 320,00", cents=32000)
    menu = [service, dict(id="esc", name="Escova", price="R$ 320,00", cents=32000)]
    body = "Só luzes então. O valor é R$ 320."
    fact = dict(name="Luzes", price=dict(kind="fixed", cents=32000))
    evidence = {"customer": "Quero luzes, escova não", "service:luz": fact}
    claim = dict(excerpt="O valor é R$ 320.", status="supported", references=["service:luz"])
    trace = dict(evidence=evidence, final=body, audit=dict(approved=True, claims=[claim]))
    assert crm_leads.voluntary_quote(trace, body, menu, evidence["customer"]) == [
        dict(name="Luzes", price="R$ 320,00")
    ]
    for changes in [
        dict(final=None),
        dict(reaudit=dict(approved=False)),
        dict(evidence=dict(evidence, customer="Luzes não, quero escova")),
        dict(evidence=dict(evidence, customer="Quero luzes e escova")),
        dict(audit=dict(approved=True, claims=[dict(claim, references=["service:esc"])])),
    ]:
        assert not crm_leads.voluntary_quote(
            dict(trace, **changes), body, menu, changes.get("evidence", evidence)["customer"]
        )
    assert not crm_leads.voluntary_quote(
        trace, body, [dict(service, cents=31000)], evidence["customer"]
    )


@pg
def test_voluntary_quote_in_accepted_delivery(tmp_path, monkeypatch):
    from rj_studio_ai.livia_pg import agenda_chat_double as double

    root = tmp_path / "price"
    with client(root) as c:
        desk = setup(root, c, secrets.token_urlsafe(20))
        audit = double.audit

        def checked(sample):
            verdict = audit(sample)
            verdict["claims"][0]["references"] = ["service:luz"]
            return verdict

        answer = "Só as luzes, então. O valor é R$ 320."
        monkeypatch.setattr(double, "answer", lambda proof, care: answer)
        monkeypatch.setattr(double, "audit", checked)
        ref, reply = desk.send("Quero luzes, escova não")
        assert reply == answer
        cards = desk.state()["queue"]["crm"]["customers"]
        (lead,) = next(p for p in cards if p["conversation"] == ref)["leads"]
        assert (lead["name"], lead["stage"], lead["cents"]) == ("Luzes", "quoted", 32000)
        assert not desk.agenda()["visits"]


@pytest.mark.parametrize(
    "text,expected",
    [
        ("Não quero corte ou escova", []),
        ("Queria pelo menos corte", ["corte"]),
        ("Sem pressa quero luzes", ["luzes"]),
        ("Não quero escova, corte ou luzes", []),
        ("Sem escova e corte, só luzes", ["luzes"]),
        ("Quero corte e nada de escova", ["corte"]),
        ("Quero luzes sem escova", ["luzes"]),
        ("Quero luzes, menos escova", ["luzes"]),
        ("Não quero corte, mas escova sim", ["escova"]),
        ("Não quero corte. Escova amanhã?", ["escova"]),
        ("Não quero corte, escova sim", ["escova"]),
        ("Quero corte e escova, mas desisti da escova", ["corte"]),
    ],
)
def test_coordinated_refusals(text, expected):
    assert [s["id"] for s in crm_leads.interests(text, services)] == expected


@pg
def test_exclusions_reach_availability_and_customer_can_retract(tmp_path):
    root = tmp_path / "scope"
    with client(root) as c:
        desk = setup(root, c, secrets.token_urlsafe(20))
        ref, offer = desk.send("Quero corte sem escova amanhã às 13h")
        assert "Corte" in offer and "Escova" not in offer
        _, price = desk.send("Quanto fica?", ref)
        assert "90" in price and "65" not in price
        assert not desk.agenda()["visits"]
        ref, _ = desk.send("Quero corte e escova. Me chama amanhã")

        def tasks():
            queue = desk.state()["queue"]
            card = next(p for p in queue["crm"]["customers"] if p["conversation"] == ref)
            return {p["name"]: p["stage"] for p in card["leads"]}, [
                t for t in queue["items"] if t["customer"] == card["id"] and t["status"] == "open"
            ]

        assert len(tasks()[1]) == 2
        desk.send("Escova não sei ainda", ref)
        assert len(tasks()[1]) == 2
        desk.send("Não quero mais escova", ref)
        stages, open_tasks = tasks()
        assert stages == {"Corte": "requested", "Escova": "lost"}
        assert len(open_tasks) == 1 and open_tasks[0]["kind"] == "return"
        desk.send("Obrigada", ref)
        assert len(tasks()[1]) == 1 and not desk.agenda()["visits"]


def test_withdrawal_requires_unqualified_customer_decision():
    for phrase in ["escova nao?", "nao quero escova hoje", "talvez", "escova nao sei ainda"]:
        assert not list(crm_leads.withdrawn(phrase, services))
    assert list(crm_leads.withdrawn("desisti da escova", services)) == ["escova"]
