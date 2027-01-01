"""CRM attached to the private Agenda. A conversation is not a beneficiary."""

from datetime import datetime
from hashlib import sha256
from typing import Annotated, Literal
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi import HTTPException, Request
from pydantic import Field, TypeAdapter

from rj_studio_ai.knowledge_versions import canonical
from rj_studio_ai.providers.waha import is_waha_opt_out

from . import agenda, crm_leads, crm_turn
from .agenda_catalog import offers
from .agenda_chat import _identity, _plain
from .agenda_forms import Contact, Customer, Link, Operation, Ref, standard_phone
from .agenda_rules import conflict, require
from .crm_fields import Definition, Value, current_values, define, fields, manual_values
from .crm_turn import resolve as resolve
from .interpret import mode


def migrate(db):
    crm_turn.migrate(db)
    # No transcript backfill. Preserve existing Agenda identifiers and receipts.
    db.execute("""
        CREATE TABLE IF NOT EXISTS crm_contacts (
            id text PRIMARY KEY, conversation text UNIQUE NOT NULL, phone text NOT NULL,
            name text NOT NULL DEFAULT '', version bigint NOT NULL DEFAULT 1,
            declared_at timestamptz
        );
        CREATE TABLE IF NOT EXISTS crm_profiles(id text PRIMARY KEY, body jsonb NOT NULL);
        CREATE TABLE IF NOT EXISTS crm_fields(
            seq bigserial UNIQUE, id text PRIMARY KEY, body jsonb NOT NULL
        );
        CREATE TABLE IF NOT EXISTS crm_leads(
            seq bigserial UNIQUE, id text PRIMARY KEY, customer text NOT NULL, body jsonb NOT NULL
        );
        CREATE UNIQUE INDEX IF NOT EXISTS crm_open_service ON crm_leads(customer,(body->>'service'))
            WHERE body->>'visit' IS NULL AND body->>'stage'<>'lost';
        CREATE TABLE IF NOT EXISTS crm_processed(
            inbound bigint PRIMARY KEY REFERENCES messages(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS crm_receipts(
            actor text NOT NULL, operation text NOT NULL, digest text NOT NULL,
            target text NOT NULL, PRIMARY KEY(actor,operation)
        )
    """)


def _memory(db):
    if db.execute("SELECT to_regclass('public.care_memory')").fetchone()[0]:
        from . import memory

        return memory
    return None


def _profile(db, customer):
    row = db.execute("SELECT body FROM crm_profiles WHERE id=?", (customer,)).fetchone()
    return row[0] if row else {}


def _linked(db, opaque):
    row = db.execute(
        """SELECT id FROM agenda_records WHERE kind='customers' AND body->>'conversation'=?
        UNION ALL SELECT id FROM crm_contacts WHERE conversation=?""",
        (opaque, opaque),
    ).fetchall()
    return row[0][0] if len(row) == 1 else None


def person(db, opaque):
    customer = _linked(db, opaque)
    profile = _profile(db, customer) if customer else {}
    if (
        customer
        and not profile.get("identityReview")
        and profile.get("kind", "customer") == "customer"
    ):
        return customer
    return None


def active_services(db, person_id):
    services = set(crm_leads.active(db, person_id))
    bookings = db.execute(
        """SELECT DISTINCT i->>'service' FROM agenda_records r
        CROSS JOIN LATERAL jsonb_array_elements(r.body->'items') i
        CROSS JOIN agenda_control a WHERE r.kind='visits' AND r.body->>'customer'=?
        AND r.body->>'status' IN ('booked','pending','confirmed','active')
        AND (r.body->>'day')::date >= (now() AT TIME ZONE a.zone)::date""",
        (person_id,),
    )
    return services.union(k for (k,) in bookings)


def overrides(db, person_id):
    return set(_profile(db, person_id).get("values", {}))


