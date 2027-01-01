"""Bind existing Agenda, CRM and Pendências to the authorized transaction."""

from hashlib import sha256

from fastapi import Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from rj_studio_ai.livia_pg import agenda, crm, tasks

from . import business
from .contracts import forbidden
from .desk import open_view


def calendar_fields(view, result):
    if isinstance(result, dict) and "grants" in result:
        result.update(grants=[], accounts=[])
        if view.company.preview:
            result.update(manager=False, reception=False)
            for staff in result["staff"]:
                staff.update(write=False, block=False, fit=False)
        if "inbox" not in view.company.modules:
            for customer in result.get("customers", ()):
                customer.pop("conversation", None)
    return result


def install(app, directory, token):
    def scope(req, module=None, *, write=False):
        return open_view(directory, token(req), module, write=write)

    @app.get("/api/business")
    def business_profile(req: Request):
        with scope(req) as view:
            return business.onboarding(view)

    @app.post("/api/business")
    def business_publish(req: Request, form: business.Publish):
        with scope(req, write=True) as view:
            return business.publish(view, form)

    @app.get("/api/agenda")
    def schedule(req: Request):
        with scope(req, "agenda") as v:
            data = calendar_fields(v, agenda.snapshot(v.desk, v.member))
            response = JSONResponse(jsonable_encoder(data))
            stamp = sha256(response.body).hexdigest()
            namespace = v.company.tenant + ":" + v.company.actor
            tag = '"' + directory.store.digest("agenda:" + namespace, stamp) + '"'
            if req.headers.get("if-none-match") == tag:
                return Response(status_code=304, headers={"ETag": tag})
            response.headers["ETag"] = tag
            return response

    @app.post("/api/agenda")
    def calendar(req: Request, payload: dict):
        with scope(req, "agenda", write=True) as v:
            if payload.get("op") == "grant":
                forbidden()
            if payload.get("op") == "link" or "conversation" in payload:
                v.company.require("inbox")
            result = agenda.execute(v.desk, v.member, payload)
            if v.desk.tx.changed:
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
            result = crm.execute(v.desk, v.member, payload)
            if v.desk.tx.changed:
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

    @app.get("/api/tasks")
    def pending(req: Request):
        return queue(req)

    @app.post("/api/tasks")
    def save_task(req: Request, form: tasks.Change):
        return queue(req, form)
