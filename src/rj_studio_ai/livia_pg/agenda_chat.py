"""Scheduling authority of the capture-only channel.

No model can execute an operation. A query issues short-lived concrete choices.
Exactly one accepted reply in the same conversation can consume a choice, and
only after the original prompt reached the transport. A second message with
that code reads the saved receipt even if the first confirmation was lost.
"""

import json
import re
import secrets
import unicodedata
from datetime import date, timedelta
from uuid import uuid4

from fastapi import HTTPException

from . import agenda


def migrate(db):
    db.execute("""CREATE TABLE IF NOT EXISTS agenda_choices (
        inbound bigint REFERENCES messages(id) ON DELETE CASCADE,
        code text NOT NULL,
        control bigint NOT NULL,
        published bigint NOT NULL,
        issued timestamptz DEFAULT now() NOT NULL,
        command text NOT NULL,
        receipt text,
        PRIMARY KEY(inbound,code)
    )""")


def current_delivery(db, inbound):
    """The audited proof is persisted with this inbound, including on receipt replay."""
    row = db.execute(
        """SELECT t.details::jsonb->'evidence'->'agenda_proof',i.opaque_id
        FROM private_turns t JOIN messages m ON m.id=t.inbound
        JOIN conversation_operation_ids i ON i.conversation_id=m.conversation_id
        WHERE t.inbound=?""",
        (inbound,),
    ).fetchone()
    if not row or not row[0]:
        return False
    proof, opaque = row
    if proof.get("kind") != "receipt":
        return True
    receipt = proof.get("saved") or {}
    return bool(
        db.execute(
            """SELECT 1 FROM agenda_records v JOIN agenda_records c
        ON c.kind='customers' AND c.id=coalesce(v.body->>'sender',v.body->>'customer')
        WHERE v.kind='visits' AND v.id=? AND v.body->>'version'=?
        AND c.body->>'conversation'=?""",
            (receipt.get("id"), str(receipt.get("version")), opaque),
        ).fetchone()
    )


def _plain(text):
    return "".join(
        c for c in unicodedata.normalize("NFD", text.casefold()) if not unicodedata.combining(c)
    )


def _has(text, term):
    return bool(re.search(r"\b" + re.escape(_plain(term)) + r"\b", text))


def _day(text, today):
    if "amanha" in text:
        return (today + timedelta(days=2 if "depois de" in text else 1)).isoformat()
    if "hoje" in text:
        return today.isoformat()
    parts = re.search(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{4}))?\b", text)
    if not parts:
        return None
    d, m, y = parts.groups()
    try:
        return date(int(y or today.year), int(m), int(d)).isoformat()
    except ValueError:
        return None


def _start(text):
    matches = re.findall(r"\b([01]?\d|2[0-3])(?:h\s*(\d\d)?|:(\d\d))\b", text)
    if len(matches) != 1:
        return None
    h, m, minute = matches[0]
    mm = int(m or minute or 0)
    return int(h) * 60 + mm if mm < 60 else None


def _label(day, start):
    return f"{date.fromisoformat(day):%d/%m/%Y} às {start // 60:02d}h{start % 60:02d}"


def _bound(visit, customer):
    return customer and (visit["sender"] or visit["customer"]) == customer["id"]


def _visit_label(visit):
    names = " + ".join(item["name"] for item in visit["items"])
    return names + " em " + _label(visit["day"], visit["start"])


def _acceptance(body):
    if re.search(r"\b(nao|mas|talvez|se|ou|para|quero|cancelar|depois|pare)\b", _plain(body)):
        return None
    return re.fullmatch(
        r"confirmo\s+(\d{6})(?:,?\s+meu nome é ([^\W\d_]+(?: [^\W\d_]+){1,5}))?[.!]?",
        body.strip(),
        re.I,
    )


