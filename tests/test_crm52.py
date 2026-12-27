"""#52. Feed decisions directly through the signed-ingress CRM and its real task projection."""

import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

pytest.importorskip("psycopg")
from test_agenda_chat import Reception
from test_agenda_pg import MANAGER, client, login
from test_agenda_pg import company as pg_company
from test_memory_pg import field, visit

from rj_studio_ai.domain import EventOrigin, InboundMessageReceived, ProviderEventMetadata
from rj_studio_ai.livia_pg import crm, crm52, crm_leads, crm_turn, memory, memory_extract

crm_company = pg_company
pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="isolated PG only")


def change(kind, service=None, **kwargs):
    return (
        dict(
            kind=kind,
            service=service,
            subject="self",
            when=None,
            condition=None,
            field=None,
            value=None,
        )
        | kwargs
    )


class Inbox:
    def __init__(self, store, desktop):
        self.store = store
        self.desk = desktop
        self.ref = None

    def receive(self, text, *events, history=(), **audit):
        now = datetime.now(UTC)
        key = uuid4().hex
        address = self.store.customer(self.ref)
        event = InboundMessageReceived(
            self.store.batching_provider,
            key,
            address,
            self.store.channel,
            text,
            metadata=ProviderEventMetadata(key, EventOrigin.CUSTOMER, now, message_occurred_at=now),
        )
        self.store.record_webhook_events(
            (event,), now=now, require_message_provenance=True, suppress_generation=True
        )
        with self.store._connect() as db:
            self.inbound, self.ref = db.execute(
                """SELECT m.id,i.opaque_id FROM messages m JOIN conversation_operation_ids i
                USING(conversation_id) WHERE m.provider_message_id=?""",
                (key,),
            ).fetchone()
            self.person = crm.person(db, self.ref)
        self.args = dict(
            facts={},
            message=text,
            history=[dict(role="user", content=m) for m in history],
            timestamps=[(now.date() - timedelta(days=1)).isoformat()] * len(history),
        )
        token = crm52.enrich(self.store, self.inbound, self.args)
        self.row = dict(
            status="approved",
            care_snapshot=token,
            audit=dict(approved=True, authorized=True, coherent=True, contact=True) | audit,
            events=[dict(quote=text) | e for e in events],
        )
        return self.row

    def apply(self):
        with self.store._connect() as db:
            crm52.reconcile(self.store, db, self.inbound, self.row)
        return self.row

    def turn(self, *args, **kwargs):
        self.receive(*args, **kwargs)
        return self.apply()

    def active(self):
        with self.store._connect() as db:
            return crm_leads.active(db, self.person)

    def callbacks(self):
        state = self.desk.state()["queue"]
        return sorted(
            task["due"]
            for task in state["items"]
            if task["status"] == "open"
            and task["kind"] == "return"
            and task["customer"] == self.person
        )


@pytest.fixture
def box(crm_company, monkeypatch):
    monkeypatch.setenv("LIVIA_INTERPRETATION", "contextual")

    def forbidden(*a, **kw):
        pytest.fail("heuristic invoked")

    for module, names in (
        (crm, ["_identity"]),
        (crm_leads, ["observe", "callback", "interests", "withdrawn", "voluntary_quote"]),
        (crm_turn, ["_resolve", "_request"]),
        (memory, ["observe", "_episode_query"]),
        (memory_extract, ["ambiguous", "candidates"]),
    ):
        for name in names:
            monkeypatch.setattr(module, name, forbidden)
    root, password, _, _, key = crm_company
    with client(root) as c:
        login(c, MANAGER, password)
        yield Inbox(c.app.state.pumps[key].store, Reception(c))


def test_subjects_and_authority(box):
    first = (datetime.now(UTC).date() + timedelta(days=2)).isoformat()
    second = (datetime.now(UTC).date() + timedelta(days=4)).isoformat()
    box.receive(
        "quanto sai dar uma aparada? e deixar os fios lisinhos?",
        change("query", "cut"),
        change("query", "hair"),
    )
    assert not box.active()
    box.apply()
    assert set(box.active()) == {"cut", "hair"}
    box.turn(
        "me dá um alô pra cada um? um depois de amanhã, o outro dois dias depois",
        change("callback", "cut", when=first),
        change("callback", "hair", when=second),
    )
    assert box.callbacks() == [first, second]
    box.receive("blz")
    assert not box.callbacks()
    box.apply()
    assert box.callbacks() == [first, second]
    box.turn("da primeira ideia eu abri mão", change("withdraw", "cut"))
    assert set(box.active()) == {"hair"}
    assert box.callbacks() == [second]
    box.turn("deixa que eu apareço", change("refuse"))
    assert not box.callbacks()
    assert box.active()["hair"]["stage"] == "interest"
    box.turn("até mais")
    assert not box.callbacks()


