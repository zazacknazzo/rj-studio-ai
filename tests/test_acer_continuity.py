import fcntl
import json
import shutil
import sqlite3
from pathlib import Path
from types import SimpleNamespace

import pytest
import test_console_runtime as runtime_fixtures

from rj_studio_ai.acer_continuity import ContinuityError, compare, relocate, snapshot
from rj_studio_ai.container_runtime import (
    compose_command,
    docker_environment,
    ensure_container_engine,
)

runtime = runtime_fixtures.runtime


def prepared(bridge):
    session = bridge.source / ".local/b1/sessions/webjs/default"
    session.mkdir(parents=True)
    (session / "synthetic-profile").write_text("synthetic-session")
    bridge.config["sessions"] = str(session.parent.parent)
    bridge.versions.set_setting("runtime", bridge.config)
    return snapshot(bridge.directory)


def test_snapshot_and_compare_are_read_only_and_keep_consumption(runtime):
    bridge, _, _ = runtime
    reference = prepared(bridge)
    before = {p: p.read_bytes() for p in bridge.source.rglob("*") if p.is_file()}
    result = compare(bridge.directory, reference)
    assert result["preserved"] and not result["activation_performed"]
    assert result["usage"] == {"calls": 1, "tokens": 6000, "microusd": 30000}
    assert all(p.read_bytes() == data for p, data in before.items())
    text = json.dumps(reference)
    assert "WAHA_" not in text and str(bridge.source) not in text
    assert "synthetic-session" not in text


def test_verifier_refuses_tamper_and_missing_session(runtime):
    bridge, _, _ = runtime
    reference = prepared(bridge)
    profile = Path(bridge.config["sessions"]) / "webjs/default/synthetic-profile"
    profile.unlink()
    with pytest.raises(ContinuityError, match="sessions_missing"):
        compare(bridge.directory, reference)
    profile.write_text("synthetic-session")
    assert compare(bridge.directory, reference, strict_sessions=True)["session_copy_identical"]
    profile.write_text("different-session")
    with pytest.raises(ContinuityError, match="session_copy_not_identical"):
        compare(bridge.directory, reference, strict_sessions=True)
    journal = bridge.root / ".local/b1/control/safety.jsonl"
    journal.write_bytes(journal.read_bytes().replace(b'"tokens":6000', b'"tokens":6001'))
    with pytest.raises(ContinuityError, match="journal_integrity"):
        snapshot(bridge.directory)


def test_linux_commands_do_not_start_colima_or_use_its_socket(monkeypatch):
    from rj_studio_ai import container_runtime

    monkeypatch.setattr(container_runtime.sys, "platform", "linux")
    monkeypatch.delenv("DOCKER_HOST", raising=False)
    assert "DOCKER_HOST" not in docker_environment()
    assert compose_command() == ["docker", "compose"]
    calls = []
    monkeypatch.setattr(
        container_runtime.subprocess,
        "run",
        lambda args, **kwargs: calls.append(args) or SimpleNamespace(returncode=0),
    )
    ensure_container_engine()
    assert calls == [["docker", "info"]]


def test_amd64_composition_preserves_approved_roots(runtime):
    import yaml

    bridge, _, _ = runtime
    bridge.config.update(platform="linux/amd64", sessions=str(bridge.source / "preserved-session"))
    bridge.write_composition()
    data = yaml.safe_load((bridge.directory / "compose.runtime.yaml").read_text())
    waha, backend = data["services"]["waha"], data["services"]["backend"]
    assert waha["platform"] == "linux/amd64"
    assert "@sha256:292034dc" in waha["build"]["args"]["WAHA_BASE"]
    assert waha["volumes"] == [str(bridge.source / "preserved-session") + ":/app/.sessions"]
    assert backend["environment"]["WAHA_MONTHLY_BUDGET_REQUIRED"] == "true"


def test_relocation_requires_complete_copy_and_changes_only_path_setting(runtime, tmp_path):
    bridge, _, _ = runtime
    reference = prepared(bridge)
    target = tmp_path / "linux-repo"
    shutil.copytree(bridge.source, target)
    console = tmp_path / "linux-console"
    shutil.copytree(bridge.directory, console)
    with pytest.raises(ContinuityError, match="source_stop_confirmation"):
        relocate(
            console,
            reference,
            previous_repo=bridge.source,
            target_repo=target,
            source_stopped=False,
        )
    with sqlite3.connect(console / "intelligence.db") as c:
        before = c.execute("SELECT id,document,digest FROM versions ORDER BY id").fetchall()
    with (target / ".local/b1/control/process.lock").open("r+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(ContinuityError, match="destination_backend_must_be_stopped"):
            relocate(
                console,
                reference,
                previous_repo=bridge.source,
                target_repo=target,
                source_stopped=True,
            )
    result = relocate(
        console, reference, previous_repo=bridge.source, target_repo=target, source_stopped=True
    )
    assert result["paths_relocated"] and result["session_copy_identical"]
    assert not result["activation_performed"] and not result["source_stop_independently_proven"]
    with sqlite3.connect(console / "intelligence.db") as c:
        after = c.execute("SELECT id,document,digest FROM versions ORDER BY id").fetchall()
        cfg = json.loads(c.execute("SELECT value FROM settings WHERE key='runtime'").fetchone()[0])
    assert before == after
    assert Path(cfg["root"]).is_relative_to(target) and cfg["platform"] == "linux/amd64"
    assert compare(console, reference, strict_sessions=True)["preserved"]
