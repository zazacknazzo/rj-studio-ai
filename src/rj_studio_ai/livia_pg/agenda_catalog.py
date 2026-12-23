"""Only the published edition may back a reservation."""

import re
from datetime import UTC, datetime

from fastapi import HTTPException
from pydantic import ValidationError

from rj_studio_ai.knowledge_versions import canonical

from .catalog import Price, Service
from .crm_values import _plain
from .studio import Document


def brl(cents):
    whole = f"{cents // 100:,}".replace(",", ".")
    return f"R$ {whole},{cents % 100:02}"


def offers(edition):
    for service in edition.services or []:
        if service.status != "active" or service.availability != "available":
            continue
        aliases = [name.strip() for name in re.split(r"[,;/|\n]", service.synonyms) if name.strip()]
        p = service.price
        if p.kind == "variant":
            for option in p.variants:
                yield dict(
                    id=f"{service.id}:{option.id}",
                    name=f"{service.name} · {option.name}",
                    aliases=[f"{name} {option.name}" for name in [service.name, *aliases]],
                    cents=option.cents,
                    price=brl(option.cents),
                    minutes=service.minutes,
                )
            continue
        cents = None
        if p.kind == "fixed":
            price, cents = brl(p.cents), p.cents
        elif p.kind == "free":
            price, cents = "Grátis", 0
        elif p.kind == "minimum":
            price = "A partir de " + brl(p.cents)
        elif p.kind == "range":
            price = f"{brl(p.cents)} a {brl(p.max_cents)}"
        else:
            price = "Sob avaliação"
        yield dict(
            id=service.id,
            name=service.name,
            aliases=aliases,
            price=price,
            cents=cents,
            minutes=service.minutes,
        )


def mentions(text, services):
    """Longest exact published term at each position. Never pick between shared aliases."""
    by_name = {}
    for position, service in enumerate(services):
        for name in (service["name"], *service.get("aliases", [])):
            by_name.setdefault(_plain(name), {})[position] = service
    if not by_name:
        return
    terms = "|".join(re.escape(k) for k in sorted(by_name, key=len, reverse=True))
    for match in re.finditer(r"\b(?:" + terms + r")\b", text):
        choices = by_name[match[0]]
        yield match, next(iter(choices.values())) if len(choices) == 1 else None


def append_services(db, profile, actor, additions):
    """Publish only the specified services and merge them into the separate draft."""

    def extend(document):
        current = document["services"]
        if current is None:
            raise HTTPException(422, "Publique o catálogo na aba Serviços antes de continuar.")
        services = [
            Service(
                id=s.id,
                name=s.name,
                minutes=s.minutes,
                duration="fixed",
                availability="available",
                status="active",
                price=Price(kind="fixed", cents=s.cents),
            ).model_dump()
            for s in additions
        ]
        try:
            return canonical(
                Document.model_validate(dict(document, services=[*current, *services])).model_dump()
            )
        except ValidationError:
            raise HTTPException(
                422, "Confira o nome, o limite e os serviços já cadastrados."
            ) from None

    state = profile.read(db)
    active = next(v["document"] for v in state["versions"] if v["version"] == state["active"])
    published = extend(active)
    draft = extend(state["draft"]) if state["draft"] != active else published
    version = state["versions"][-1]["version"] + 1
    db.execute(
        "INSERT INTO publications VALUES(?,?,?,?)",
        (version, datetime.now(UTC).isoformat(), published, actor),
    )
    db.execute("UPDATE editorial SET revision=revision+1,active=?,draft=?", (version, draft))
    return profile.read(db)