def test_companion_does_not_suspend_or_restore_the_owners_callback(box):
    due = (datetime.now(UTC).date() + timedelta(days=2)).isoformat()
    box.turn("Me chama depois pelo corte", change("callback", "cut", when=due))
    assert box.callbacks() == [due]
    box.turn("A minha irmã não quer receber mensagem.", change("refuse", subject="other"))
    assert box.callbacks() == [due]
    box.turn("Pode me deixar que eu mesma falo com vocês.", change("refuse"))
    assert not box.callbacks()
    box.turn("Ela prefere falar direto com vocês.", change("refuse", subject="other"))
    assert not box.callbacks()


def test_false_or_stale_consent_and_replay(box):
    due = (datetime.now(UTC).date() + timedelta(days=1)).isoformat()
    event = change("callback", "cut", when=due)
    for req, audit in [
        (dict(event, subject="other"), {}),
        (dict(event, quote="trecho anterior"), {}),
        (dict(event, condition="se baixar"), {}),
        (dict(event, when=None), {}),
        (dict(event, when="2027-02-31"), {}),
        (event, dict(contact=False)),
        (event, dict(authorized=False)),
    ]:
        box.turn("depende", req, **audit)
        assert not box.active()
        assert not box.callbacks()
    box.turn("quero sim", event, event)
    assert box.callbacks() == [due]
    initial = box.active()
    assert box.apply()["status"] == "superseded"
    assert box.active() == initial
    box.receive("tira da lista", change("withdraw", "cut"))
    with box.store._connect() as db:
        crm_leads.put(db, dict(initial["cut"], version=40, automatic=False, objection="Humana"))
    assert box.apply()["status"] == "superseded"
    assert box.active()["cut"]["objection"] == "Humana"
    assert not box.callbacks()


def test_mixed_subjects_and_memory_revocation(box):
    style = field(box.desk, "Técnica", "choice", options=["Tela", "Fita"])
    amount = field(box.desk, "Quantidade", "number")
    box.receive(
        "Daí uso fita, minha mãe 200 gramas. Gosto de roxo.",
        change("field", field=style, value="Fita"),
        change("field", subject="other", field=amount, value="200"),
        change("preference", field="tom", value="roxo"),
        change("query", "hair", subject="other"),
    )
    with box.store._connect() as db:
        assert not memory.values(db, box.person)
    box.apply()
    with box.store._connect() as db:
        assert memory.values(db, box.person) == {style: "Fita"}
    assert not box.active()
    box.turn(
        "no lugar dela a tela. Só agora quero azul.",
        change("field", field=style, value="Tela"),
        change("temporary", field="tom", value="azul"),
    )
    box.receive("esquece minha cor favorita", change("revoke", field="preference:tom"))
    care = box.args["facts"]["care_context"]
    assert {f["value"] for f in care["facts"]} == {"roxo", "azul"}
    box.apply()
    box.receive("e na outra semana?", history=["falamos de roxo"])
    assert not box.args["history"]
    assert "roxo" not in str(box.args)
    assert "Tela" in str(box.args)
    with box.store._connect() as db:
        assert memory.values(db, box.person) == {style: "Tela"}
        memory.unlink(db, box.person)
    assert box.apply()["status"] == "superseded"


