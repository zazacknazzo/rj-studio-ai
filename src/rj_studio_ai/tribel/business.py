"""Company-owned assistant settings and published facts form a single revision."""

from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import HTTPException
from psycopg.types.json import Jsonb
from pydantic import Field, field_validator

from rj_studio_ai.livia_pg import studio
from rj_studio_ai.livia_pg.agenda_catalog import offers
from rj_studio_ai.livia_pg.identity import Form, Key

from .contracts import Name, Revision, invalid, stale, text


class Details(Form):
    assistant: Name = "Lívia"
    summary: text(1000, 0) = ""
    address: text(350, 0) = ""
    hours: text(500, 0) = ""
    fallback: text(600, 0) = ""
    formality: Literal["informal", "neutra", "formal"] = "neutra"
    autonomy: Literal["draft", "answer", "confirm"] = "draft"
    rules: list[text(350)] = Field(default_factory=list, max_length=16)
    timezone: str = "America/Sao_Paulo"

    @field_validator("timezone")
    @classmethod
    def zone(cls, value):
        if not value.startswith("America/") or len(value) > 80:
            raise ValueError("Confira o fuso horário.")
        try:
            ZoneInfo(value)
        except (ValueError, ZoneInfoNotFoundError):
            raise ValueError("Confira o fuso horário.") from None
        return value


class Publish(Form):
    operation: Key
    revision: Revision
    publication: Revision
    details: Details
    document: studio.Document


def current(db):
    row = db.execute("""SELECT revision,details,configured_at,simulation_revision,
        simulation_policy,reviewed_at FROM company_settings WHERE singleton""").fetchone()
    return dict(
        revision=row[0],
        details=Details.model_validate(row[1]),
        at=row[2],
        simulation=row[3],
        policy=row[4],
        tested=row[5],
    )


def checked(settings, company):
    return bool(
        settings["simulation"] == settings["revision"]
        and settings["policy"] == company.policy
        and settings["tested"]
    )


def weekly_capacity(view, doc):
    services = {s["id"] for s in offers(doc)}
    for (worker,) in view.db.execute("SELECT body FROM agenda_records WHERE kind='staff'"):
        if not worker["days"]:
            continue
        cursor = worker["start"]
        usable = 0
        for pause in sorted(worker["breaks"], key=lambda r: r["start"]):
            usable = max(usable, pause["start"] - cursor)
            cursor = max(cursor, pause["end"])
        usable = max(usable, worker["end"] - cursor)
        if any(s["service"] in services and s["minutes"] <= usable for s in worker["skills"]):
            return True
    return False


def onboarding(view):
    settings = current(view.db)
    cfg = settings["details"]
    m = view.company
    doc = view.desk.profile.edition
    needs_calendar = "agenda" in m.modules
    has_skill = not needs_calendar or weekly_capacity(view, doc)
    complete = bool(settings["at"] and cfg.summary and cfg.hours and cfg.fallback and has_skill)
    return dict(
        revision=settings["revision"],
        publication=view.desk.profile.version,
        name=m.name,
        vertical=m.vertical,
        segment=m.vertical_name,
        details=cfg.model_dump(),
        document=doc.model_dump(),
        safeguards=m.safeguards,
        guidance=m.guidance,
        configured=complete,
        staffReady=has_skill,
        simulated=complete and checked(settings, m),
        testDate=settings["tested"] if checked(settings, m) else None,
    )


def publish(view, form):
    def apply():
        desk = view.desk
        settings = current(view.db)
        if settings["revision"] != form.revision or desk.profile.version != form.publication:
            stale()
        if form.document.services is None or any(
            f.category in {"price", "service"} for f in form.document.items
        ):
            invalid("Use o catálogo para os serviços e preços.")
        if form.details.timezone != settings["details"].timezone:
            if view.db.execute("""SELECT 1 FROM agenda_records WHERE kind IN ('visits','blocks')
                   LIMIT 1""").fetchone():
                raise HTTPException(409, "Revise a agenda com a equipe antes de mudar o fuso.")
            view.db.execute(
                "UPDATE agenda_control SET zone=%s,revision=revision+1", (form.details.timezone,)
            )
        before = {s.id: s for s in desk.profile.edition.services or []}
        after = {s.id: s for s in form.document.services}
        if set(before) - set(after):
            invalid("Arquive o serviço para preservar seu histórico.")
        if desk.profile.edition != form.document:
            try:
                desk.profile.change(
                    view.company.email,
                    studio.Change(
                        action="publish", revision=desk.profile.revision, document=form.document
                    ),
                )
            except ValueError:
                invalid("Revise o catálogo e os textos publicados.")
        view.db.execute(
            """UPDATE company_settings SET details=%s,configured_at=now()""",
            (Jsonb(form.details.model_dump()),),
        )
        version = desk.invalidate()
        return dict(revision=version, publication=desk.profile.version)

    return view.once("settings.publish", form, apply)