def _values(db, key, profile, definitions, internal=False):
    manual = profile.get("values", {})
    memory = _memory(db)
    values = memory.values(db, key, include_internal=internal) if memory else {}
    # Clearing a field also overrides its previous automatic value.
    values = {k: v for k, v in values.items() if k not in manual}
    return {**values, **current_values(manual, definitions)}


def context(db, person_id):
    """Return only configured collection cues and authorized structured facts."""
    profile = _profile(db, person_id)
    if (
        not person_id
        or profile.get("identityReview")
        or profile.get("kind", "customer") != "customer"
    ):
        return {}
    definitions = {f["id"]: f for f in fields(db)}
    values = _values(db, person_id, profile, definitions)
    interests = active_services(db, person_id)
    refused = (
        _memory(db)
        and db.execute(
            "SELECT 1 FROM memory_events WHERE customer=? AND result='refused' LIMIT 1",
            (person_id,),
        ).fetchone()
    )
    result = []
    for key, field in definitions.items():
        if field["visibility"] != "care":
            continue
        if field["services"] and not interests.intersection(field["services"]):
            continue
        row = dict(name=field["name"], purpose=field["purpose"], ask=False)
        if key in values and field["use"]:
            result.append(dict(row, value=values[key]))
        elif (
            field["ask"]
            and not refused
            and key not in values
            and key not in profile.get("values", {})
        ):
            result.append(dict(row, ask=True))
    return dict(fields=result)


def install(app, access):
    @app.get("/api/crm")
    def read(request: Request):
        with access(request) as (store, member):
            return snapshot(store, member)

    @app.post("/api/crm")
    def edit(request: Request, payload: dict):
        with access(request, True) as (store, member):
            return execute(store, member, payload)


def observe(store, db, inbound):
    if getattr(db, "crm_draft", False):
        return
    if not db.execute(
        "INSERT INTO crm_processed VALUES(?) ON CONFLICT DO NOTHING RETURNING inbound", (inbound,)
    ).fetchone():
        return
    # Only the private simulator has editorial drafts. Channel events
    # already passed authenticated ingress and the audience check.
    draft_filter = (
        ""
        if hasattr(store, "company_key")
        else (" AND NOT EXISTS(SELECT 1 FROM private_drafts d WHERE d.conversation=c.id)")
    )
    row = db.execute(
        """SELECT i.opaque_id, c.customer_address, m.body, m.created_at, a.zone
        FROM messages m JOIN conversations c ON c.id=m.conversation_id
        JOIN conversation_operation_ids i ON i.conversation_id=c.id
        CROSS JOIN agenda_control a
        WHERE m.id=? AND m.direction='inbound' AND m.recipient_address=?
        """
        + draft_filter,
        (inbound, store.channel),
    ).fetchone()
    if not row or not store._contact_number(row[1]):
        return
    opaque, phone, body, stamp, zone = row
    now = datetime.fromisoformat(stamp).astimezone(ZoneInfo(zone))
    if any(is_waha_opt_out(line) for line in body.splitlines()):
        if customer := _linked(db, opaque):
            crm_turn.receive(store, db, opaque, customer, inbound, now)
        return
    if hasattr(store, "company_key"):
        from .desk import occurrence

        actual = occurrence(db, inbound)
        if not actual:
            if customer := _linked(db, opaque):
                crm_turn.receive(store, db, opaque, customer, inbound, now)
            if mode() == "contextual":
                if customer:
                    db.execute(
                        """INSERT INTO memory_events VALUES(?,?,?,'late')
                        ON CONFLICT DO NOTHING""",
                        (inbound, customer, now),
                    )
            elif memory := _memory(db):
                memory.observe(db, opaque, inbound)
            return
        now = actual.astimezone(ZoneInfo(zone))
    if not _linked(db, opaque):
        db.execute(
            "INSERT INTO crm_contacts(id,conversation,phone) VALUES(?,?,?)",
            (uuid4().hex, opaque, phone),
        )
    customer = person(db, opaque)
    if not customer:
        return
    managed = crm_turn.receive(store, db, opaque, customer, inbound, now)
    # Interpretation runs after admission. This path may establish a contact
    # and suspend stale returns, but it does not read names or extract facts.
    if mode() == "contextual":
        return
    name = _identity(body)
    # A weak or lower-case introduction may signal a shared phone. It can
    # suspend use of a conflicting card but can never supply a name for a write.
    candidate = name or _identity(body, review_only=True)
    if candidate:
        # Agenda only accepts first-person declarations. A provisional contact
        # cannot silently reassign an already verified card to a new person.
        current = db.execute(
            """SELECT name FROM crm_contacts WHERE id=?
            UNION ALL SELECT body->>'name' FROM agenda_records WHERE kind='customers' AND id=?""",
            (customer, customer),
        ).fetchone()
        if current and current[0] and _plain(current[0]) != _plain(candidate):
            profile = _profile(db, customer)
            profile.update(identityReview=True, version=profile.get("version", 0) + 1)
            _put_profile(db, customer, profile)
            db.execute("UPDATE agenda_control SET revision=revision+1")
            return
    if name and not managed:
        # A reply to an expired/abandoned offer can label the provisional card,
        # but must not identify the beneficiary of another booking.
        prior = db.execute(
            """SELECT 1 FROM agenda_dialog d JOIN messages m ON m.id=d.inbound
            JOIN conversation_operation_ids i ON i.conversation_id=m.conversation_id
            WHERE i.opaque_id=? LIMIT 1""",
            (opaque,),
        ).fetchone()
        db.execute(
            """UPDATE crm_contacts SET name=?,declared_at=?,version=version+1
            WHERE id=? AND name=''""",
            (name, None if prior else now, customer),
        )
    if not managed:
        crm_leads.observe(db, customer, body, list(offers(store.profile.edition)), now)
    if memory := _memory(db):
        memory.observe(db, opaque, inbound)


