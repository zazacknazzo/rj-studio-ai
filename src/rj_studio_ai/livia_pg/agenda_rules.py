"""A visit occupies one customer span; each service has its own professional span."""

from __future__ import annotations

from datetime import date, timedelta
from typing import TYPE_CHECKING

from fastapi import HTTPException

if TYPE_CHECKING:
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


def blocks_staff(block, staff):
    return block.get("all", False) or block["staff"] == staff


def fits_wait(a, b):
    """A second appointment must fit in its entirety, not just its occupied edges."""
    return a["start"] + a["waitStart"] <= b["start"] and b["end"] <= a["start"] + a["waitEnd"]


def incompatible(a, b):
    return (
        a["staff"] == b["staff"] and intersects(a, b) and not (fits_wait(a, b) or fits_wait(b, a))
    )


def simultaneous(a, b, pairs):
    """An approved customer combination never implies a free professional."""
    return a["staff"] != b["staff"] and tuple(sorted((a["service"], b["service"]))) in pairs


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
        self.pairs = state["pairs"]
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
                blocks_staff(b, item["staff"]) and intersects(item, b)
                for b in self.blocks.get(day, ())
            ):
                return f"A agenda de {staff['name']} está bloqueada nesse horário."
        span = window(items)
        for v in self.visits.get(day, ()):
            if not intersects(v, span):
                continue
            if self.customer == v["customer"]:
                # A gap between services is still part of the customer's visit.
                # Only a specific pair of overlapping services permits an exception.
                overlaps = [(i, o) for i in items for o in v["items"] if intersects(i, o)]
                if not overlaps or not all(simultaneous(i, o, self.pairs) for i, o in overlaps):
                    return "A cliente já tem outra visita incompatível nesse horário."
            if fit:
                continue
            for item in items:
                if any(incompatible(item, other) for other in v["items"]):
                    name = self.staff[item["staff"]]["name"]
                    return f"{name} já tem atendimento nesse horário."
        return None

    def boundaries(self, day, person, services):
        """Additional candidate starts for breaks, waits or visits off the 15-minute grid."""
        points = {pause["end"] for pause in person["breaks"]}
        points.update(b["end"] for b in self.blocks.get(day, ()) if blocks_staff(b, person["id"]))
        for visit in self.visits.get(day, ()):
            if self.customer == visit["customer"]:
                for other in visit["items"]:
                    points.add(other["end"])
                    # A compatible service may start overlapping after a gap.
                    points.update(other["start"] - (s["end"] - s["start"]) + 1 for s in services)
                points.add(visit["end"])
            for item in visit["items"]:
                if item["staff"] == person["id"]:
                    points.add(item["end"])
                    if item["waitEnd"]:
                        points.add(item["start"] + item["waitStart"])
                    # The new service can itself release a wait around an existing booking.
                    points.update(item["end"] - s["waitEnd"] for s in services if s["waitEnd"])
        return points

    def next_opening(self, day, person, services, start):
        if not services or date.fromisoformat(day).isoweekday() not in person["days"]:
            return None
        start = max(start, person["start"])
        points = self.boundaries(day, person, services) | {start}
        for minute in sorted(p for p in points if start <= p < person["end"]):
            for item in services:
                candidate = dict(item, start=minute, end=minute + item["end"] - item["start"])
                if not self.check(day, [candidate]):
                    return dict(
                        day=day,
                        start=minute,
                        end=candidate["end"],
                        staff=person["id"],
                        service=item["service"],
                    )
        return None

    @staticmethod
    def slot_days(day, now):
        start = max(date.fromisoformat(day), now.date())
        return [start + timedelta(days=offset) for offset in range(15)]

    def slots(self, day, items, now):
        reference = window(items)
        original = reference["start"]
        start = max(original, 0)
        alternatives = []
        for offset, target in enumerate(self.slot_days(day, now)):
            minimum = max(self.staff[i["staff"]]["start"] - i["start"] + original for i in items)
            maximum = min(self.staff[i["staff"]]["end"] - i["end"] + original for i in items)
            if target == now.date():
                minimum = max(minimum, now.hour * 60 + now.minute + 1)
            if offset == 0:
                minimum = max(minimum, start)
            if maximum < minimum:
                continue
            iso = target.isoformat()
            points = set(range((minimum + 14) // 15 * 15, maximum + 1, 15))
            points.add(minimum)
            for item in items:
                edges = self.boundaries(iso, self.staff[item["staff"]], [item])
                points.update(t - item["start"] + original for t in edges)
            for minute in sorted(t for t in points if minimum <= t <= maximum):
                if not self.check(iso, shift(items, minute - original)):
                    alternatives.append(dict(day=iso, start=minute))
                    if len(alternatives) == 5:
                        return alternatives
        return alternatives
