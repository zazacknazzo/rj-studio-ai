"""Opt-in schedule for an isolated company. One transaction includes the exact receipt."""

from datetime import date, datetime, timedelta
from hashlib import sha256
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi import HTTPException, Request

from rj_studio_ai.knowledge_versions import canonical

from . import agenda_forms as forms
from .agenda_catalog import append_services, offers
from .agenda_rules import (
    STATUS,
    Availability,
    conflict,
    incompatible,
    intersects,
    outside,
    require,
    service_item,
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
        CREATE TABLE IF NOT EXISTS agenda_receipts (
            actor text NOT NULL, operation text NOT NULL, digest text NOT NULL,
            result jsonb NOT NULL, PRIMARY KEY(actor,operation)
        )
    """)


def manager(store, email, zone="America/Sao_Paulo"):
    ZoneInfo(zone)
    with store._connect() as db:
        db.execute(
            "INSERT INTO agenda_control VALUES(1,?,?,1) ON CONFLICT DO NOTHING",
            (email.lower(), zone),
        )


def restricted(store, member):
    with store._connect() as db:
        return (
            member["role"] != "operator"
            or not db.execute(
                "SELECT 1 FROM agenda_control WHERE manager=?", (member["email"],)
            ).fetchone()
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
    def __init__(self, store, db, member, *, lock=False):
        self.db = db
        self.profile = store.profile
        self.state = {group: {} for group in GROUPS}
        # Every competing writer acquires this company row before reading any occupation,
        # grant, receipt or editorial version. The transaction also uses PgStore's witness.
        row = db.execute(
            "SELECT manager,zone,revision FROM agenda_control" + (" FOR UPDATE" if lock else "")
        ).fetchone()
        allowed(row)
        self.owner, zone, self.revision = row
        self.now = datetime.now(ZoneInfo(zone))
        self.services = {s["id"]: s for s in offers(self.profile.edition)}
        for group, key, body in db.execute("SELECT kind,id,body FROM agenda_records ORDER BY seq"):
            self.state[group][key] = body
        self.ai = member is None
        if member is not None:
            allowed(store.channel == "simulation-" + member["company"])
        self.actor = "Lívia" if self.ai else member["email"]
        self.writable = self.ai or member["role"] == "operator"
        self.manager = self.writable and self.actor == self.owner
        grant = self.state["grants"].get(self.actor, {})
        self.home = grant.get("home")
        self.rights = {r["staff"]: r for r in grant.get("rights", [])}
        self.full = self.manager or self.ai
        self.publication = None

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
                conversation=c["conversation"] if self.full else None,
                preferences="" if self.ai else c["preferences"],
            )
            for key, c in self.state["customers"].items()
            if self.full or key in seen or (can_register and c["author"] == self.actor)
        ]
        return visits, customers

    def snapshot(self):
        visits, customers = self.visible()
        return dict(
            manager=self.manager,
            home=self.home,
            revision=self.revision,
            today=self.now.date().isoformat(),
            now=self.now.hour * 60 + self.now.minute,
            publication=self.profile.version,
            services=list(self.services.values()),
            staff=[
                dict(
                    s,
                    write=self.can(k, "write"),
                    block=self.can(k, "block"),
                    fit=self.can(k, "fit"),
                )
                for k, s in self.state["staff"].items()
                if self.can(k, "read")
            ],
            grants=list(self.state["grants"].values()) if self.manager else [],
            customers=customers,
            visits=visits,
            blocks=[b for b in self.state["blocks"].values() if self.can(b["staff"], "read")],
        )

    def put(self, group, key, body):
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
            self.publication = append_services(self.db, self.profile, self.actor, f.newServices)
        return self.put("staff", data["id"], data)

    def grant(self, f):
        allowed(self.manager and f.email != self.owner)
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

    def block(self, f):
        allowed(self.can(f.staff, "block"))
        require(f.staff in self.state["staff"], "Escolha uma profissional.")
        start = date.fromisoformat(f.day)
        count = (date.fromisoformat(f.until or f.day) - start).days + 1
        require(f.end > f.start and 1 <= count <= 366, "Revise o intervalo do bloqueio.")
        days = {(start + timedelta(days=i)).isoformat() for i in range(count)}
        data = f.model_dump(exclude={"op", "key", "until"})
        for visit in self.state["visits"].values():
            if visit["day"] not in days or visit["status"] == "cancelled":
                continue
            for item in visit["items"]:
                if item["staff"] == f.staff and intersects(data, item):
                    label = span_label(dict(item, day=visit["day"]))
                    conflict(f"Há atendimento em {label}. Remarque antes de bloquear.")
        if any(
            b["staff"] == f.staff and b["day"] in days and intersects(data, b)
            for b in self.state["blocks"].values()
        ):
            conflict("Já há um bloqueio nesse período.")
        ids = []
        for day in sorted(days):
            key = uuid4().hex
            self.put("blocks", key, dict(data, day=day, id=key))
            ids.append(key)
        return dict(id=ids[0], ids=ids)

    def unblock(self, f):
        block = self.state["blocks"].get(f.id)
        allowed(block and self.can(block["staff"], "block"))
        self.db.execute("DELETE FROM agenda_records WHERE kind='blocks' AND id=?", (f.id,))
        del self.state["blocks"][f.id]
        return {"id": f.id}

    def customer(self, f):
        customers = self.state["customers"]
        allowed(self.full or any(self.can(k, "write") for k in self.state["staff"]))
        old = customers.get(f.id)
        if f.id:
            allowed(self.manager and old)
        version = edited(old, f.version)
        conversation = (old or {}).get("conversation")
        if "conversation" in f.model_fields_set:
            allowed(self.full)
            conversation = f.conversation
        if self.ai:
            allowed(conversation and not old)
        if conversation:
            allowed(
                self.db.execute(
                    "SELECT 1 FROM conversation_operation_ids WHERE opaque_id=?", (conversation,)
                ).fetchone()
            )
            if any(
                c["id"] != f.id and c["conversation"] == conversation for c in customers.values()
            ):
                conflict("Esta conversa já tem uma ficha vinculada.")
        key = f.id or uuid4().hex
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
            if self.ai:
                allowed(self.linked(f.conversation, old["sender"] or old["customer"]))
                allowed(old["status"] in {"booked", "pending", "confirmed"})
                allowed(
                    (old["day"], old["start"])
                    >= (self.now.date().isoformat(), self.now.hour * 60 + self.now.minute)
                )
        edited(old, f.version)
        if old and old["status"] == "cancelled":
            conflict("Esta visita já foi cancelada. Faça uma nova marcação.")
        return old

    def save_visit(self, visit, description):
        previous = self.state["visits"].get(visit["id"], {}).get("items", [])
        entry = dict(
            at=self.now.isoformat(),
            actor=self.actor,
            text=description,
            scope=sorted({i["staff"] for i in previous + visit["items"]}),
        )
        visit["history"] = [entry, *visit["history"]]
        visit["version"] += 1
        return self.put("visits", visit["id"], visit)

    def status(self, f):
        old = self.previous(f)
        allowed(not self.ai or f.status in {"confirmed", "cancelled"})
        if old["status"] == f.status:
            return {"id": old["id"]}
        return self.save_visit(
            dict(old, status=f.status), f"{STATUS[old['status']]} → {STATUS[f.status]}"
        )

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
            visible = {c["id"] for c in self.visible()[1]}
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
            items.append(item)
        items.sort(key=lambda i: i["start"])
        span = window(items)
        customer = f.customer if isinstance(f.customer, str) else None
        availability = Availability(self.state, customer, f.id)
        if f.op == "slots":
            return {"alternatives": availability.slots(f.day, items, self.now)}
        require(f.customer, "Escolha uma cliente.")
        if self.ai:
            allowed(
                (f.day, span["start"])
                >= (self.now.date().isoformat(), self.now.hour * 60 + self.now.minute)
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
            note=(old or {}).get("note", "") if self.ai else f.note,
            history=old["history"] if old else [],
            origin=old["origin"] if old else origin,
        )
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

    def apply(self, f):
        allowed(self.writable)
        if self.ai:
            allowed(f.op in {"customer", "slots", "visit", "status"} and f.conversation)
        handlers = {
            "staff": self.staff,
            "grant": self.grant,
            "customer": self.customer,
            "block": self.block,
            "unblock": self.unblock,
            "visit": self.visit,
            "status": self.status,
        }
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
            return previous[1]
        result = handlers[f.op](f)
        self.db.execute(
            "INSERT INTO agenda_receipts VALUES(?,?,?,?::jsonb)",
            (self.actor, f.key, digest, canonical(result)),
        )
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
        form = forms.parse(payload)
        if "\\u0000" in canonical(payload):
            raise ValueError()
    except (ValueError, TypeError):
        raise HTTPException(422, "Revise os dados, os horários e o telefone com DDD.") from None
    with store.journal.lock:
        allowed(not ai or not store.paused)
        with store._connect() as db:
            book = Book(store, db, member, lock=True)
            result = book.apply(form)
        if book.publication:
            store.profile.apply(book.publication)
            return dict(snapshot(store, member), result=result)
        if form.op == "slots":
            return result
        return dict(book.snapshot(), result=result)


def install(app, access, accounts):
    def members(member, db):
        return db.execute(
            "SELECT email,role FROM accounts WHERE company=%s AND email<>%s "
            "AND active ORDER BY email FOR SHARE",
            (member["company"], member["email"]),
        ).fetchall()

    @app.get("/api/agenda")
    def read_agenda(request: Request):
        with access(request) as (store, member):
            data = snapshot(store, member)
            if data["manager"]:
                with accounts._connect() as db:
                    data["accounts"] = members(member, db)
            return data

    @app.post("/api/agenda")
    def change_agenda(request: Request, payload: dict):
        with access(request, True) as (store, member):
            if restricted(store, member):
                return execute(store, member, payload)
            with accounts._connect() as db:
                directory = members(member, db)
                if payload.get("op") == "grant":
                    allowed(payload.get("email") in [m["email"] for m in directory])
                return dict(execute(store, member, payload), accounts=directory)
