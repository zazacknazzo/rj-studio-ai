"""A visit occupies one customer span; each service has its own professional span."""

from datetime import date, timedelta

from fastapi import HTTPException

from .agenda_forms import Staff

STATUS = {
    "booked": "Agendado",
    "pending": "A confirmar",
    "confirmed": "Confirmado",
    "active": "Em atendimento",
    "done": "Finalizado",
    "missed": "Falta",
    "cancelled": "Cancelado",
}


def require(condition, message):
    if not condition:
        raise HTTPException(422, message)


def conflict(message, alternatives=None):
    raise HTTPException(409, {"message": message, "alternatives": alternatives or []})


def validate_staff(form: Staff, services):
    require(form.start < form.end, "Confira o início e o fim do expediente.")
    require(len(set(form.days)) == len(form.days), "Dias repetidos.")
    end = form.start
    for pause in sorted(form.breaks, key=lambda b: b.start):
        require(end <= pause.start < pause.end <= form.end, "Revise os intervalos do expediente.")
        end = pause.end
    seen = set()
    for skill in form.skills:
        require(skill.service in services, "Escolha um serviço publicado e disponível.")
        require(skill.service not in seen, "Este serviço foi escolhido duas vezes.")
        seen.add(skill.service)
        require(
            skill.waitStart == skill.waitEnd == 0
            or 0 < skill.waitStart < skill.waitEnd < skill.minutes,
            "O tempo de ação precisa ficar dentro do atendimento.",
        )


def service_item(staff, service, start):
    skill = next((s for s in staff["skills"] if s["service"] == service["id"]), None)
    require(skill, f"{staff['name']} não realiza {service['name']}.")
    return dict(
        staff=staff["id"],
        service=service["id"],
        start=start,
        end=start + skill["minutes"],
        waitStart=skill["waitStart"],
        waitEnd=skill["waitEnd"],
        name=service["name"],
        price=service["price"],
        cents=service["cents"],
    )


def intersects(a, b):
    return a["start"] < b["end"] and b["start"] < a["end"]


def fits_wait(a, b):
    """A second appointment must fit in its entirety, not just its occupied edges."""
    return a["start"] + a["waitStart"] <= b["start"] and b["end"] <= a["start"] + a["waitEnd"]


def incompatible(a, b):
    return (
        a["staff"] == b["staff"] and intersects(a, b) and not (fits_wait(a, b) or fits_wait(b, a))
    )


def outside(staff, weekday, item):
    if weekday not in staff["days"] or item["start"] < staff["start"] or item["end"] > staff["end"]:
        return f"{staff['name']} está fora do expediente nesse horário."
    if any(intersects(pause, item) for pause in staff["breaks"]):
        return f"É o intervalo de {staff['name']}."
    return None


def window(items):
    return dict(start=min(i["start"] for i in items), end=max(i["end"] for i in items))


def shift(items, delta):
    return [dict(i, start=i["start"] + delta, end=i["end"] + delta) for i in items]


class Availability:
    def __init__(self, state, customer, ignore=None):
        self.staff = state["staff"]
        self.customer = customer
        self.blocks = {}
        self.visits = {}
        for b in state["blocks"].values():
            self.blocks.setdefault(b["day"], []).append(b)
        for v in state["visits"].values():
            if v["id"] != ignore and v["status"] != "cancelled":
                self.visits.setdefault(v["day"], []).append(v)

    def check(self, day, items, fit=False):
        weekday = date.fromisoformat(day).isoweekday()
        for item in items:
            staff = self.staff[item["staff"]]
            problem = outside(staff, weekday, item)
            if problem:
                return problem
            if any(
                b["staff"] == item["staff"] and intersects(item, b)
                for b in self.blocks.get(day, ())
            ):
                return f"A agenda de {staff['name']} está bloqueada nesse horário."
        span = window(items)
        for v in self.visits.get(day, ()):
            if not intersects(v, span):
                continue
            if self.customer == v["customer"]:
                return "A cliente já tem outra visita nesse horário."
            if fit:
                continue
            for item in items:
                if any(incompatible(item, other) for other in v["items"]):
                    name = self.staff[item["staff"]]["name"]
                    return f"{name} já tem atendimento nesse horário."
        return None

    def slots(self, day, items, now):
        reference = window(items)
        original = reference["start"]
        start = max(original, 0)
        day = max(date.fromisoformat(day), now.date())
        alternatives = []
        for offset in range(15):
            target = day + timedelta(days=offset)
            minimum = max(self.staff[i["staff"]]["start"] - i["start"] + original for i in items)
            maximum = min(self.staff[i["staff"]]["end"] - i["end"] + original for i in items)
            if target == now.date():
                minimum = max(minimum, now.hour * 60 + now.minute)
            if offset == 0:
                minimum = max(minimum, start)
            # Include a specifically requested non-quarter time, then resume on the grid.
            points = list(range((minimum + 14) // 15 * 15, maximum + 1, 15))
            if offset == 0 and start % 15 and minimum <= start <= maximum:
                points.insert(0, start)
            for minute in points:
                iso = target.isoformat()
                if not self.check(iso, shift(items, minute - original)):
                    alternatives.append(dict(day=iso, start=minute))
                    if len(alternatives) == 5:
                        return alternatives
        return alternatives