def apply_introduction(db, inbound, events):
    """An introduction can label a blank provisional card, never authenticate a sender."""
    from .agenda_chat import _identity

    match = db.execute(
        """SELECT t.customer,m.body,t.received FROM crm_turns t
        JOIN messages m ON m.id=t.inbound JOIN crm_contacts c ON c.id=t.customer
        AND c.conversation=t.conversation WHERE t.inbound=? AND t.result IS NOT NULL
        AND c.name='' AND NOT EXISTS(SELECT 1 FROM agenda_dialog d JOIN messages prior
        ON prior.id=d.inbound WHERE prior.conversation_id=m.conversation_id
        AND prior.id<m.id
        AND (d.state->'choices' IS NOT NULL OR d.state->'selected' IS NOT NULL))""",
        (inbound,),
    ).fetchone()
    if not match:
        return
    customer, body, received = match
    name = _identity(body)
    if not name:
        return
    if any(
        e["kind"] == "introduction"
        and e["subject"] == "self"
        and not e["condition"]
        and name in e["quote"]
        and e["quote"] in body
        for e in events
    ):
        db.execute(
            """UPDATE crm_contacts SET name=?,declared_at=?,version=version+1
            WHERE id=? AND name=''""",
            (name, received, customer),
        )


def declared_name(db, opaque):
    row = db.execute(
        """SELECT name FROM crm_contacts WHERE conversation=?
        AND declared_at>clock_timestamp()-interval '24 hours'""",
        (opaque,),
    ).fetchone()
    return row[0] if row else None


def promote(db, conversation):
    row = db.execute(
        "DELETE FROM crm_contacts WHERE conversation=? RETURNING id,version", (conversation,)
    ).fetchone()
    if row:
        return row[0], row[1] + 1
    return uuid4().hex, 1


def review_source(book, form, source, *, promote=False):
    """Check what the operator actually saw under the company write lock."""
    if book.modules is None:
        return
    if not source or not source["provisional"] or source["contactStopped"]:
        conflict("O contato mudou ou foi interrompido. Atualize os dados antes de continuar.")
    if promote and "inbox" not in book.modules:
        # A plan downgrade must not expose a thread or reassign its owner.
        return
    if (
        not form.verified
        or not source.get("threadRevision")
        or form.threadRevision != source["threadRevision"]
        or (
            not promote
            and (
                form.sourceId != source["id"]
                or form.sourceVersion != source["version"]
                or source["kind"] != "customer"
                or source["identityReview"]
            )
        )
    ):
        conflict("Atualize a conversa e confirme a titularidade antes de salvar.")


