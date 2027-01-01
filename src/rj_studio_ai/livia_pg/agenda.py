"""Opt-in schedule for an isolated company. One transaction includes the exact receipt."""

from datetime import date, datetime, timedelta
from hashlib import sha256
from unicodedata import normalize
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse, Response

from rj_studio_ai.knowledge_versions import canonical

from . import agenda_forms as forms
from .agenda_catalog import append_services, offers
from .agenda_rules import (
    STATUS,
    Availability,
    blocks_staff,
    conflict,
    incompatible,
    intersects,
    outside,
    require,
    service_item,
    simultaneous,
    validate_staff,
    window,
)

GROUPS = ("staff", "customers", "visits", "grants", "blocks")


def migrate(db):
    db.execute("""
        CREATE TABLE IF NOT EXISTS agenda_control (
            singleton int PRIMARY KEY CHECK(singleton=1),
            manager text NOT NULL, zone text NOT NULL, revision bigint NOT NULL
        );
        CREATE TABLE IF NOT EXISTS agenda_records (
            seq bigserial UNIQUE, kind text NOT NULL, id text NOT NULL, body jsonb NOT NULL,
            PRIMARY KEY(kind,id), CHECK (kind IN ('staff','customers','visits','grants','blocks'))
        );
        ALTER TABLE agenda_control ADD COLUMN IF NOT EXISTS pairs jsonb NOT NULL DEFAULT '[]';
        ALTER TABLE agenda_control ADD COLUMN IF NOT EXISTS pairs_version bigint NOT NULL DEFAULT 1;
        CREATE UNIQUE INDEX IF NOT EXISTS agenda_unique_conversation
          ON agenda_records ((body->>'conversation')) WHERE kind='customers';
        CREATE TABLE IF NOT EXISTS agenda_block_history (
            seq bigserial PRIMARY KEY, body jsonb NOT NULL
        );
        CREATE TABLE IF NOT EXISTS agenda_receipts (
            actor text NOT NULL, operation text NOT NULL, digest text NOT NULL,
            result jsonb NOT NULL, PRIMARY KEY(actor,operation)
        )
    """)


def manager(store, email, zone="America/Sao_Paulo"):
    ZoneInfo(zone)
    with store._connect() as db:
        db.execute(
            "INSERT INTO agenda_control(singleton,manager,zone,revision) VALUES(1,?,?,1) "
            "ON CONFLICT DO NOTHING",
            (email.lower(), zone),
        )


def bound(store, member):
    if hasattr(store, "tenant_key"):
        return (
            store.tenant_key == member["company"] and store.channel == "tenant-" + store.tenant_key
        )
    if hasattr(store, "company_key"):
        return store.company_key == member["company"] and store.store.pg.desk is store
    return store.channel == "simulation-" + member["company"]


def _managers(store, primary):
    managers = getattr(store, "team_managers", (primary,))
    allowed(managers and managers[0] == primary)
    return managers


def restricted(store, member):
    """A calendar grant never implies permission to see the company inbox."""
    if member["role"] != "operator":
        return True
    with store._connect() as db:
        row = db.execute(
            """SELECT manager, EXISTS(
                   SELECT 1 FROM agenda_records WHERE kind='grants'
                   AND id=? AND body->'reception'='true'::jsonb
               ) FROM agenda_control""",
            (member["email"],),
        ).fetchone()
        return not row or (member["email"] not in _managers(store, row[0]) and not row[1])


def manager_access(store, member):
    with store._connect() as db:
        row = db.execute("SELECT manager FROM agenda_control").fetchone()
        return bool(
            row and member["role"] == "operator" and member["email"] in _managers(store, row[0])
        )


def allowed(test):
    if not test:
        raise HTTPException(403, "Seu acesso não permite esta ação.")


def edited(previous, version):
    if (previous and previous["version"] != version) or (not previous and version is not None):
        conflict("Este registro mudou. Confira a versão mais recente antes de editar.")
    return previous["version"] + 1 if previous else 1


def clock(minute):
    return f"{minute // 60:02}:{minute % 60:02}"


def span_label(visit):
    day = date.fromisoformat(visit["day"]).strftime("%d/%m/%Y")
    return f"{day} das {clock(visit['start'])} às {clock(visit['end'])}"