def test_episode_recall_and_incompatible_identity(box):
    box.turn("sou Marisa Reis", change("introduction", value="Marisa Reis"))
    with box.store._connect() as db:
        assert crm.declared_name(db, box.ref) == "Marisa Reis"
        memory.seed(
            db, box.person, "Festa", "Esmalte goiaba", visit=visit(db, box.person, "Manicure")
        )
        memory.seed(
            db,
            box.person,
            "Festa",
            "Secreto",
            allowed=False,
            visit=visit(db, box.person, "Manicure"),
        )
    box.receive("a cor da festa?", history=["é pra minha mãe", "agora é pra mim"])
    assert len(box.args["history"]) == 2
    assert "Esmalte goiaba" in str(box.args)
    assert "Secreto" not in str(box.args) and "ANOTAÇÃO" not in str(box.args)
    box.apply()
    row = box.turn(
        "agora é Vera Luz", change("introduction", value="Vera Luz"), change("interest", "hair")
    )
    assert row["status"] == "review" and not box.active()
    box.receive("da festa?", history=["Marisa Reis"])
    assert not box.args["history"] and "care_context" not in box.args["facts"]


def test_read_only_draft_recalls_only_current_memory_without_maintenance(box, monkeypatch):
    box.receive("Qual foi a cor da festa?")
    with box.store._connect() as db:
        for value, days in (("goiaba", 100), ("ameixa", 3)):
            memory.seed(
                db, box.person, "Festa", value, visit=visit(db, box.person, "Manicure"), days=days
            )

    def mutation(*args, **kwargs):
        pytest.fail("drafts cannot write to memory")

    for name in ("_metric", "_purge", "rebuild"):
        monkeypatch.setattr(memory, name, mutation)
    assert crm52.enrich(box.store, box.inbound, box.args, read_only=True)
    assert "goiaba" in str(box.args) and "ameixa" not in str(box.args)


def test_relink_severs_old_history_even_without_memory(box):
    from test_agenda_pg import CLIENT, post

    old = "Era outro atendimento."
    box.turn(old)
    existing = post(box.desk.client, "customer", **CLIENT)["result"]["id"]
    box.desk.post(
        "crm",
        op="link",
        key=uuid4().hex,
        id=existing,
        version=1,
        conversation=box.ref,
        sourceId=box.person,
        sourceVersion=1,
    )
    box.receive("dá para ver os meus horários?", history=[old])
    assert box.person == existing and not box.args["history"]


def test_only_full_name_labels_and_contact_authority_remains_scoped(box):
    box.turn("oi aqui é Hana", change("introduction", value="Hana"))
    with box.store._connect() as db:
        assert not crm.declared_name(db, box.ref)
    box.turn("Hana Rioki", change("introduction", value="Hana Rioki"))
    with box.store._connect() as db:
        assert crm.declared_name(db, box.ref) == "Hana Rioki"
    box.turn(
        "Eu queria o corte, pra minha tia só a progressiva.",
        change("interest", "cut"),
        change("interest", "hair", subject="other"),
    )
    assert set(box.active()) == {"cut"}
    box.turn("150 dá?", change("query", "cut", subject="other"))
    assert box.row["quote_subjects"] == []


def test_interest_can_precede_a_variant_or_evaluation():
    from rj_studio_ai.livia_pg.studio import Document

    generic = dict(
        id="gr1",
        name="Acabamento",
        status="active",
        availability="available",
        duration="variable",
        price=dict(kind="variant", variants=[dict(id="k25", name="Médio", cents=4200)]),
    )
    consult = dict(
        id="g22",
        name="Transição",
        status="active",
        availability="consult",
        duration="variable",
        price=dict(kind="evaluation"),
    )
    doc = Document(
        services=[generic, consult, dict(generic, id="none", name="Retirado", status="inactive")]
    )
    assert set(crm52.catalog(doc)) == {"gr1", "gr1:k25", "g22"}


@pytest.fixture
def variant_catalog(box, monkeypatch):
    from rj_studio_ai.livia_pg.studio import Document

    edition = Document(
        services=[
            *box.store.profile.edition.services,
            dict(
                id="finish",
                name="Acabamento",
                status="active",
                availability="available",
                duration="variable",
                price=dict(
                    kind="variant",
                    variants=[
                        dict(id="matte", name="Fosco", cents=4200),
                        dict(id="gloss", name="Brilho", cents=5600),
                    ],
                ),
            ),
        ]
    )
    monkeypatch.setattr(box.store.profile, "edition", edition)
    return {"service:" + s.id: s.model_dump(exclude_none=True) for s in edition.services}