def relink(book, form):
    """Explicit manager action. History stays on its owner. No fact transfer by phone."""
    db, customer = book.db, form.id
    old = _linked(db, form.conversation)
    cards = _cards(book)
    agenda.allowed(cards[customer]["kind"] == "customer")
    source = cards.get(old)
    review_source(book, form, source)
    # CP9 links anonymous conversations with no previous profile. A changed
    # provisional card requires explicit review of both sides of the link.
    if source and (source["kind"] != "customer" or source["identityReview"]):
        conflict("Confira a classificação e a titular da conversa antes de vincular.")
    reviewed = form.sourceId or form.sourceVersion or (source and source["version"] != 1)
    if reviewed and (not source or form.sourceId != old or form.sourceVersion != source["version"]):
        conflict("O contato da conversa mudou. Confira a ficha antes de vincular.")
    if not old:
        return
    occupied = crm_leads.active(db, customer)
    incoming = crm_leads.active(db, old)
    if book.modules is not None and occupied.keys() & incoming.keys():
        conflict(
            "Há oportunidades abertas para o mesmo serviço nas duas fichas. "
            "Confira as oportunidades e os retornos antes de vincular."
        )
    if memory := _memory(db):
        memory.unlink(db, old)
    if book.modules is not None:
        # Keep the team's resolution visible too. A provisional contact cannot
        # own a visit. Never transfer one on the strength of a contact link.
        for (item,) in db.execute("SELECT body FROM crm_leads WHERE customer=?", (old,)):
            if item["visit"]:
                conflict("Confira as visitas da ficha provisória com a equipe.")
            if item["stage"] == "lost":
                crm_leads.put(db, dict(item, customer=customer, version=item["version"] + 1))
    for service, item in incoming.items():
        if service not in occupied:
            crm_leads.put(db, dict(item, customer=customer, version=item["version"] + 1))
    if db.execute("SELECT to_regclass('public.care_tasks')").fetchone()[0]:
        from . import tasks

        tasks.relink(db, old, customer, actor=book.actor)
    db.execute("DELETE FROM crm_contacts WHERE id=?", (old,))


class Profile(Operation):
    op: Literal["profile"]
    id: Ref
    version: int = Field(ge=1)
    verified: bool = False
    threadRevision: int | None = Field(default=None, ge=1)
    previousValues: dict[Ref, Value] | None = None
    fieldVersions: dict[Ref, int] | None = None
    kind: Literal["customer", "supplier", "personal", "spam"] = "customer"
    origin: str = Field(default="", max_length=120)
    name: str = Field(default="", max_length=120)
    phone: str = Field(default="", max_length=32)
    preferences: str = Field(default="", max_length=1000)
    note: str = Field(default="", max_length=3000)
    summary: str = Field(default="", max_length=1200)
    values: dict[Ref, Value] = Field(default_factory=dict, max_length=80)


command = TypeAdapter(
    Annotated[Profile | Definition | crm_leads.Lead | Link, Field(discriminator="op")]
)


def _calendar_links(book, visits):
    """Index only what this operator can actually open, never a lead or a phone match."""
    upcoming, cancelled = {}, {}
    if not book.own_agenda:
        return upcoming, cancelled
    now = book.now.date().isoformat(), book.now.hour * 60 + book.now.minute
    for visit in visits:
        if (visit["day"], visit["end"]) <= now:
            continue
        key = visit["customer"]
        if visit["status"] == "cancelled" and visit.get("history"):
            # The operator may have lost sight of an old stage. Never reconstruct
            # an event that the per-column projection removed from the history.
            stamp = visit["history"][0]["at"]
            if not visit.get("partial") and stamp > cancelled.get(key, {}).get("at", ""):
                cancelled[key] = dict(at=stamp, day=visit["day"], start=visit["start"])
            continue
        if visit["status"] not in {"booked", "pending", "confirmed", "active"}:
            continue
        other = upcoming.get(key)
        if other and (other["day"], other["start"]) <= (visit["day"], visit["start"]):
            continue
        # Partial visits already have the times of the visible stages only.
        upcoming[key] = {
            k: visit[k] for k in ("id", "day", "start", "status", "partial") if k in visit
        }
    return upcoming, cancelled


