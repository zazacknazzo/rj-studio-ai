"""Structured BRL prices owned by a single company publication."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Identifier = Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9-]{2,79}$")]
Cents = Annotated[int, Field(ge=1, le=999_999_999)]
Name = Annotated[str, Field(min_length=1, max_length=120)]
Note = Annotated[str, Field(max_length=600)]


class Form(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", str_strip_whitespace=True)


class Variant(Form):
    id: Identifier
    name: Name
    cents: Cents
    conditions: Note = ""


def unique(entries):
    if len({e.id for e in entries}) != len(entries) or len(
        {e.name.casefold() for e in entries}
    ) != len(entries):
        raise ValueError("Há nomes ou identificadores repetidos.")


class Price(Form):
    kind: Literal["fixed", "minimum", "range", "variant", "evaluation", "free"]
    cents: Cents | None = None
    max_cents: Cents | None = None
    variants: list[Variant] = Field(default_factory=list, max_length=30)

    @model_validator(mode="after")
    def shape(self):
        unique(self.variants)
        if (
            (self.kind in {"fixed", "minimum", "range"}) != (self.cents is not None)
            or (self.kind == "range") != (self.max_cents is not None)
            or (self.max_cents is not None and self.max_cents <= self.cents)
            or (self.kind == "variant") != bool(self.variants)
        ):
            raise ValueError("Revise a modalidade e os valores do serviço.")
        return self


class Service(Form):
    id: Identifier
    name: Name
    status: Literal["active", "inactive", "archived"] = "inactive"
    category: str = Field(default="", max_length=80)
    description: Note = ""
    synonyms: Note = ""
    professional: Note = ""
    availability: Literal["available", "unavailable", "consult"] | None = None
    duration: Literal["fixed", "variable"] | None = None
    minutes: int | None = Field(default=None, ge=1, le=10_080)
    price: Price | None = None
    inclusions: Note = ""
    exclusions: Note = ""
    conditions: Note = ""
    restrictions: Note = ""
    guidance: Note = ""

    @model_validator(mode="after")
    def shape(self):
        if (self.duration == "fixed") != (self.minutes is not None):
            raise ValueError("Duração fixa precisa de minutos.")
        if self.status == "active" and (self.availability is None or self.price is None):
            raise ValueError("Informe a disponibilidade e o preço antes de ativar.")
        return self