class Book:
    def __init__(self, store, db, member, *, lock=False, slot_query=None):
        self.db = db
        self.own_agenda = getattr(store, "own_agenda", True)
        self.modules = getattr(store, "enabled_modules", None)
        self.contact_restrictions = getattr(store, "contact_restrictions", None)
        self.connected = hasattr(store, "company_key")
        self.profile = store.profile
        self.state = {group: {} for group in GROUPS}
        # Every competing writer acquires this company row before reading any occupation,
        # grant, receipt or editorial version. The transaction also uses PgStore's witness.
        row = db.execute(
            "SELECT manager,zone,revision,pairs,pairs_version FROM agenda_control"
            + (" FOR UPDATE" if lock else "")
        ).fetchone()
        allowed(row)
        self.owner, zone, self.revision, pairs, self.pairs_version = row
        self.state["pairs"] = {tuple(p) for p in pairs}
        self.now = datetime.now(ZoneInfo(zone))
        self.services = {s["id"]: s for s in offers(self.profile.edition)}
        self._slot_query = slot_query
        if slot_query is None:
            records = db.execute("SELECT kind,id,body FROM agenda_records ORDER BY seq")
        else:
            # A read for the automated V7 desk needs all conflicts over exactly
            # the search window, including other clients and salon-wide blocks.
            # A move also revalidates the original visit outside that window.
            allowed(
                lock
                and member is None
                and self.modules is not None
                and isinstance(slot_query, forms.Visit)
                and slot_query.op == "slots"
                and slot_query.conversation
            )
            days = Availability.slot_days(slot_query.day, self.now)
            records = db.execute(
                """SELECT kind,id,body FROM agenda_records
                WHERE kind='staff'
                  OR (kind='customers' AND body->>'conversation'=?)
                  OR (kind='visits' AND id=?)
                  OR (kind IN ('blocks','visits') AND body->>'day' BETWEEN ? AND ?)
                ORDER BY seq""",
                (slot_query.conversation, slot_query.id, days[0].isoformat(), days[-1].isoformat()),
            )
        for group, key, body in records:
            self.state[group][key] = body
        self.ai = member is None
        if self.ai:
            allowed(not getattr(store, "manual_only", False))
        else:
            allowed(bound(store, member))
        self.actor = "Lívia" if self.ai else member["email"]
        self.writable = self.ai or member["role"] == "operator"
        self.managers = _managers(store, self.owner)
        self.manager = self.writable and self.actor in self.managers
        self.staff_contacts_only = False
        grant = self.state["grants"].get(self.actor, {})
        if not self.ai and getattr(store, "calendar_only_actor", None) == self.actor:
            # V7 resolves a calendar-only membership in the control transaction.
            # Never inherit a historical reception grant or a manager's rights.
            allowed(self.writable and not self.manager)
            rights = {r["staff"]: r for r in grant.get("rights", [])}
            restricted = getattr(store, "inherited_calendar", False)
            self.staff_contacts_only = restricted and not (
                grant.get("scheduleOnly") is True or grant.get("reception") is True
            )
            grant = {
                "scheduleOnly": True,
                "rights": [
                    dict(
                        staff=k,
                        read=True,
                        write=not restricted or rights[k].get("write") is True,
                        fit=False,
                        block=False,
                    )
                    for k in self.state["staff"]
                    if not restricted or rights.get(k, {}).get("read") is True
                ],
            }
        self.home = grant.get("home")
        self.rights = {r["staff"]: r for r in grant.get("rights", [])}
        self.full = self.manager or self.ai
        # Reception has company-wide customer access, but calendar access stays per staff.
        self.reception = self.writable and grant.get("reception", False)
        self.schedule_only = not self.full and grant.get("scheduleOnly", False)
        self.care = self.manager or self.reception
        self.publication = None
        self.block_history = []
        if not self.ai and not self.schedule_only:
            self.block_history = [
                event
                for (event,) in db.execute(
                    "SELECT body FROM agenda_block_history ORDER BY seq DESC"
                )
                if self.manager or (not event["all"] and self.can(event["staff"], "read"))
            ]

    def can(self, staff, right):
        return (
            (self.full or self.rights.get(staff, {}).get(right, False))
            and (right == "read" or self.writable)
            and not (self.ai and right in {"block", "fit"})
        )

    def visible(self):
        seen = set()
        visits = []
        for v in self.state["visits"].values():
            items = [i for i in v["items"] if self.can(i["staff"], "read")]
            if not items:
                continue
            seen.add(v["customer"])
            if len(items) != len(v["items"]):
                visits.append(
                    dict(
                        v,
                        **window(items),
                        items=items,
                        partial=True,
                        note="",
                        history=[],
                        sender=None,
                    )
                )
            else:
                seen.add(v["sender"])
                history = [
                    {k: val for k, val in e.items() if k != "scope"}
                    for e in v["history"]
                    if self.manager
                    or (
                        not self.ai
                        and e.get("scope")
                        and all(self.can(k, "read") for k in e["scope"])
                    )
                ]
                visits.append(dict(v, history=history, note="" if self.ai else v["note"]))
        can_register = any(self.can(k, "write") for k in self.state["staff"])
        customers = [
            dict(
                {k: v for k, v in c.items() if k != "author"},
                conversation=c["conversation"] if self.full or self.reception else None,
                preferences="" if self.ai else c["preferences"],
            )
            for key, c in self.state["customers"].items()
            if self.full
            or self.reception
            or key in seen
            or (can_register and c["author"] == self.actor)
        ]
        if self.schedule_only:
            visits = [dict(v, note="", history=[]) for v in visits]
            customers = [self.summary(c) for c in customers if c["id"] in seen]
        return visits, customers

    @staticmethod
    def summary(c):
        digits = "".join(i for i in c["phone"] if i.isdigit())
        return dict(
            id=c["id"],
            name=c["name"],
            phone="•••• " + digits[-4:] if digits else "",
            conversation=None,
            preferences="",
        )

    def lookup(self, f):
        allowed(self.schedule_only and any(self.can(k, "write") for k in self.state["staff"]))

        def clean(value):
            return "".join(i for i in normalize("NFD", value.casefold()) if i.isalnum())

        query = clean(f.query)
        require(len(query) >= 4, "Digite pelo menos quatro letras ou números.")
        result = []
        eligible = self.bookable()
        for c in self.state["customers"].values():
            if c["id"] not in eligible:
                continue
            if query in clean(c["name"]) or query in clean(c["phone"])[-4:]:
                result.append(self.summary(c))
                if len(result) == 8:
                    break
        return {"matches": result}

    def visible_blocks(self):
        # A closure is stored once per day so a professional added later also observes it.
        for b in self.state["blocks"].values():
            safe = b if self.manager else {k: v for k, v in b.items() if k not in {"actor", "at"}}
            if b.get("all"):
                for staff in self.state["staff"]:
                    if self.can(staff, "read"):
                        yield dict(
                            safe,
                            staff=staff,
                            reason=b["reason"] if self.manager else "Salão fechado",
                        )
            elif self.can(b["staff"], "read"):
                yield dict(safe, reason="Indisponível") if self.schedule_only else safe

    def snapshot(self):
        visits, customers = self.visible()
        return dict(
            manager=self.manager,
            externalAgenda=not self.own_agenda,
            reception=self.reception,
            scheduleOnly=self.schedule_only,
            home=self.home,
            revision=self.revision,
            today=self.now.date().isoformat(),
            now=self.now.hour * 60 + self.now.minute,
            publication=self.profile.version,
            services=list(self.services.values()),
            pairs=[
                list(p) for p in sorted(self.state["pairs"]) if all(k in self.services for k in p)
            ],
            pairsVersion=self.pairs_version,
            staff=[
                dict(
                    s,
                    write=self.own_agenda and self.can(k, "write"),
                    block=self.own_agenda and self.can(k, "block"),
                    fit=self.own_agenda and self.can(k, "fit"),
                )
                for k, s in self.state["staff"].items()
                if self.can(k, "read")
            ],
            grants=list(self.state["grants"].values()) if self.manager else [],
            customers=customers,
            visits=visits,
            blocks=list(self.visible_blocks()),
            blockHistory=self.block_history,
        )

    def put(self, group, key, body):
        allowed(self._slot_query is None)
        self.state[group][key] = body
        self.db.execute(
            "INSERT INTO agenda_records(kind,id,body) VALUES(?,?,?::jsonb) "
            "ON CONFLICT(kind,id) DO UPDATE SET body=excluded.body",
            (group, key, canonical(body)),
        )
        return {"id": key}

    def staff(self, f):
        allowed(self.manager)
        old = self.state["staff"].get(f.id)
        require(not f.id or old, "Profissional não encontrado.")
        version = edited(old, f.version)
        data = f.model_dump(exclude={"op", "key", "newServices"})
        data.update(id=f.id or uuid4().hex, version=version)
        validate_staff(f, self.services.keys() | {s.id for s in f.newServices})
        if old:
            for visit in self.state["visits"].values():
                day = date.fromisoformat(visit["day"])
                if day < self.now.date() or visit["status"] in {"cancelled", "done", "missed"}:
                    continue
                for item in visit["items"]:
                    if item["staff"] == f.id and outside(data, day.isoweekday(), item):
                        conflict(f"Há uma visita em {span_label(visit)}. Remarque antes de mudar.")
        if f.newServices:
            require(
                not self.connected,
                "Publique o serviço na aba Serviços antes de habilitá-lo.",
            )
            self.publication = append_services(self.db, self.profile, self.actor, f.newServices)
        return self.put("staff", data["id"], data)

    def pairs(self, f):
        allowed(self.manager)
        if f.version != self.pairs_version:
            conflict("As combinações mudaram. Confira a lista antes de salvar.")
        pairs = {tuple(sorted(p)) for p in f.pairs}
        require(
            len(pairs) == len(f.pairs)
            and all(a in self.services and b in self.services and a != b for a, b in pairs),
            "Use pares diferentes de serviços publicados, sem repetições.",
        )
        self.pairs_version = self.db.execute(
            "UPDATE agenda_control SET pairs=?::jsonb,pairs_version=pairs_version+1 "
            "RETURNING pairs_version",
            (canonical(sorted(pairs)),),
        ).fetchone()[0]
        self.state["pairs"] = pairs
        return {"version": self.pairs_version}

    def grant(self, f):
        allowed(self.manager and f.email not in self.managers)
        allowed(not (f.scheduleOnly and f.reception))
        version = edited(self.state["grants"].get(f.email), f.version)
        seen = set()
        for r in f.rights:
            require(
                r.staff in self.state["staff"] and r.staff not in seen,
                "Confira a lista de profissionais.",
            )
            seen.add(r.staff)
            require(
                (r.read or not (r.write or r.block)) and (r.write or not r.fit),
                "Confira as permissões de leitura e alteração.",
            )
        require(
            not f.home or any(r.staff == f.home and r.read for r in f.rights),
            "A agenda inicial precisa estar disponível para consulta.",
        )
        data = f.model_dump(exclude={"op", "key"})
        return self.put("grants", f.email, dict(data, version=version))

    def record_block(self, action, blocks):
        first = blocks[0]
        event = dict(
            first,
            day=min(b["day"] for b in blocks),
            until=max(b["day"] for b in blocks),
            count=len(blocks),
            actor=self.actor,
            at=self.now.isoformat(),
            action=action,
            all=first.get("all", False),
            kind=first.get("kind", "Bloqueio"),
        )
        self.db.execute(
            "INSERT INTO agenda_block_history(body) VALUES(?::jsonb)", (canonical(event),)
        )
        self.block_history.insert(0, event)

    def block(self, f):
        if f.all:
            allowed(self.manager)
            require(f.staff is None, "Para fechar o salão, selecione toda a equipe.")
        else:
            require(f.staff, "Escolha uma profissional.")
            allowed(self.can(f.staff, "block"))
            require(f.staff in self.state["staff"], "Escolha uma profissional.")
        start = date.fromisoformat(f.day)
        count = (date.fromisoformat(f.until or f.day) - start).days + 1
        require(f.end > f.start and 1 <= count <= 366, "Revise o intervalo do bloqueio.")
        days = {(start + timedelta(days=i)).isoformat() for i in range(count)}
        data = f.model_dump(exclude={"op", "key", "until"})
        data.update(series=uuid4().hex, actor=self.actor, at=self.now.isoformat())
        for visit in self.state["visits"].values():
            if visit["day"] not in days or visit["status"] == "cancelled":
                continue
            for item in visit["items"]:
                if blocks_staff(data, item["staff"]) and intersects(data, item):
                    label = span_label(dict(item, day=visit["day"]))
                    conflict(f"Há atendimento em {label}. Remarque antes de bloquear.")
        if any(
            (f.all or blocks_staff(b, f.staff)) and b["day"] in days and intersects(data, b)
            for b in self.state["blocks"].values()
        ):
            conflict("Já há um bloqueio nesse período.")
        created = []
        for day in sorted(days):
            key = uuid4().hex
            block = dict(data, day=day, id=key)
            self.put("blocks", key, block)
            created.append(block)
        self.record_block("block", created)
        return dict(id=created[0]["id"], ids=[b["id"] for b in created])

    def unblock(self, f):
        block = self.state["blocks"].get(f.id)
        allowed(block)
        selected = [block]
        if f.series and block.get("series"):
            selected = [
                b for b in self.state["blocks"].values() if b.get("series") == block["series"]
            ]
        for b in selected:
            allowed(self.manager if b.get("all") else self.can(b["staff"], "block"))
        for b in selected:
            self.db.execute("DELETE FROM agenda_records WHERE kind='blocks' AND id=?", (b["id"],))
            del self.state["blocks"][b["id"]]
        self.record_block("unblock", selected)
        return {"id": f.id, "ids": [b["id"] for b in selected]}

    def ensure_unlinked(self, conversation):
        if self.db.execute("SELECT to_regclass('public.private_drafts')").fetchone()[0]:
            from .assist import private_chats

            allowed(conversation not in private_chats(self.db))
        allowed(
            self.db.execute(
                "SELECT 1 FROM conversation_operation_ids WHERE opaque_id=?", (conversation,)
            ).fetchone()
        )
        if any(c["conversation"] == conversation for c in self.state["customers"].values()):
            conflict("Esta conversa já tem uma ficha vinculada.")

    def link(self, f):
        old = self.state["customers"].get(f.id)
        allowed(self.care and old)
        version = edited(old, f.version)
        if old["conversation"]:
            conflict("Esta ficha já tem uma conversa vinculada.")
        self.ensure_unlinked(f.conversation)

        # Customer identifiers are selected by staff, never inferred. Refuse even
        # an explicit selection when the review screen cannot distinguish two cards.
        def reference(customer):
            return max(
                (
                    (v["day"], v["start"], self.state["staff"][v["items"][0]["staff"]]["name"])
                    for v in self.state["visits"].values()
                    if v["customer"] == customer and v["status"] != "cancelled"
                ),
                default=None,
            )

        def contact(c):
            return c["name"].casefold(), "".join(filter(str.isdigit, c["phone"]))

        if any(
            other["id"] != f.id
            and contact(other) == contact(old)
            and reference(other["id"]) == reference(f.id)
            for other in self.state["customers"].values()
        ):
            conflict("Há fichas sem distinção suficiente. Confira os cadastros antes de vincular.")
        from . import crm

        crm.relink(self, f)
        return self.put("customers", f.id, dict(old, conversation=f.conversation, version=version))

    def customer(self, f, *, from_profile=False):
        customers = self.state["customers"]
        allowed(not self.schedule_only or not f.preferences)
        allowed(
            self.full or self.reception or any(self.can(k, "write") for k in self.state["staff"])
        )
        old = customers.get(f.id)
        if f.id:
            allowed(self.care and old)
        version = edited(old, f.version)
        conversation = (old or {}).get("conversation")
        if "conversation" in f.model_fields_set:
            # Editing contact details must never assign, replace or clear ownership.
            allowed((self.full or (self.reception and from_profile)) and not old)
            conversation = f.conversation
            if conversation:
                self.ensure_unlinked(conversation)
        if self.ai:
            allowed(conversation and not old)
        if self.modules is not None and old and conversation and old["phone"] != f.phone:
            peer = self.db.execute(
                "SELECT peer FROM whatsapp_threads WHERE id=?", (conversation,)
            ).fetchone()
            if forms.standard_phone(f.phone) != forms.standard_phone(
                peer[0] if peer else old["phone"]
            ):
                conflict("Este cadastro tem uma conversa vinculada. Mantenha o número da titular.")
        if (
            self.modules is not None
            and old
            and (forms.standard_phone(old["phone"]) != forms.standard_phone(f.phone))
        ):
            from . import tasks

            tasks.changed_destination(self, f.id)
        key = f.id or uuid4().hex
        if conversation and not old:
            from . import crm

            if self.modules is not None and not self.ai and not from_profile:
                source = crm._cards(self).get(crm._linked(self.db, conversation))
                crm.review_source(self, f, source)
            key, version = crm.promote(self.db, conversation)
        return self.put(
            "customers",
            key,
            dict(
                id=key,
                version=version,
                name=f.name,
                phone=f.phone,
                preferences=f.preferences,
                conversation=conversation,
                author=(old or {}).get("author", self.actor),
            ),
        )

    def linked(self, opaque, contact):
        return opaque and self.state["customers"].get(contact, {}).get("conversation") == opaque

    def previous(self, f):
        old = self.state["visits"].get(f.id)
        if f.id:
            allowed(old and all(self.can(i["staff"], "write") for i in old["items"]))
            if not self.ai and self.schedule_only:
                allowed(old["status"] not in {"done", "missed", "cancelled"})
            if self.ai:
                allowed(old["sender"] in (None, old["customer"]))
                allowed(self.linked(f.conversation, old["customer"]))
                allowed(old["status"] in {"booked", "pending", "confirmed"})
                allowed(
                    (old["day"], old["start"])
                    > (self.now.date().isoformat(), self.now.hour * 60 + self.now.minute)
                )
        edited(old, f.version)
        if old and old["status"] == "cancelled":
            conflict("Esta visita já foi cancelada. Faça uma nova marcação.")
        return old

    def save_visit(self, visit, description, *, removed_stage=None):
        old = self.state["visits"].get(visit["id"])
        previous = old["items"] if old else []
        entry = dict(
            at=self.now.isoformat(),
            actor=self.actor,
            text=description,
            scope=sorted({i["staff"] for i in previous + visit["items"]}),
        )
        visit["history"] = [entry, *visit["history"]]
        visit["version"] += 1
        from . import crm_leads

        if self.modules is None or "pipeline" in self.modules:
            crm_leads.scheduled(self.db, visit, old, removed_stage=removed_stage)
        return self.put("visits", visit["id"], visit)

    def status(self, f):
        old = self.previous(f)
        allowed(not self.ai or f.status in {"confirmed", "cancelled"})
        if f.status in {"active", "done", "missed"}:
            limit = old["end" if f.status == "done" else "start"]
            require(
                (old["day"], limit)
                <= (self.now.date().isoformat(), self.now.hour * 60 + self.now.minute),
                "Aguarde o fim da visita para finalizar."
                if f.status == "done"
                else "Aguarde o horário marcado para registrar presença ou falta.",
            )
        if old["status"] == f.status:
            return {"id": old["id"]}
        return self.save_visit(
            dict(old, status=f.status), f"{STATUS[old['status']]} → {STATUS[f.status]}"
        )

    def cancel_stage(self, f):
        # Deleting one item never re-quotes, moves, confirms or reassigns the others.
        allowed(self.ai and self.own_agenda)
        old = self.previous(f)
        removed = [i for i in old["items"] if i["service"] == f.service]
        allowed(len(removed) == 1 and len(old["items"]) > 1)
        items = [i for i in old["items"] if i["service"] != f.service]
        visit = dict(old, items=items, **window(items))
        item = removed[0]
        return self.save_visit(
            visit,
            f"Cancelada apenas a etapa {item['name']} das {clock(item['start'])}"
            f" · Visita mantida em {span_label(visit)}",
            removed_stage=item["service"],
        )

    def openings(self, f):
        staff = self.state["staff"]
        requested = f.staff if f.staff is not None else [k for k in staff if self.can(k, "write")]
        allowed(all(k in staff and self.can(k, "write") for k in requested))
        allowed(not f.customer or f.customer in self.bookable())
        today = self.now.date().isoformat()
        if f.day < today:
            return {"alternatives": []}
        start = f.start
        if f.day == today:
            start = max(start, self.now.hour * 60 + self.now.minute + 1)
        availability = Availability(self.state, f.customer)
        alternatives = []
        for key in dict.fromkeys(requested):
            person = staff[key]
            items = [
                dict(s, staff=person["id"], start=0, end=s["minutes"])
                for s in person["skills"]
                if s["service"] in self.services and (not f.service or s["service"] == f.service)
            ]
            option = availability.next_opening(f.day, person, items, start)
            if option:
                alternatives.append(option)
        return {"alternatives": sorted(alternatives, key=lambda o: o["start"])}

    def bookable(self):
        if self.staff_contacts_only:
            return {c["id"] for c in self.visible()[1]}
        if self.schedule_only:
            return self.state["customers"].keys()
        return {c["id"] for c in self.visible()[1]}

    def visit(self, f):
        old = self.previous(f)
        if f.publication is not None and f.publication != self.profile.version:
            conflict("O catálogo mudou. Confira os serviços e valores antes de salvar.")
        allowed(not self.ai or (not f.fit and f.status in {"confirmed", "booked"}))
        require(f.status != "cancelled", "Use a ação de cancelar para liberar o horário.")
        if self.ai:
            if old:
                allowed((old["customer"], old["sender"]) == (f.customer, f.sender))
            if f.customer is not None or f.sender:
                allowed(
                    isinstance(f.customer, str)
                    and self.linked(f.conversation, f.sender or f.customer)
                )
                allowed(old or not f.sender)
        else:
            visible = self.bookable()
            if self.schedule_only:
                allowed(not f.note and f.sender == (old or {}).get("sender"))
                if old and f.op == "visit":
                    allowed(f.customer == old["customer"])
                if f.op == "visit":
                    allowed(f.status in {"booked", "pending", "confirmed"})
            allowed(not isinstance(f.customer, str) or f.customer in visible)
            allowed(not f.sender or f.sender in visible)

        items = []
        for req in f.items:
            allowed(self.can(req.staff, "write") and (not f.fit or self.can(req.staff, "fit")))
            staff = self.state["staff"].get(req.staff)
            service = self.services.get(req.service)
            require(staff, "Escolha uma profissional.")
            if req.staffVersion is not None and req.staffVersion != staff["version"]:
                conflict("A configuração da profissional mudou. Confira a duração do serviço.")
            require(service, "Confira o serviço e a variante na publicação atual.")
            item = service_item(staff, service, req.start)
            require(
                not any(incompatible(item, other) for other in items),
                "Escolha profissionais diferentes ou horários consecutivos.",
            )
            require(
                all(
                    not intersects(item, other) or simultaneous(item, other, self.state["pairs"])
                    for other in items
                ),
                "Estes serviços não podem ocorrer juntos. Escolha horários consecutivos.",
            )
            items.append(item)
        items.sort(key=lambda i: i["start"])
        span = window(items)
        customer = f.customer if isinstance(f.customer, str) else None
        availability = Availability(self.state, customer, f.id)
        if f.op == "slots":
            return {"alternatives": availability.slots(f.day, items, self.now)}
        require(f.customer, "Escolha uma cliente.")
        if (f.day, span["start"]) <= (
            self.now.date().isoformat(),
            self.now.hour * 60 + self.now.minute,
        ):
            conflict(
                "Esse horário já passou. Escolha um horário futuro.",
                availability.slots(f.day, items, self.now),
            )
        require(
            f.status in {"booked", "pending", "confirmed"},
            "A visita futura só pode ficar agendada, a confirmar ou confirmada.",
        )
        problem = availability.check(f.day, items, f.fit)
        if problem:
            conflict(problem, availability.slots(f.day, items, self.now))

        if not customer:
            customer = self.customer(
                forms.Customer(op="customer", key=f.key, **f.customer.model_dump())
            )["id"]
        origin = "WhatsApp" if self.ai else "Recepção"
        visit = dict(
            **span,
            day=f.day,
            customer=customer,
            sender=f.sender,
            items=items,
            status=f.status,
            id=f.id or uuid4().hex,
            version=f.version or 0,
            fit=f.fit,
            note=(old or {}).get("note", "") if self.ai or self.schedule_only else f.note,
            history=old["history"] if old else [],
            origin=old["origin"] if old else origin,
        )
        # A repeated manual review is not a new event. Keep the receipt for
        # retries, but do not change the record, its history or the polling tag.
        if (
            old
            and not self.ai
            and all(
                old.get(k) == visit[k]
                for k in ("day", "customer", "sender", "items", "status", "fit", "note")
            )
        ):
            return dict(id=old["id"], unchanged=True)
        labels = " + ".join(
            f"{i['name']} com {self.state['staff'][i['staff']]['name']}" for i in items
        )
        before = f"Remarcada de {span_label(old)} para " if old else "Criada para "
        if old and span_label(old) == span_label(visit):
            before = "Alterada em "
        special = "Encaixe autorizado · " if f.fit else ""
        return self.save_visit(
            visit, f"{special}{before}{span_label(visit)} · {labels} · {STATUS[f.status]}"
        )

    def authorize_receipt(self, f, result):
        # The idempotency key refers to a past command, not a permanent access grant.
        if self.manager:
            return
        if f.op in {"visit", "status", "cancel_stage"}:
            visit = self.state["visits"].get(result["id"])
            allowed(visit and all(self.can(i["staff"], "write") for i in visit["items"]))
            if self.ai:
                allowed(visit["sender"] in (None, visit["customer"]))
                allowed(self.linked(f.conversation, visit["customer"]))
        elif f.op == "customer":
            if self.ai:
                allowed(self.linked(f.conversation, result["id"]))
            else:
                allowed(result["id"] in {c["id"] for c in self.visible()[1]})
        elif f.op == "link":
            allowed(self.care)
        elif f.op == "block":
            allowed(not f.all and self.can(f.staff, "block"))
        elif f.op == "unblock":
            allowed(
                any(
                    e["action"] == "unblock"
                    and e["id"] in result.get("ids", [result["id"]])
                    and self.can(e["staff"], "block")
                    for e in self.block_history
                )
            )
        else:
            allowed(False)

    def apply(self, f):
        allowed(self.writable)
        if self._slot_query is not None:
            allowed(f is self._slot_query and f.op == "slots")
        if f.op == "lookup":
            return self.lookup(f)
        if self.schedule_only:
            allowed(f.op in {"visit", "slots", "next", "status"})
        if f.op == "cancel_stage":
            allowed(self.ai and self.own_agenda)
        if not self.own_agenda and f.op in {"visit", "status", "slots", "next", "block", "unblock"}:
            raise HTTPException(409, "Confirme a vaga na agenda oficial.")
        if self.ai:
            allowed(
                f.op in {"customer", "slots", "visit", "status", "cancel_stage"} and f.conversation
            )
        handlers = {
            "staff": self.staff,
            "grant": self.grant,
            "customer": self.customer,
            "pairs": self.pairs,
            "link": self.link,
            "block": self.block,
            "unblock": self.unblock,
            "visit": self.visit,
            "status": self.status,
            "cancel_stage": self.cancel_stage,
        }
        if f.op == "next":
            return self.openings(f)
        if f.op == "slots":
            return self.visit(f)
        digest = sha256(canonical(f.model_dump(exclude_unset=True)).encode()).hexdigest()
        previous = self.db.execute(
            "SELECT digest,result FROM agenda_receipts WHERE actor=? AND operation=?",
            (self.actor, f.key),
        ).fetchone()
        if previous:
            if previous[0] != digest:
                conflict("Esta operação já foi usada. Confira a agenda antes de tentar de novo.")
            self.authorize_receipt(f, previous[1])
            return previous[1]
        result = handlers[f.op](f)
        self.db.execute(
            "INSERT INTO agenda_receipts VALUES(?,?,?,?::jsonb)",
            (self.actor, f.key, digest, canonical(result)),
        )
        if f.op != "visit" or not result.get("unchanged"):
            self.revision = self.db.execute(
                "UPDATE agenda_control SET revision=revision+1 RETURNING revision"
            ).fetchone()[0]
        return result