def test_variant_and_family_contact_scopes(box, variant_catalog):
    day = datetime.now(UTC).date()
    dates = [(day + timedelta(days=n)).isoformat() for n in (2, 3, 4)]
    parent, matte, gloss = "finish", "finish:matte", "finish:gloss"
    box.turn(
        "Um retorno por assunto",
        *(
            change("callback", service, when=due)
            for service, due in zip((parent, matte, gloss), dates, strict=True)
        ),
    )
    assert box.callbacks() == dates
    box.turn("Depende de eu voltar", change("uncertain", parent, condition="voltar"))
    assert not box.callbacks()
    assert {parent, matte, gloss} <= set(box.row["crm"]["hold"])
    box.turn(
        "Podem me procurar naqueles dias",
        *(
            change("callback", service, when=due)
            for service, due in zip((parent, matte, gloss), dates, strict=True)
        ),
    )
    assert box.callbacks() == dates
    box.turn("Do fosco não quero receber mensagem", change("refuse", matte))
    assert box.callbacks() == [dates[2]]
    assert box.active()[parent]["stage"] == "requested"
    box.turn("Sobre acabamento nenhum, por favor", change("refuse", parent))
    assert not box.callbacks()
    assert all(lead["stage"] == "interest" for lead in box.active().values())
    box.turn("Do brilhante pode me chamar sim", change("callback", gloss, when=dates[1]))
    assert box.callbacks() == [dates[1]]
    box.turn("Desisti desse serviço inteiro", change("withdraw", parent))
    assert not box.callbacks() and not box.active()


def test_only_unique_published_variant_ids_are_normalized():
    def item(key):
        return dict(id=key, availability="available", price=dict(variants=[dict(id="matte")]))

    facts = {
        "service:finish": item("finish"),
        "service:hidden": dict(item("hidden"), status="inactive"),
    }
    event = crm52.Event.model_validate(change("choose", "matte", quote="a primeira"))
    assert crm52.canonical_id("matte", facts) == "finish:matte"
    assert crm52.canonical_id("missing", facts) == "missing"
    assert crm52.canonical_id(None, facts) is None
    assert crm52.canonicalize([event], facts)[0].service == "finish:matte"
    assert event.service == "matte"
    for competing in ("other", "matte"):
        collision = {**facts, "service:" + competing: item(competing)}
        assert crm52.canonical_id("matte", collision) == "matte"
        assert crm52.canonical_id("finish:matte", collision) == "finish:matte"
        with pytest.raises(ValueError, match="ambiguous_service"):
            crm52.canonicalize([event], collision)


def test_correction_replaces_only_the_holders_variant(box, variant_catalog):
    from rj_studio_ai.livia_pg import dialogue, quote_proof

    box.turn("Duas opções", change("query", "finish"), change("query", "finish", subject="other"))
    assert set(box.active()) == {"finish"}
    box.turn(
        "Pra mim o brilhante, o outro pra ela",
        change("choose", "finish:gloss"),
        change("choose", "finish:matte", subject="other"),
    )
    assert set(box.active()) == {"finish:gloss"}
    old = box.active()["finish:gloss"]
    with box.store._connect() as db:
        crm_leads.put(db, dict(old, version=old["version"] + 1, stage="quoted", cents=5600))
    text = "Troquei as duas!"
    events = [
        crm52.Event.model_validate(change("replace", key, subject=owner, quote=text))
        for key, owner in [("matte", "self"), ("gloss", "other")]
    ]
    changes = crm52.canonicalize(events, variant_catalog)
    row = box.turn(text, *(delta.model_dump() for delta in changes))
    assert set(box.active()) == {"finish:matte"}
    assert box.active()["finish:matte"]["cents"] is None
    assert row["quote_subjects"] == ["finish:matte"]
    prices = dialogue.calculate([[e.service for e in changes]], variant_catalog)
    row.update(
        quote=quote_proof._quote_rows(prices, variant_catalog),
        version=str(box.store.profile.version),
        final="As duas ficam em R$ 98.",
    )
    with box.store._connect() as db:
        binding = crm_leads.bind_quote(db, box.inbound, row)
    assert set(binding["leads"]) == {"finish:matte"}
    assert binding["groups"][0]["items"][0]["unit"] == 4200
    box.turn("Ela desistiu", change("withdraw", "finish:gloss", subject="other"))
    assert set(box.active()) == {"finish:matte"} and not box.row["crm"]["hold"]