def _cards(book):
    visits, customers = book.visible()
    upcoming, cancelled = _calendar_links(book, visits)
    visible = {(v["id"], v["customer"], i["service"]) for v in visits for i in v["items"]}
    data = {r["id"]: dict(r, provisional=False, agendaVersion=r["version"]) for r in customers}
    for key, opaque, name, phone, version in book.db.execute(
        "SELECT id,conversation,name,phone,version FROM crm_contacts ORDER BY id"
    ):
        data[key] = dict(
            id=key,
            conversation=opaque,
            name=name,
            phone=phone,
            version=version,
            provisional=True,
            agendaVersion=None,
            preferences="",
        )
    definitions = {f["id"]: f for f in fields(book.db)}
    profiles = dict(book.db.execute("SELECT id,body FROM crm_profiles"))
    memory = _memory(book.db)
    extracted = memory.manager_values(book.db, definitions) if memory and definitions else {}
    # Field-memory edits share the profile's optimistic version. Keep tombstones
    # in this sum, separate from the identity version used by the Agenda.
    revisions = (
        dict(
            book.db.execute(
                "SELECT customer,sum(version)::bigint FROM care_memory "
                "WHERE kind='field' GROUP BY customer"
            )
        )
        if memory
        else {}
    )
    threads = {}
    if book.modules is not None:
        restricted = book.contact_restrictions(book.db)
        threads = {
            key: (revision, stopped)
            for key, revision, stopped in book.db.execute("""SELECT t.id,t.revision,
                   t.mode='stopped' OR s.participant IS NOT NULL FROM whatsapp_threads t
               LEFT JOIN whatsapp_stops s USING(participant)""")
        }
    for key, row in data.items():
        p = profiles.get(key, {})
        if row["provisional"]:
            row["preferences"] = p.get("preferences", "")
        manual = p.get("values", {})
        structured = {k: v for k, v in extracted.get(key, {}).items() if k not in manual}
        row.update(
            identityReview=p.get("identityReview", False),
            version=row["version"] + p.get("version", 0) + revisions.get(key, 0),
            kind=p.get("kind", "customer"),
            origin=p.get("origin", "WhatsApp" if row["conversation"] else "Recepção"),
            summary=p.get("summary", ""),
            note=p.get("note", ""),
            leads=[],
            values={**structured, **current_values(manual, definitions)},
        )
        if book.modules is not None:
            revision, stopped = threads.get(row["conversation"], (None, False))
            row["destinationStopped"] = (
                not stopped and restricted is not None and restricted(standard_phone(row["phone"]))
            )
            row["contactStopped"] = stopped or row["destinationStopped"]
            if (
                "inbox" in book.modules
                and (row["provisional"] or row["identityReview"])
                and revision
            ):
                row["threadRevision"] = revision
        if (
            book.own_agenda
            and (row["conversation"] or book.modules is not None)
            and row["kind"] == "customer"
            and not row["provisional"]
        ):
            if key in upcoming:
                row["nextVisit"] = upcoming[key]
            elif key in cancelled:
                row["cancelledVisit"] = cancelled[key]
    if book.modules is not None and "pipeline" not in book.modules:
        return data
    policies = crm_turn.policies(book.db)
    for key, item in book.db.execute("SELECT customer,body FROM crm_leads ORDER BY seq DESC"):
        if key in data and data[key]["kind"] == "customer":
            # A shared appointment can include services outside the employee's
            # columns. Project each lead only through its own visible item.
            if item["visit"] and (item["visit"], key, item["service"]) not in visible:
                continue
            if item["visit"] and book.modules is not None and not book.own_agenda:
                continue
            lead = crm_leads.public(item, book.state["visits"])
            if lead["stage"] == "requested":
                status = crm_turn.contact_status(
                    crm_turn.policy(policies, data[key]), lead["service"]
                )
                if status:
                    lead["priority"] = status
            if data[key].get("contactStopped"):
                lead.update(
                    returnBlocked=bool(lead["action"] or lead["stage"] == "requested"),
                    action="",
                    due=None,
                    priority="Número com restrição"
                    if data[key]["destinationStopped"]
                    else "Contato recusado",
                )
            data[key]["leads"].append(lead)
    return data