def snapshot(store, member):
    with store._connect() as db:
        return Book(store, db, member).snapshot()


def execute(store, member, payload, *, ai=False):
    allowed(ai == (member is None))
    try:
        # Keep this internal command out of the public reception API.
        form = (
            forms.CancelStage.model_validate(payload)
            if ai and isinstance(payload, dict) and payload.get("op") == "cancel_stage"
            else forms.parse(payload)
        )
        if "\\u0000" in canonical(payload):
            raise ValueError()
    except (ValueError, TypeError):
        raise HTTPException(422, "Revise os dados, os horários e o telefone com DDD.") from None
    with store.journal.lock:
        allowed(not ai or not store.paused)
        with store._connect() as db:
            lookup = (
                ai and form.op == "slots" and getattr(store, "enabled_modules", None) is not None
            )
            book = Book(store, db, member, lock=True, slot_query=form if lookup else None)
            result = book.apply(form)
        if book.publication:
            store.profile.apply(book.publication)
            return dict(snapshot(store, member), result=result)
        if form.op in {"slots", "next", "lookup"}:
            return result
        return dict(book.snapshot(), result=result)


def install(app, access, accounts):
    def members(store, member, db):
        rows = db.execute(
            "SELECT email,role FROM accounts WHERE company=%s AND email<>%s "
            "AND active ORDER BY email FOR SHARE",
            (member["company"], member["email"]),
        ).fetchall()

        protected = getattr(store, "team_managers", ())
        return [row for row in rows if row["email"] not in protected]

    @app.get("/api/agenda")
    def read_agenda(request: Request):
        with access(request) as (store, member):
            data = snapshot(store, member)
            if data["manager"]:
                with accounts._connect() as db:
                    data["accounts"] = members(store, member, db)
            if not getattr(store, "manual_only", False):
                return data
            # Recompute the exact authorized representation before honoring a poll.
            # No server-side cache. The digest includes the user and company so even
            # identical schedules have separate validators across account boundaries.
            response = JSONResponse(data)
            scope = [member["company"], member["email"], member["role"]]
            digest = sha256(canonical(scope).encode())
            digest.update(response.body)
            tag = f'W/"{digest.hexdigest()}"'
            if request.headers.getlist("if-none-match") == [tag]:
                return Response(status_code=304, headers={"ETag": tag})
            response.headers["ETag"] = tag
            return response

    @app.post("/api/agenda")
    def change_agenda(request: Request, payload: dict):
        with access(request, True) as (store, member):
            if not manager_access(store, member):
                return execute(store, member, payload)
            with accounts._connect() as db:
                directory = members(store, member, db)
                if payload.get("op") == "grant":
                    allowed(
                        any(
                            m["email"] == payload.get("email")
                            and (not payload.get("reception") or m["role"] == "operator")
                            for m in directory
                        )
                    )
                return dict(execute(store, member, payload), accounts=directory)
