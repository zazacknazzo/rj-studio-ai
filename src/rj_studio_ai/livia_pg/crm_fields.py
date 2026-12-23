"""Company-defined collection permissions. Internal values never enter model context."""

import re
from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Literal

from fastapi import HTTPException
from pydantic import Field

from rj_studio_ai.knowledge_versions import canonical

from .agenda import edited
from .agenda_forms import Edit, Ref
from .agenda_rules import require
from .catalog import Name

Value = Annotated[str, Field(max_length=500)]


class Definition(Edit):
    op: Literal["field"]
    name: Name
    type: Literal["text", "choice", "number", "birthday"]
    options: list[Name] = Field(default_factory=list, max_length=50)
    services: list[Ref] = Field(default_factory=list, max_length=150)
    purpose: str = Field(min_length=1, max_length=320)
    visibility: Literal["care", "internal"] = "internal"
    ask: bool = False
    fill: bool = False
    use: bool = False
    days: int | None = Field(default=None, ge=1, le=3650)


def fields(db):
    return [x[0] for x in db.execute("SELECT body FROM crm_fields ORDER BY seq")]


def define(book, form, key):
    current = {f["id"]: f for f in fields(book.db)}
    previous = current.get(key)
    require(not form.id or previous, "Campo indisponível.")
    require(previous or len(current) < 80, "O cadastro aceita até 80 campos.")
    version = edited(previous, form.version)
    require(
        all(k == key or f["name"].casefold() != form.name.casefold() for k, f in current.items()),
        "Já existe um campo com esse nome.",
    )
    require(
        form.visibility == "care" or not (form.ask or form.fill or form.use),
        "Um campo interno só pode ser preenchido e consultado pela equipe.",
    )
    require(
        set(form.services) <= book.services.keys(),
        "Confira os serviços publicados.",
    )
    require(
        (form.type == "choice") == bool(form.options)
        and len({s.casefold() for s in form.options}) == len(form.options),
        "Informe as opções do campo de escolha, sem repetições.",
    )
    body = dict(form.model_dump(exclude={"op", "key"}), id=key, version=version)
    if previous and body == dict(previous, version=version):
        return
    book.db.execute(
        "INSERT INTO crm_fields(id,body) VALUES(?,?::jsonb) "
        "ON CONFLICT (id) DO UPDATE SET body=excluded.body",
        (key, canonical(body)),
    )


def checked(field, value):
    """A year is optional. Day/month stays day/month; never infer a birth year."""
    if not value:
        return ""
    if field["type"] == "choice":
        require(value in field["options"], "Confira a opção escolhida.")
    elif field["type"] == "number":
        require(re.fullmatch(r"-?\d{1,12}(?:[,.]\d{1,6})?", value), "Informe um número.")
    elif field["type"] == "birthday":
        try:
            match = re.fullmatch(r"(\d{1,2})/(\d{1,2})(?:/(\d{4}))?", value)
            if not match:
                raise ValueError()
            day, month, year = match.groups()
            birth = date(int(year or 2000), int(month), int(day))
            if year and (birth > date.today() or birth.year < 1900):
                raise ValueError()
            value = birth.strftime("%d/%m/%Y" if year else "%d/%m")
        except ValueError:
            raise HTTPException(422, "Use dia/mês ou dia/mês/ano válidos.") from None
    return value


def manual_values(existing, changes, definitions, visible):
    saved = dict(existing)
    now = datetime.now(UTC)
    for key, raw in changes.items():
        field = definitions.get(key)
        require(field, "Reabra a ficha para conferir os campos.")
        if visible.get(key, "") == raw:
            continue
        expires = (now + timedelta(days=field["days"])).isoformat() if field["days"] else None
        saved[key] = dict(
            value=checked(field, raw), version=field["version"], at=now.isoformat(), expires=expires
        )
    return saved


def current_values(saved, definitions):
    # A change of purpose, visibility, or type requires a fresh decision before reuse.
    now = datetime.now(UTC)
    return {
        key: item["value"]
        for key, item in saved.items()
        if item["value"]
        and definitions.get(key, {}).get("version") == item["version"]
        and (not item["expires"] or datetime.fromisoformat(item["expires"]) > now)
    }