def snapshot(store, member):
    with store._connect() as db:
        book = agenda.Book(store, db, member)
        agenda.allowed(book.care)
        customers = list(_cards(book).values())
        if book.modules is not None and "inbox" not in book.modules:
            for row in customers:
                row["conversation"] = None
        return dict(
            customers=customers,
            canBook=book.own_agenda and any(book.can(k, "write") for k in book.state["staff"]),
            fields=fields(db),
            services=list(book.services.values()),
            today=book.now.date().isoformat(),
        )


def _put_profile(db, key, profile):
    db.execute(
        "INSERT INTO crm_profiles VALUES(?,?::jsonb) ON CONFLICT (id) "
        "DO UPDATE SET body=excluded.body",
        (key, canonical(profile)),
    )


def _correct_extracted(book, form, row, definitions):
    # Edit a value at its source so a later deletion in Memory also removes it from CRM.
    changes = dict(form.values)
    if not changes or not (memory := _memory(book.db)):
        return changes
    for uid, version, topic, field_version in book.db.execute(
        """SELECT id,version,topic,field_version FROM care_memory
        WHERE customer=? AND kind='field' AND state IN ('active','corrected')
        AND expires_at>clock_timestamp()""",
        (form.id,),
    ):
        if topic not in changes or definitions.get(topic, {}).get("version") != field_version:
            continue
        value = changes.pop(topic)
        if row["values"].get(topic) == value:
            continue
        require(len(value) <= 240, "Use até 240 caracteres para corrigir uma memória.")
        review = memory.Review(
            customer=form.id,
            id=uid,
            version=version,
            action="correct" if value else "delete",
            value=value or None,
        )
        memory.review(book.db, review, book.actor)
    return changes


