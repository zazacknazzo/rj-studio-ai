from types import SimpleNamespace

import pytest

from rj_studio_ai.livia_pg import pilot

A, B, C = "+15550002222", "+15551112222", "+15550003333"


def settings(**kw):
    defaults = dict(
        supervised_pilot=True,
        ycloud_operation_mode="continuous",
        installation_id="a" * 32,
        free_service_verified=True,
        ycloud_phone="+15551000001",
        ycloud_participants=(A, B, C),
        recover_authorized=False,
    )
    return SimpleNamespace(**(defaults | kw))


@pytest.mark.parametrize(
    "changes",
    [
        dict(ycloud_participants=()),
        dict(ycloud_participants=(A, A)),
        dict(ycloud_phone=A),
        dict(ycloud_participants=(A, "*")),
        dict(installation_id=None),
        dict(free_service_verified=False),
        dict(ycloud_operation_mode="private"),
        dict(supervised_pilot=False),
        dict(recover_authorized=True),
    ],
)
def test_closed(changes):
    assert not pilot.includes(settings(**changes), A)


def test_roster():
    s = settings()
    assert all(pilot.includes(s, p) for p in (A, B, C))
    assert not pilot.includes(s, "+15550004444")
    assert len(set(pilot.roster(s, "a") + pilot.roster(s, "b"))) == 6
    assert pilot.includes(settings(supervised_pilot=False, ycloud_participants=(A,)), A)
