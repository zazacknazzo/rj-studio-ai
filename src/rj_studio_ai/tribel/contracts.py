"""Public commands are strict. No arbitrary model or channel options from clients."""

import re
from typing import Annotated, Literal

from fastapi import HTTPException
from pydantic import AfterValidator, Field, StringConstraints

from rj_studio_ai.livia_pg.identity import Form, Key, Mail


def clean(s):
    if re.search(r"[\x00-\x09\x0b-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]", s):
        raise ValueError("Texto inválido.")
    return s


def text(length, minimum=1):
    return Annotated[
        str,
        StringConstraints(strip_whitespace=True, max_length=length, min_length=minimum),
        AfterValidator(clean),
    ]


def line(s):
    if "\n" in s:
        raise ValueError("Use uma linha.")
    return s


Name = Annotated[text(90, 2), AfterValidator(line)]
Code = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_-]{1,38}$")]
Token = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{43}$")]
Revision = Annotated[int, Field(ge=1, le=2147483646)]
Role = Literal["manager", "agenda"]


def deny():
    raise HTTPException(401, "Entre novamente para continuar.")


def forbidden():
    raise HTTPException(403, "Seu acesso não permite esta operação.")


def stale():
    raise HTTPException(409, "Os dados mudaram. Atualize a página antes de continuar.")


def invalid(detail="Confira os campos e tente novamente."):
    raise HTTPException(422, detail)


class Verify(Form):
    challenge: Token = Field(repr=False)
    code: str = Field(pattern=r"^[0-9]{8}$", repr=False)


class Signup(Form):
    name: Name
    vertical: Code
    operation: Key


class Select(Form):
    company: Key


class PlatformKey(Form):
    key: Token | None = Field(default=None, repr=False)
    remember: bool = False


class Access(Mail):
    role: Role
    revision: Revision | None = None
    enabled: bool = True