def _save_profile(book, form, row):
    db = book.db
    agenda.edited(row, form.version)
    updated = dict(row, **form.model_dump(exclude_unset=True))
    profile = _profile(db, form.id)
    definitions = {f["id"]: f for f in fields(db)}
    if book.modules is not None and form.threadRevision is not None and "inbox" not in book.modules:
        conflict("O acesso a Conversas mudou. Atualize a ficha antes de continuar.")
    if row["identityReview"]:
        if (
            book.modules is not None
            and row["conversation"]
            and (
                row["contactStopped"]
                or not row.get("threadRevision")
                or form.threadRevision != row["threadRevision"]
            )
        ):
            conflict("Atualize e confira a conversa antes de confirmar a identidade.")
        require(
            form.verified and _plain(updated["name"]) == _plain(row["name"]),
            "Confirme a identidade da titular antes de liberar a conversa.",
        )
        db.execute("UPDATE agenda_control SET revision=revision+1")
    for key in form.values:
        if (
            form.fieldVersions is not None
            and form.fieldVersions.get(key) != definitions.get(key, {}).get("version")
        ) or (
            form.previousValues is not None
            and form.previousValues.get(key) != row["values"].get(key, "")
        ):
            conflict("O campo mudou. Confira o valor mais recente antes de salvar.")
    changes = _correct_extracted(book, form, row, definitions)
    values = manual_values(profile.get("values", {}), changes, definitions, row["values"])
    saved = {k: updated[k] for k in ("kind", "origin", "summary", "note")}
    saved.update(values=values, version=profile.get("version", 0) + 1)
    name, phone = updated["name"], updated["phone"]
    if row["provisional"] and (
        not name
        or updated["kind"] != "customer"
        or "name" not in form.model_fields_set
        or (book.modules is not None and row["identityReview"])
    ):
        require(phone == row["phone"], "O contato de uma conversa ainda não pode ser alterado.")
        saved.update(preferences=updated["preferences"])
        if name != row["name"]:
            db.execute(
                "UPDATE crm_contacts SET name=?,version=version+1,declared_at=NULL WHERE id=?",
                (name, form.id),
            )
    elif row["provisional"] or any(row[k] != updated[k] for k in ("name", "phone", "preferences")):
        try:
            contact = Contact(name=name, phone=phone, preferences=updated["preferences"])
        except ValueError:
            raise HTTPException(422, "Confira o nome e o telefone com DDD.") from None
        if row["provisional"]:
            review_source(book, form, row, promote=True)
            require(len(name.split()) >= 2, "Confirme o nome e sobrenome para agendar.")
            kwargs = dict(conversation=row["conversation"])
        else:
            kwargs = dict(id=form.id, version=row["agendaVersion"])
        book.customer(
            Customer(op="customer", key=form.key, **kwargs, **contact.model_dump()),
            from_profile=True,
        )
        db.execute("UPDATE agenda_control SET revision=revision+1")
    if row["kind"] != updated["kind"] and updated["kind"] != "customer" and (memory := _memory(db)):
        memory.unlink(db, form.id)
    _put_profile(db, form.id, saved)


def execute(store, member, payload):
    try:
        form = command.validate_python(payload)
        raw = canonical(payload)
        if "\\u0000" in raw:
            raise ValueError()
        digest = sha256(raw.encode()).hexdigest()
    except (TypeError, ValueError):
        raise HTTPException(422, "Confira os dados e o tamanho dos campos.") from None
    with store._connect() as db:
        book = agenda.Book(store, db, member, lock=True)
        agenda.allowed(book.care)
        if isinstance(form, Definition):
            agenda.allowed(book.manager)
        previous = db.execute(
            "SELECT digest,target FROM crm_receipts WHERE actor=? AND operation=?",
            (book.actor, form.key),
        ).fetchone()
        if previous:
            if previous[0] != digest:
                conflict("A operação já foi usada. Confira a ficha atual.")
            return dict(snapshot(store, member), result={"id": previous[1]})
        key = form.id or uuid4().hex
        if isinstance(form, Definition):
            define(book, form, key)
        else:
            row = _cards(book).get(form.customer if isinstance(form, crm_leads.Lead) else key)
            agenda.allowed(row)
            if isinstance(form, Profile):
                _save_profile(book, form, row)
            elif isinstance(form, Link):
                agenda.edited(row, form.version)
                agenda.allowed(not row["provisional"] and row["kind"] == "customer")
                book.link(form.model_copy(update={"version": row["agendaVersion"]}))
                db.execute("UPDATE agenda_control SET revision=revision+1")
            else:
                agenda.allowed(row["kind"] == "customer")
                if (
                    row.get("contactStopped")
                    and form.stage != "lost"
                    and (
                        form.action
                        or form.due
                        or form.stage == "requested"
                        or any(
                            lead["id"] == key and lead.get("returnBlocked") for lead in row["leads"]
                        )
                    )
                ):
                    conflict("Este número tem uma restrição de contato. Não programe um retorno.")
                if (
                    book.modules is not None
                    and form.stage != "lost"
                    and (form.action or form.due or form.stage == "requested")
                    and form.customerVersion != row["version"]
                ):
                    conflict("Atualize a ficha e confira o telefone antes de programar o retorno.")
                crm_leads.edit(book, form, key)
        db.execute("INSERT INTO crm_receipts VALUES(?,?,?,?)", (book.actor, form.key, digest, key))
        return dict(snapshot(store, member), result={"id": key})
