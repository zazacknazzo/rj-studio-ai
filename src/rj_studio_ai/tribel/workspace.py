"""Bind existing Agenda, CRM and Pendências to the authorized transaction."""

import secrets
from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import HTTPException, Request, Response
from fastapi.responses import JSONResponse

from rj_studio_ai.knowledge_versions import canonical
from rj_studio_ai.livia_pg import agenda, crm, tasks

from . import business, inbox
from .contracts import forbidden
from .desk import open_view


def calendar_fields(view, result):
    if isinstance(result, dict) and "grants" in result:
        result.update(grants=[], accounts=[])
        if view.company.preview:
            result.update(manager=False, reception=False)
            for staff in result["staff"]:
                staff.update(write=False, block=False, fit=False)
        elif result.get("manager") and view.company.role != "agenda":
            result["businessHours"] = (
                view.db.execute(
                    "SELECT details->>'hours' FROM company_settings WHERE singleton"
                ).fetchone()[0]
                or ""
            )
        if "inbox" not in view.company.modules:
            for customer in result.get("customers", ()):
                customer.pop("conversation", None)
    return result


def check_association(v, customer):
    # Mutations and receipts are still in the same transaction. Check the
    # persisted customer and peer before committing a new association.
    row = v.db.execute(
        "SELECT body->>'conversation' FROM agenda_records WHERE kind='customers' AND id=%s",
        (customer,),
    ).fetchone()
    if not row or not row[0]:
        return
    linked = inbox.thread(v.db, row[0])
    if linked and inbox.identity_review(v, linked):
        raise HTTPException(
            409, "Não foi possível vincular. Confira o telefone e a identidade nas duas fichas."
        )


def calendar_response(req, v, store, edition):
    """A conditional read always enters the same authorized company snapshot as a full GET."""
    m = v.company
    separate = req.headers.getlist("x-tribel-clock") == ["header"]
    owner, zone, revision, pairs, grant, settings_revision = v.db.execute(
        """SELECT manager,zone,revision,pairs_version,
            (SELECT body FROM agenda_records WHERE kind='grants' AND id=%s),
            (SELECT revision FROM company_settings WHERE singleton)
            FROM agenda_control WHERE singleton=1""",
        (m.email,),
    ).fetchone()
    agenda.allowed(agenda.bound(v.desk, v.member) and owner == v.desk.team_managers[0])
    # Agenda writers advance revision in the same transaction as a visible
    # change. Grants, publication, inherited rights, migration mode and
    # membership can change independently. No rows or validators are cached.
    scope = [
        edition,
        m.tenant,
        m.actor,
        m.email,
        m.role,
        m.revision,
        m.preview,
        sorted(m.modules),
        v.member["manager_versions"],
        v.desk.inherited_calendar,
        grant,
        owner,
        zone,
        revision,
        pairs,
        v.desk.profile.version,
        settings_revision if m.role != "agenda" and not m.preview else None,
    ]

    def headers(day, minute):
        signature = store.digest("agenda.v7", canonical([scope, day, None if separate else minute]))
        result = {"ETag": f'W/"{signature}"', "Vary": "X-Tribel-Clock, Authorization"}
        if separate:
            result["X-Tribel-Minute"] = str(minute)
        return result

    previous = req.headers.getlist("if-none-match")
    if len(previous) == 1:
        now = datetime.now(ZoneInfo(zone))
        current = headers(now.date().isoformat(), now.hour * 60 + now.minute)
        if previous[0] == current["ETag"]:
            return Response(status_code=304, headers=current)
    data = calendar_fields(v, agenda.snapshot(v.desk, v.member))
    current = headers(data["today"], data["now"])
    if separate:
        del data["now"]
    return JSONResponse(data, headers=current)


