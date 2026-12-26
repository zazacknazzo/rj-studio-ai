"""Synthetic load, deltas, write authority and supervised return on the team API."""

import os

import pytest
from test_agenda_pg import CLIENT, post
from test_agenda_team53 import fresh as disposable
from test_agenda_team53 import panel, register, setup

from checks.livia.transition53 import exercise

fresh = disposable
pytestmark = pytest.mark.skipif(os.getenv("LIVIA_PG_TEST") != "1", reason="disposable PostgreSQL")


def test_transfer_in_both_directions(fresh):
    root = fresh("transition")
    with panel(root) as c:
        _, key, users = register(c, root)
        hair, nail, day = setup(c, users)
        person = post(c, "customer", **CLIENT)["result"]["id"]
        assert exercise(c, c.app.state.pumps[key].store, hair, nail, day, person) == 6
