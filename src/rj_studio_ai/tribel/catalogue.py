"""Public service terms. Preserve the Agenda's exact, bookable offer identifiers."""

from rj_studio_ai.livia_pg.agenda_catalog import offers

TERMS = {
    "description": "Descrição",
    "inclusions": "Inclui",
    "exclusions": "Não inclui",
    "conditions": "Condições",
    "restrictions": "Restrições",
    "variantConditions": "Condição da variação",
}


def published(doc):
    # Only positive allow-lists cross the model boundary. In particular, an
    # internal instruction, staff note or new database field is not a term.
    definitions = {s.id: s for s in doc.services or []}
    for offer in offers(doc):
        source, _, variant = offer["id"].partition(":")
        service = definitions[source]
        row = {k: offer[k] for k in ("name", "price", "minutes", "aliases") if offer[k]}
        for name in TERMS:
            if name != "variantConditions" and (value := getattr(service, name)):
                row[name] = value
        if variant:
            part = next(item for item in service.price.variants if item.id == variant)
            if part.conditions:
                row["variantConditions"] = part.conditions
        yield offer["id"], row


def unavailable(doc):
    # Names are enough to differentiate the two kinds of restriction.
    # Neither receives a service reference, price, duration or worker.
    groups = {}
    for service in doc.services or []:
        if service.status == "active" and service.availability in {"consult", "unavailable"}:
            groups.setdefault(service.availability, []).append(service.name)
    return groups


def evidence(doc, key):
    service = next((row for ref, row in published(doc) if ref == key), None)
    if not service:
        return ""
    return terms(service)


def terms(service):
    return "\n".join(
        [
            f"{service['name']} · {service['price']}",
            *(f"{label} · {service[k]}" for k, label in TERMS.items() if k in service),
        ]
    )