def install(app, directory, token):
    # A process restart (including a new build or a cold recovery) starts
    # a new series, even if restored revision numbers happen to coincide.
    edition = secrets.token_hex(16)

    def scope(req, module=None, *, write=False):
        return open_view(directory, token(req), module, write=write)

    @app.get("/api/business")
    def business_profile(req: Request):
        with scope(req) as view:
            info = business.onboarding(view)
            if info["configured"] and not info["simulated"] and view.company.plan == "sandbox":
                info["guideApplied"] = bool(
                    view.db.execute(
                        "SELECT 1 FROM company_events WHERE event='guide.apply' LIMIT 1"
                    ).fetchone()
                )
            return info

    @app.post("/api/business")
    def business_publish(req: Request, form: business.Publish):
        with scope(req, write=True) as view:
            return business.publish(view, form)

    @app.get("/api/agenda/day")
    def upcoming(req: Request):
        with scope(req, "agenda") as v:
            v.company.require()  # Home is never available to preview or agenda-only users.
            data = agenda.snapshot(v.desk, v.member)
            people = {x["id"]: x["name"] for x in data["customers"]}
            staff = {x["id"]: x["name"] for x in data["staff"]}
            now = data["now"]
            rows = []
            for visit in data["visits"]:
                if visit["day"] != data["today"] or visit["status"] not in (
                    "booked",
                    "confirmed",
                    "pending",
                ):
                    continue
                for item in visit["items"]:
                    if item["start"] >= now:
                        rows.append(
                            dict(
                                id=visit["id"],
                                start=item["start"],
                                name=people.get(visit["customer"], ""),
                                service=item["name"],
                                staff=staff.get(item["staff"], ""),
                            )
                        )
            rows.sort(key=lambda x: x["start"])
            # Only display a shared break when every working column has that interval.
            weekday = datetime.fromisoformat(data["today"]).isoweekday()
            breaks = [
                {(b["start"], b["end"]) for b in person.get("breaks", []) if b["start"] >= now}
                for person in data["staff"]
                if weekday in person["days"]
            ]
            common = sorted(set.intersection(*breaks)) if breaks else []
            return dict(today=data["today"], now=now, visits=rows[:6], breaks=common)

    @app.get("/api/agenda")
    def schedule(req: Request):
        with scope(req, "agenda") as v:
            return calendar_response(req, v, directory.store, edition)

    @app.post("/api/agenda")
    def calendar(req: Request, payload: dict):
        with scope(req, "agenda", write=True) as v:
            if payload.get("op") == "grant":
                forbidden()
            if payload.get("op") == "link" or "conversation" in payload:
                v.company.require("inbox")
            result = agenda.execute(v.desk, v.member, payload)
            if v.desk.tx.changed:
                if payload["op"] == "link" or (
                    payload["op"] == "customer" and "conversation" in payload
                ):
                    check_association(v, result["result"]["id"])
                if payload["op"] in ("pairs", "staff"):
                    v.desk.invalidate()
                v.record("calendar." + payload["op"])
            return calendar_fields(v, result)

    @app.get("/api/crm")
    def customers(req: Request):
        with scope(req, "crm") as v:
            return crm.snapshot(v.desk, v.member)

    @app.post("/api/contacts")
    def contact(req: Request, payload: dict):
        with scope(req, "crm", write=True) as v:
            if payload.get("op") != "customer" or "conversation" in payload:
                forbidden()
            result = agenda.execute(v.desk, v.member, payload)
            if v.desk.tx.changed:
                v.record("crm.contact", result["result"]["id"])
            return result["result"]

    @app.post("/api/crm")
    def save_profile(req: Request, payload: dict):
        with scope(req, "crm", write=True) as v:
            if payload.get("op") == "lead":
                v.company.require("pipeline")
            if payload.get("op") == "link" or "conversation" in payload:
                v.company.require("inbox")
            linking = payload.get("op") == "link"
            if payload.get("op") == "profile" and isinstance(payload.get("id"), str):
                linking = bool(
                    v.db.execute(
                        "SELECT 1 FROM crm_contacts WHERE id=%s", (payload["id"].strip(),)
                    ).fetchone()
                )
            result = crm.execute(v.desk, v.member, payload)
            if v.desk.tx.changed:
                if linking:
                    check_association(v, result["result"]["id"])
                v.record("crm.update")
            return result

    def queue(req, form=None):
        with scope(req, "tasks", write=True) as v:
            v.company.require("crm")
            already = (
                form
                and v.db.execute(
                    "SELECT 1 FROM care_commands WHERE actor=%s AND operation=%s",
                    (v.company.email, form.key),
                ).fetchone()
            )
            result = tasks.snapshot(v.desk, v.member, None, form)
            if form:
                if not already:
                    v.record("tasks." + form.op)
                # The legacy mutation returns its pre-insert snapshot. Reconcile
                # once in this transaction so the new task and count agree.
                return tasks.snapshot(v.desk, v.member, None)
            return result

    @app.get("/api/tasks/today")
    def today_tasks(req: Request):
        # Use the same synchronization and visibility rules as Pendências.
        data = queue(req)
        people = {x["id"]: x for x in data["crm"]["customers"]}
        due = [t for t in data["items"] if t["status"] == "open" and t["due"] <= data["today"]]
        due.sort(key=lambda t: (not t["urgent"], t["due"]))
        items = {}
        for task in due:
            key = task["customer"]
            if key in items:
                items[key]["extra"] += 1
            elif len(items) < 5:
                person = people.get(key, {})
                items[key] = dict(
                    id=task["id"],
                    customer=key,
                    name=person.get("name") or "Contato",
                    reason=task.get("reason"),
                    urgent=task["urgent"],
                    late=task["due"] < data["today"],
                    extra=0,
                )
        return dict(count=data["count"], items=list(items.values()))

    @app.get("/api/tasks")
    def pending(req: Request):
        return queue(req)

    @app.post("/api/tasks")
    def save_task(req: Request, form: tasks.Change):
        return queue(req, form)
