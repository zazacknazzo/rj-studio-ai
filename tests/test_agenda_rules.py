"""Compare non-quarter openings to a brute-force minute search, without a database."""

from datetime import datetime
from random import Random

from rj_studio_ai.livia_pg.agenda_rules import Availability, shift


def service(start, name, duration, staff="a"):
    return dict(
        staff=staff,
        start=start,
        end=start + duration,
        service=name,
        waitStart=10 if name == "hair" else 0,
        waitEnd=35 if name == "hair" else 0,
    )


def test_first_opening_matches_minute_search():
    random = Random(45)
    day = "2027-02-01"
    now = datetime(2027, 2, 1, 7, 42)
    staff = dict(
        id="a", name="Bia", days=[1], start=480, end=650, breaks=[dict(start=545, end=558)]
    )
    services = [service(0, "hair", 45), service(0, "nail", 13)]
    for _ in range(500):
        visits = {}
        for i in range(random.randrange(7)):
            at = random.randrange(475, 630)
            name, duration = random.choice([("hair", 45), ("nail", 13), ("cut", 25)])
            item = service(at, name, duration, random.choice(("a", "b")))
            visits[i] = dict(
                id=i,
                customer=random.choice(("x", "y")),
                day=day,
                status="booked",
                start=at,
                end=item["end"],
                items=[item],
            )
        block = dict(all=random.choice((True, False)), staff="b", day=day, start=505, end=517)
        state = dict(staff={"a": staff}, blocks={1: block}, visits=visits, pairs={("hair", "nail")})
        availability = Availability(state, "x")
        start = random.randrange(475, 630)
        minutes = range(start, staff["end"])
        expected = next(
            (
                m
                for m in minutes
                if any(not availability.check(day, shift([i], m)) for i in services)
            ),
            None,
        )
        opening = availability.next_opening(day, staff, services, start)
        assert (opening and opening["start"]) == expected

        group = [service(start, "hair", 45), service(start + 45, "nail", 13)]
        expected = next(
            (m for m in minutes if not availability.check(day, shift(group, m - start))), None
        )
        slots = availability.slots(day, group, now)
        assert next((s["start"] for s in slots if s["day"] == day), None) == expected
