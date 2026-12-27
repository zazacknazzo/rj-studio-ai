"""A revisão manual que não muda a visita não cria registro de remarcação."""

from uuid import uuid4

from test_agenda_pg import MANAGER, appointment, client, login, post
from test_agenda_pg import company as isolated  # noqa: F401
from test_agenda_pg import pytestmark as pytestmark


def test_identical_visit_does_not_change_version_history_or_revision(isolated):  # noqa: F811
    root, password, (hair, _), day, _ = isolated
    with client(root) as c:
        login(c, MANAGER, password)
        created = post(c, "visit", day=day, **appointment(hair, 780))
        (v,) = created["visits"]
        identity = dict(id=v["id"], version=v["version"])
        review = dict(**identity, day=day, **appointment(hair, 780, v["customer"]))
        key = uuid4().hex
        for _ in range(2):
            same = post(c, "visit", key=key, **review)
            assert same["result"] == {"id": v["id"], "unchanged": True}
            assert same["visits"] == [v]
            assert same["revision"] == created["revision"]
        changed = post(c, "visit", **review, note="Prefere café.")
        (updated,) = changed["visits"]
        assert updated["version"] == v["version"] + 1
        assert len(updated["history"]) == len(v["history"]) + 1
        assert updated["note"] == "Prefere café."
        post(c, "visit", 409, **review)