def _choice(db, opaque, code, inbound, control, publication):
    # The code alone is not a credential. No lookup by name, phone or visit id.
    return db.execute(
        """SELECT c.inbound,c.command,c.receipt,
          c.issued > clock_timestamp()-interval '10 minutes'
          AND c.control=? AND c.published=?
          AND p.automation_revision=n.automation_revision
          AND NOT EXISTS (SELECT 1 FROM messages x WHERE x.conversation_id=i.conversation_id
             AND x.direction='inbound' AND x.id>c.inbound AND x.id<?)
        FROM agenda_choices c
        JOIN messages m ON m.id=c.inbound
        JOIN conversation_operation_ids i ON i.conversation_id=m.conversation_id
        JOIN message_processing p ON p.inbound_message_id=c.inbound
        JOIN message_processing n ON n.inbound_message_id=?
        JOIN messages o ON o.in_reply_to_message_id=c.inbound
        JOIN outbound_deliveries d ON d.outbound_message_id=o.id
        WHERE i.opaque_id=? AND c.code=? AND d.state='accepted' AND position(? in o.body)>0
        ORDER BY c.inbound DESC LIMIT 1""",
        (control, publication, inbound, inbound, opaque, code, code),
    ).fetchone()


class CaptureTurn:
    def __init__(self, store, db, inbound):
        self.store, self.db, self.inbound = store, db, inbound
        self.view = agenda.snapshot(store, None)
        self.opaque = db.execute(
            "SELECT opaque_id FROM conversation_operation_ids i JOIN messages m "
            "ON i.conversation_id=m.conversation_id WHERE m.id=?",
            (inbound,),
        ).fetchone()[0]
        contacts = [c for c in self.view["customers"] if c["conversation"] == self.opaque]
        if len(contacts) > 1:
            raise ValueError("Vínculo ambíguo")
        self.customer = contacts[0] if contacts else None
        self.today = self.view["today"]
        self.future = sorted(
            (
                v
                for v in self.view["visits"]
                if _bound(v, self.customer)
                and v["status"] in ("booked", "pending", "confirmed")
                and (v["day"], v["start"]) >= (self.today, self.view["now"])
            ),
            key=lambda v: (v["day"], v["start"]),
        )

    def run(self, **payload):
        return agenda.execute(
            self.store, None, dict(payload, conversation=self.opaque, key=str(uuid4())), ai=True
        )

    def versions(self, command):
        team = {i["staff"] for i in command.get("items", [])}
        return dict(
            customer=(self.customer or {}).get("version"),
            staff={s["id"]: s["version"] for s in self.view["staff"] if s["id"] in team},
        )

    def issue(self, command):
        # Never reassign a code within this conversation, including across restarts.
        while True:
            code = str(100_000 + secrets.randbelow(900_000))
            if not self.db.execute(
                "SELECT 1 FROM agenda_choices c JOIN messages m ON m.id=c.inbound "
                "JOIN conversation_operation_ids i ON i.conversation_id=m.conversation_id "
                "WHERE i.opaque_id=? AND c.code=?",
                (self.opaque, code),
            ).fetchone():
                break
        self.db.execute(
            "INSERT INTO agenda_choices(inbound,code,control,published,command) VALUES(?,?,?,?,?)",
            (
                self.inbound,
                code,
                self.store.revision,
                self.store.profile.version,
                json.dumps(dict(command, team=self.versions(command))),
            ),
        )
        return code

    def accept(self, code, name):
        row = _choice(
            self.db,
            self.opaque,
            code,
            self.inbound,
            self.store.revision,
            self.store.profile.version,
        )
        if not row:
            return dict(kind="expired")
        original, command, receipt, valid = row
        action = json.loads(command)
        if receipt:
            return self.proof(json.loads(receipt))
        if not valid or action.pop("owner") != (self.customer or {}).get("id"):
            return dict(kind="expired")
        if action.pop("team") != self.versions(action):
            return dict(kind="expired")
        if self.customer is None:
            if not name or len(name) > 80:
                return dict(kind="need_name", code=self.issue(dict(action, owner=None)))
            created = self.run(
                op="customer", name=name, phone=self.store.customer(self.opaque), preferences=""
            )
            self.customer = next(
                c for c in created["customers"] if c["id"] == created["result"]["id"]
            )
        elif name:
            # A linked account cannot change recipient by appending a name.
            return None
        if action["op"] == "visit":
            action.setdefault("customer", self.customer["id"])
        try:
            saved = self.run(**action)
        except HTTPException as exc:
            if exc.status_code != 409 or not isinstance(exc.detail, dict):
                raise
            return dict(
                kind="conflict",
                alternatives=[_label(v["day"], v["start"]) for v in exc.detail["alternatives"][:3]],
            )
        current = next(v for v in saved["visits"] if v["id"] == saved["result"]["id"])
        receipt = dict(id=current["id"], version=current["version"])
        self.db.execute(
            "UPDATE agenda_choices SET receipt=? WHERE inbound=? AND code=?",
            (json.dumps(receipt), original, code),
        )
        self.view = saved
        return self.proof(receipt)

    def proof(self, receipt):
        for visit in self.view["visits"]:
            if (
                visit["id"] == receipt["id"]
                and _bound(visit, self.customer)
                and visit["version"] == receipt["version"]
            ):
                return dict(
                    kind="receipt",
                    saved=receipt,
                    visit=_visit_label(visit),
                    cancelled=visit["status"] == "cancelled",
                )
        return dict(kind="expired")

    def consult(self, text):
        if match := _acceptance(text):
            return self.accept(*match.groups())
        text = _plain(text)
        if re.search(r"\b(mae|amiga|filha|irma|outra pessoa|terceir[oa]|minha esposa)\b", text):
            return None
        if re.search(r"\b(confirmo|sim|pode marcar)\b", text):
            return dict(kind="expired")
        day = _day(text, date.fromisoformat(self.today))
        start = _start(text)
        if re.search(r"\b(remarcar|reagendar|cancelar|confirmar|alterar|mudar|trocar)\b", text):
            return self.change(text, day, start)
        if re.search(r"\b(meu|minha|meus|minhas) (horario|agenda|visita|reserva)", text):
            return dict(kind="list", visits=[_visit_label(v) for v in self.future])
        services = [s for s in self.view["services"] if _has(text, s["name"])]
        if not services:
            return dict(kind="ask_service")
        if re.search(r"\b(preco|valor|quanto|custa|custaria)\b", text):
            prices = [dict(name=s["name"], price=s["price"]) for s in services]
            return dict(kind="price", prices=prices)
        if len(services) > 1:
            return self.combined(text, day, services)
        service = services[0]
        if not day or start is None or (day, start) < (self.today, self.view["now"]):
            return dict(kind="ask_time", service=service["name"])
        options = []
        for person in self.professionals(text, service):
            item = dict(staff=person["id"], service=service["id"], start=start)
            options.extend(self.options(day, [item]))
        return self.offer(options, service["name"])

    def professionals(self, text, service):
        staff = self.view["staff"]
        named = [s for s in staff if _has(text, s["name"].split()[0])]
        if len(named) > 1 or (not named and _has(text, "com")):
            return []
        return [
            s
            for s in named or staff
            if any(k["service"] == service["id"] and k["minutes"] for k in s["skills"])
        ]

    def options(self, day, items):
        command = dict(op="visit", day=day, status="confirmed", items=items, note="")
        if self.customer:
            command["customer"] = self.customer["id"]
        return [(slot, command) for slot in self.slots(command)]

    def combined(self, text, day, services):
        # The synthetic author supports an explicit time per service. A single
        # option binds every item and its offset; never reserve the first alone.
        parts = re.split(r"\s+(?:e|\+)\s+", text)
        if not day or len(parts) != len(services):
            return dict(kind="ask_parts")
        items = []
        names = []
        for part in parts:
            chosen = [s for s in services if _has(part, s["name"])]
            start = _start(part)
            if (
                len(chosen) != 1
                or start is None
                or (day, start) < (self.today, self.view["now"])
                or _day(part, date.fromisoformat(self.today)) not in (day, None)
            ):
                return dict(kind="ask_parts")
            service = chosen[0]
            team = self.professionals(part, service)
            if len(team) != 1 or service["name"] in names:
                return dict(kind="ask_parts")
            names.append(service["name"])
            items.append(dict(staff=team[0]["id"], service=service["id"], start=start))
        return self.offer(self.options(day, items), " + ".join(names))

    def change(self, text, day, start):
        # Choose among own future visits using the exact prior date + time, never by name.
        if not self.future:
            return None
        actions = re.findall(
            r"\b(remarcar|reagendar|cancelar|confirmar|alterar|mudar|trocar)\b", text
        )
        if len(actions) != 1 or re.search(r"\b(nao|nem|talvez|ou|se|mas|exceto|menos)\b", text):
            return dict(kind="clarify")
        matches = self.future
        previous, sep, destination = text.partition(" para ")
        if sep or "cancelar" in text or "confirmar" in text:
            prior_day = _day(previous, date.fromisoformat(self.today))
            prior_start = _start(previous)
            if re.search(r"\d+/", previous) and not prior_day:
                return dict(kind="clarify")
            if re.search(r"\d+[h:]", previous) and prior_start is None:
                return dict(kind="clarify")
            if prior_day:
                matches = [v for v in matches if v["day"] == prior_day]
            if prior_start is not None:
                matches = [v for v in matches if v["start"] == prior_start]
            for service in self.view["services"]:
                if _has(previous, service["name"]):
                    matches = [
                        v for v in matches if any(i["service"] == service["id"] for i in v["items"])
                    ]
            for pro in self.view["staff"]:
                if _has(previous, pro["name"].split()[0]):
                    matches = [
                        v for v in matches if any(i["staff"] == pro["id"] for i in v["items"])
                    ]
        if len(matches) != 1:
            return dict(kind="which", visits=[_visit_label(v) for v in self.future])
        target = matches[0]
        if target["sender"] and target["sender"] != target["customer"]:
            return None
        version = dict(id=target["id"], version=target["version"])
        if "cancelar" in text or "confirmar" in text:
            cancel = "cancelar" in text
            command = dict(
                op="status",
                **version,
                status="cancelled" if cancel else "confirmed",
                owner=self.customer["id"],
            )
            return dict(
                kind="check", cancel=cancel, visit=_visit_label(target), code=self.issue(command)
            )
        if sep:
            day, start = _day(destination, date.fromisoformat(self.today)), _start(destination)
        if not day or start is None or (day, start) < (self.today, self.view["now"]):
            return dict(kind="ask_time", service="a remarcação")
        command = dict(
            op="visit",
            **version,
            customer=target["customer"],
            sender=target["sender"],
            status="confirmed",
            day=day,
            items=[
                dict(
                    service=i["service"],
                    staff=i["staff"],
                    start=start + i["start"] - target["start"],
                )
                for i in target["items"]
            ],
        )
        options = [(slot, command) for slot in self.slots(command)]
        return self.offer(options, _visit_label(target), moving=True)

    def slots(self, command):
        return self.run(**dict(command, op="slots"))["alternatives"]

    def offer(self, options, service, moving=False):
        choices = []
        staff = {s["id"]: s["name"] for s in self.view["staff"]}
        for slot, command in sorted(options, key=lambda o: (o[0]["day"], o[0]["start"]))[:3]:
            offset = slot["start"] - min(i["start"] for i in command["items"])
            selected = dict(
                command,
                owner=(self.customer or {}).get("id"),
                day=slot["day"],
                items=[dict(i, start=i["start"] + offset) for i in command["items"]],
            )
            labels = [
                f"{_label(slot['day'], i['start'])} com {staff[i['staff']]}"
                for i in selected["items"]
            ]
            choices.append(dict(time=" + ".join(labels), code=self.issue(selected)))
        return dict(
            kind="options",
            moving=moving,
            service=service,
            options=choices,
            needs_name=not self.customer,
        )


def prepare(store, claim, body, current):
    with store.journal.lock, store._connect() as db:
        if not current() or store.settings.limit - store.used < 2:
            return None
        try:
            return CaptureTurn(store, db, claim.inbound_message_id).consult(body)
        except (HTTPException, ValueError):
            # Internal errors, CRM notes and conflicts must never leak to a caller.
            return None