def _claimed(box, *events, denied=False):
    row = box.receive("Foi isso que eu pedi", *events)
    row.update(
        final="Anotei o pedido para a equipe.",
        effects_denied=denied,
        reaudit=dict(
            row["audit"], claims=[dict(category="callback_record", references=["customer"])]
        ),
    )
    return box.apply()


def test_callback_confirmation_requires_an_open_task_before_reply(box, monkeypatch):
    from rj_studio_ai.livia_pg import tasks

    due = (datetime.now(UTC).date() + timedelta(days=2)).isoformat()
    event = change("callback", "cut", when=due)
    # A failed queue write cannot be masked by an eligible lead.
    with monkeypatch.context() as probe:
        probe.setattr(tasks, "_save", lambda *args: None)
        failed = _claimed(box, event)
    assert failed["validation"] == "callback_unverified" and not failed["final"]
    assert not box.active() and not box.callbacks()
    ok = _claimed(box, event)
    assert ok["status"] == "approved" and ok["final"]
    assert ok["crm"]["callback_record"] == [dict(service="cut", due=due, preferred_time=None)]
    with box.store._connect() as db:
        # No desktop read or lazy queue refresh has happened yet.
        (task,) = db.execute("SELECT body FROM care_tasks WHERE body->>'kind'='return'").fetchone()
        assert (task["customer"], task["due"], task["status"]) == (box.person, due, "open")
    assert box.callbacks() == [due]
    for delta in (
        dict(event, condition="se der"),
        dict(event, when="2028-02-31"),
        dict(event, subject="other"),
    ):
        result = _claimed(box, delta)
        assert result["status"] == "review" and not result["final"]
        assert not box.callbacks()
    denied = _claimed(box, event, denied=True)
    assert not denied["final"] and not box.callbacks()
    box.turn("Obrigada")
    assert not box.callbacks()


def test_callback_receipt_is_atomic_and_respects_manual_work(box):
    due = (datetime.now(UTC).date() + timedelta(days=2)).isoformat()
    ok = _claimed(box, change("callback", when=due))
    assert ok["crm"]["callback_record"] == [dict(service=None, due=due, preferred_time=None)]
    assert box.callbacks() == [due]
    box.turn("Deixa o retorno comigo", change("refuse"), change("query", "hair"))
    assert not box.callbacks()
    original = box.active()["hair"]
    with box.store._connect() as db:
        crm_leads.put(db, dict(original, version=original["version"] + 1, automatic=False))
    result = _claimed(
        box,
        change("callback", "cut", when=due),
        change("callback", "hair", when=due),
        change("preference", field="tom", value="isso"),
    )
    interests = box.args["facts"]["care_context"]["interests"]
    assert any(i["service"] == "hair" and i["requires_staff"] for i in interests)
    assert result["status"] == "review" and not result["final"]
    assert set(box.active()) == {"hair"} and box.active()["hair"]["stage"] == "interest"
    assert not box.callbacks()
    with box.store._connect() as db:
        assert not db.execute(
            "SELECT 1 FROM care_memory WHERE customer=?", (box.person,)
        ).fetchone()


@pytest.mark.parametrize("service", [None, "cut"])
def test_preferred_callback_hour_is_optional_and_revocable(box, service):
    due = (datetime.now(UTC).date() + timedelta(days=2)).isoformat()
    event = change("callback", service, when=due)
    initial = _claimed(box, event)
    assert initial["status"] == "approved" and box.callbacks() == [due]
    row = box.receive(
        "Minha preferência seria um quarto depois das dez", dict(event, value="10:15")
    )
    expected = [dict(service=service, due=due, preferred_time="10:15")]
    row.update(callback_plan=expected, final="Essa é a sugestão de hora.")
    result = box.apply()
    assert result["status"] == "approved"
    assert result["crm"]["callback_record"] == expected
    assert box.callbacks() == [due]
    tasks = box.desk.state()["queue"]["items"]
    opened = [t for t in tasks if t["kind"] == "return" and t["status"] == "open"]
    assert len(opened) == 1 and "Horário sugerido 10:15" in opened[0]["action"]
    box.receive("Não me procurem depois", change("refuse"))
    care = box.args["facts"]["care_context"]
    target = care["interests"][0] if service else care["generic"]
    assert target["preferred_time"] == "10:15"
    assert not box.callbacks()
    box.apply()
    assert not box.callbacks()
    box.receive("Obrigada")
    assert "10:15" not in str(box.args["facts"].get("care_context"))
    box.apply()
    assert not box.callbacks()


