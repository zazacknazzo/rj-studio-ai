import json
from io import StringIO

import pytest

from rj_studio_ai.livia_pg import installation_plan as plan


def sample(name, digit, segment):
    return dict(
        company_key=digit * 32,
        installation_id="a" + digit * 31,
        project=name,
        segment=segment,
        panel=f"{name}.example.test",
        hooks=f"hooks.{name}.example.test",
        state=f"/srv/livia/{name}",
        database=f"db-{name}",
        backup=f"backup-{name}",
        channel=digit * 64,
        authority="b" + digit * 63,
        credentials="c" + digit * 63,
    )


def run(monkeypatch, **changes):
    data = [sample("aurora", "1", "beleza"), sample("cena", "2", "audiovisual") | changes]
    monkeypatch.setattr(plan.sys, "stdin", StringIO(json.dumps(data)))
    plan.main()


def test_isolated_plans(monkeypatch):
    run(monkeypatch)
    run(monkeypatch, segment="beleza")


@pytest.mark.parametrize("field", sorted(set(plan.Installation.model_fields) - {"segment"}))
def test_duplicate(monkeypatch, field):
    with pytest.raises(SystemExit):
        run(monkeypatch, **{field: sample("aurora", "1", "beleza")[field]})


@pytest.mark.parametrize(
    "changes",
    [
        dict(hooks="AURORA.EXAMPLE.TEST."),
        dict(hooks="cena.example.test"),
        dict(state="/srv/livia/aurora/subdir"),
        dict(state="/srv/livia/../outra"),
        dict(state="/srv/livia//cena"),
        dict(state="/srv/livia/"),
        dict(hooks="https://user:privado@example.test"),
        dict(unknown="privado"),
        dict(channel="privado"),
    ],
)
def test_reject_without_echo(monkeypatch, changes):
    with pytest.raises(SystemExit) as exc:
        run(monkeypatch, **changes)
    assert "privado" not in str(exc.value)


def test_duplicate_json_key(monkeypatch):
    monkeypatch.setattr(plan.sys, "stdin", StringIO('[{"x":0,"x":1}]'))
    with pytest.raises(SystemExit, match="repetido"):
        plan.main()


def test_documented_inventory(monkeypatch):
    from pathlib import Path

    path = Path(__file__).resolve().parents[1] / "checks/livia/instalacoes-exemplo.json"
    monkeypatch.setattr(plan.sys, "stdin", StringIO(path.read_text()))
    plan.main()
