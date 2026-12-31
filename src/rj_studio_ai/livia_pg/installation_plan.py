"""Offline pilot inventory. Accept identifiers only, never open a tenant or a provider."""

import json
import sys
from pathlib import PurePosixPath
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

Name = Annotated[str, Field(pattern=r"^[a-z][a-z0-9-]{1,60}$")]
Key = Annotated[str, Field(pattern=r"^[a-f0-9]{32}$")]
Fingerprint = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]


class Installation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    company_key: Key
    installation_id: Key
    project: Name
    segment: Literal["beleza", "audiovisual"]
    panel: str
    hooks: str
    state: str
    database: Name
    backup: Name
    channel: Fingerprint
    authority: Fingerprint
    credentials: Fingerprint

    @field_validator("panel", "hooks")
    @classmethod
    def domain(cls, value):
        import re

        value = value.removesuffix(".").lower()
        if (
            len(value) > 253
            or "." not in value
            or not all(
                re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
                for label in value.split(".")
            )
        ):
            raise ValueError("domínio inválido")
        return value

    @field_validator("state")
    @classmethod
    def private_path(cls, value):
        path = PurePosixPath(value)
        if (
            not value.startswith("/srv/livia/")
            or ".." in path.parts
            or str(path) != value
            or "\x00" in value
        ):
            raise ValueError("diretório inválido")
        return value


def check(plans: list[Installation]):
    if len(plans) < 2:
        raise ValueError("Compare pelo menos duas instalações.")
    seen = {}
    roots = []
    for index, plan in enumerate(plans, 1):
        for field, value in plan.model_dump().items():
            if field in {"segment", "state"}:
                continue
            category = "domínio" if field in {"panel", "hooks"} else field
            key = category, value
            if key in seen:
                raise ValueError(f"Conflito em {category} nas entradas {seen[key]} e {index}.")
            seen[key] = index
        root = PurePosixPath(plan.state)
        for other, folder in enumerate(roots, 1):
            if root.is_relative_to(folder) or folder.is_relative_to(root):
                raise ValueError(f"Diretórios sobrepostos nas entradas {other} e {index}.")
        roots.append(root)


def unique(pairs):
    record = dict(pairs)
    if len(record) != len(pairs):
        raise ValueError("Campo repetido.")
    return record


def main():
    try:
        rows = json.load(sys.stdin, object_pairs_hook=unique)
        if not isinstance(rows, list):
            raise ValueError()
        check([Installation.model_validate(row) for row in rows])
    except (ValidationError, json.JSONDecodeError, UnicodeError):
        sys.exit("Inventário inválido. Confira os campos e use somente identificadores.")
    except ValueError as error:
        sys.exit(str(error) or "Inventário inválido.")
    print("Sem sobreposições declaradas. Infraestrutura e capacidade ainda exigem ensaio.")


if __name__ == "__main__":
    main()