def test_callback_plan_checks_capability_owner_time_and_overlap():
    now = datetime.now(UTC).date()
    due = (now + timedelta(days=2)).isoformat()
    context = {
        "capabilities": {"can_record_callback_request": True},
        "service:cut": dict(id="cut", availability="available"),
        "service:shape": dict(id="shape", availability="consult"),
    }

    def plan(*events):
        entries = [crm52.Event.model_validate(dict(e, quote="agora")) for e in events]
        return crm52.callback_plan(entries, context, now)

    event = change("callback", "cut", when=due, value="08:30")
    assert plan(event) == [dict(service="cut", due=due, preferred_time="08:30")]
    assert plan(dict(event, service=None, value=None)) == [
        dict(service=None, due=due, preferred_time=None)
    ]
    for value in ("", "8:30", "24:00", "16:60", "12:30:00", "contato privado", "10:30Z"):
        assert plan(dict(event, value=value)) is None
    for override in [
        dict(when=None),
        dict(when="2025-01-32"),
        dict(when=(now - timedelta(days=1)).isoformat()),
        dict(subject="other"),
        dict(service="missing"),
        dict(condition="somente nesse horário"),
    ]:
        assert plan(event | override) is None
    assert plan(event, change("refuse")) is None
    assert plan(event, change("uncertain", "cut", condition="se puder")) is None
    assert plan(event, change("refuse", "shape")) == plan(event)
    assert plan(event, dict(event, value="09:00")) is None
    context["care_context"] = dict(interests=[dict(service="cut", requires_staff=True)])
    assert plan(event) is None
    context["capabilities"]["can_record_callback_request"] = False
    assert plan(dict(event, service=None)) is None


def test_callback_plan_must_match_all_receipts_without_spoken_claim(box):
    due = (datetime.now(UTC).date() + timedelta(days=2)).isoformat()
    events = [change("callback", k, when=due, value="13:00") for k in ("cut", "hair")]
    expected = [dict(service=e["service"], due=due, preferred_time="13:00") for e in events]
    for plan in (expected[:1], [expected[0], dict(expected[1], preferred_time="12:00")]):
        row = box.receive("Por volta das treze para os dois", *events)
        row.update(callback_plan=plan, final="Certo.")
        result = box.apply()
        assert result["validation"] == "callback_unverified" and not result["final"]
        assert not box.active() and not box.callbacks()
    row = box.receive("Para os dois assuntos", *events)
    row.update(callback_plan=expected, final="Combinado.")
    assert box.apply()["crm"]["callback_record"] == expected
    assert box.callbacks() == [due, due]
    result = _claimed(box, dict(events[0], value="13:00 · informação privada"))
    assert result["status"] == "review" and not box.callbacks()
    assert "informação privada" not in str(box.desk.state()["queue"])


def test_authorized_historical_value_and_transactional_field_receipt(box):
    from rj_studio_ai.livia_pg import dialogue

    amount = field(box.desk, "Quantidade", "number")
    earlier = "São 125 gramas e a outra opção é 95."
    box.turn(earlier, change("field", field=amount, value="125"))
    correction = "A minha é a menor."
    event = change("field", field=amount, value="95", value_source="h0")
    incoming = box.receive(correction, event, history=[earlier])
    changes = [crm52.Event.model_validate(e) for e in incoming["events"]]
    updates, sourced = dialogue.field_changes(
        changes, {"h0": {"role": "user", "content": earlier}}, box.args["facts"]
    )
    assert updates == {amount: "95"} and sourced == [0]
    incoming.update(
        field_updates=updates, sourced_values=sourced, events=[e.model_dump() for e in changes]
    )
    assert box.apply()["status"] == "approved"
    with box.store._connect() as db:
        assert memory.values(db, box.person) == {amount: "95"}
    row = box.receive("Volta para a outra.", dict(event, value="125"))
    row.update(field_updates={amount: "125"}, sourced_values=[])
    assert box.apply()["validation"] == "field_unverified" and not row.get("final")
    with box.store._connect() as db:
        assert memory.values(db, box.person) == {amount: "95"}
