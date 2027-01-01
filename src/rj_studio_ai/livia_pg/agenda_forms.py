"""Inputs from reception. Derived times, prices, rights and actor are server-owned."""

import re
from datetime import date
from typing import Annotated, Literal

from pydantic import Field, TypeAdapter, field_validator

from .catalog import Cents, Form, Identifier, Name
from .identity import Email

Ref = Annotated[str, Field(min_length=1, max_length=180)]
Minute = Annotated[int, Field(ge=0, le=1439)]
Duration = Annotated[int, Field(ge=1, le=1440)]
Status = Literal["booked", "pending", "confirmed", "active", "done", "missed", "cancelled"]
Day = Annotated[str, Field(pattern=r"^\d{4}-\d{2}-\d{2}$")]


class Operation(Form):
    key: Ref


class Edit(Operation):
    id: Ref | None = None
    version: int | None = Field(default=None, ge=1)


def standard_phone(value):
    digits = re.sub("[^0-9]", "", value)
    return "55" + digits if len(digits) in (10, 11) and not value.startswith("+") else digits


class Contact(Form):
    name: Name
    phone: str = Field(pattern=r"^[+0-9 ()-]{8,32}$")
    preferences: str = Field(default="", max_length=1000)

    @field_validator("phone")
    @classmethod
    def digits(cls, value):
        if not 8 <= sum(c.isdigit() for c in value) <= 16:
            raise ValueError("Revise o telefone.")
        return value


class SourceReview(Form):
    # Optional on the original agenda. A V7 manual link needs all four
    # fields. Unset values do not change any existing receipt's digest.
    sourceId: Ref | None = None
    sourceVersion: int | None = Field(default=None, ge=1)
    threadRevision: int | None = Field(default=None, ge=1)
    verified: bool = False


class Customer(Contact, Edit, SourceReview):
    op: Literal["customer"]
    conversation: Ref | None = None


class Link(Operation, SourceReview):
    op: Literal["link"]
    id: Ref
    version: int = Field(ge=1)
    conversation: Ref


class Pairs(Operation):
    op: Literal["pairs"]
    version: int = Field(ge=1)
    pairs: list[Annotated[list[Ref], Field(min_length=2, max_length=2)]] = Field(max_length=1000)


class NextOpening(Operation):
    op: Literal["next"]
    day: Day
    start: Minute = 0
    staff: list[Ref] | None = Field(default=None, max_length=500)
    service: Ref | None = None
    customer: Ref | None = None


class RequestItem(Form):
    staff: Ref
    staffVersion: int | None = Field(default=None, ge=1)
    service: Ref
    start: Minute


class Visit(Edit):
    op: Literal["visit", "slots"]
    day: Day
    customer: Ref | Contact | None = None
    sender: Ref | None = None
    status: Status = "booked"
    note: str = Field(default="", max_length=1000)
    items: list[RequestItem] = Field(min_length=1, max_length=20)
    fit: bool = False
    conversation: Ref | None = None
    publication: int | None = None


class ChangeStatus(Operation):
    op: Literal["status"]
    id: Ref
    version: int = Field(ge=1)
    status: Status
    conversation: Ref | None = None


class CancelStage(Operation):
    """Internal reduction of a versioned visit. No replacement items are accepted."""

    op: Literal["cancel_stage"]
    id: Ref
    version: int = Field(ge=1)
    service: Ref
    conversation: Ref


class Interval(Form):
    start: Minute
    end: Duration


class Block(Interval, Operation):
    op: Literal["block"]
    staff: Ref | None = None
    all: bool = False
    kind: Literal["Ausência", "Feriado", "Férias", "Folga", "Pausa", "Bloqueio"] = "Bloqueio"
    day: Day
    until: Day | None = None
    reason: str = Field(min_length=1, max_length=200)


class Unblock(Operation):
    op: Literal["unblock"]
    id: Ref
    series: bool = False


class Skill(Form):
    service: Ref
    minutes: Duration
    waitStart: Minute = 0
    waitEnd: Minute = 0


class NewService(Form):
    id: Identifier
    name: Name
    minutes: Duration
    cents: Cents


class Staff(Interval, Edit):
    op: Literal["staff"]
    name: Name
    title: str = Field(default="", max_length=80)
    days: list[Annotated[int, Field(ge=1, le=7)]] = Field(max_length=7)
    breaks: list[Interval] = Field(default_factory=list, max_length=20)
    skills: list[Skill] = Field(default_factory=list, max_length=4500)
    newServices: list[NewService] = Field(default_factory=list, max_length=150)


class Right(Form):
    staff: Ref
    read: bool
    write: bool
    block: bool
    fit: bool


class Lookup(Operation):
    op: Literal["lookup"]
    query: str = Field(min_length=4, max_length=120)


class Grant(Operation):
    scheduleOnly: bool = False
    op: Literal["grant"]
    reception: bool = False
    email: Email
    home: Ref | None = None
    rights: list[Right]
    version: int | None = Field(default=None, ge=1)


command = TypeAdapter(
    Annotated[
        Customer
        | Link
        | Pairs
        | NextOpening
        | Visit
        | ChangeStatus
        | Block
        | Unblock
        | Staff
        | Lookup
        | Grant,
        Field(discriminator="op"),
    ]
)


def parse(data):
    form = command.validate_python(data)
    if isinstance(form, Visit | Block | NextOpening):
        for day in [form.day, getattr(form, "until", None)]:
            if day and not 1900 <= date.fromisoformat(day).year < 9999:
                raise ValueError()
    return form
