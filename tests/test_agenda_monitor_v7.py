"""Run the release probe itself, with synthetic services and no network."""

import json
import os
import subprocess
import sys

import pytest
from test_agenda_deploy87 import ROOT, SITE, write


@pytest.mark.parametrize("google", [True, False])
def test_installed_login_matches_context_exactly(tmp_path, google):
    config = {"origin": "https://" + SITE["DOMAIN"]}
    if google:
        config["google_client_id"] = "123-example.apps.googleusercontent.com"
    path = write(tmp_path / "installed", json.dumps(config))
    context = dict(mode="team", online=True, team=True, inbox=None, capture=False, recovery="mail")
    if google:
        context["google"] = True

    def probe(data, ok=False):
        result = subprocess.run(
            [sys.executable, "-I", ROOT / "verify.py", "runtime", path],
            input=json.dumps(data),
            text=True,
            env=SITE,
            capture_output=True,
        )
        assert result.returncode == (0 if ok else 1)
        assert "googleusercontent" not in result.stderr and not result.stdout

    probe(context, ok=True)
    for alternate in [
        {"online": 1},
        {"capture": True},
        {"mode": "demo"},
        {"recovery": "disabled"},
        {"inbox": "external"},
        {"google": False},
    ]:
        probe(context | alternate)
    if google:
        probe({k: v for k, v in context.items() if k != "google"})
    else:
        probe(context | dict(google=True))


@pytest.mark.parametrize("mode", ["monitor", "status"])
def test_observer_separates_alerts_and_never_restarts_linked(tmp_path, mode):
    script = r"""
set -euo pipefail
source "$1"
freeze="$STATE/FREEZE"
exec 8>"$STATE/maintenance"
"$LOCK_PY" -c 'import fcntl; fcntl.flock(8, fcntl.LOCK_EX)'
data=linked
dc() {
  echo "$*" >> "$STATE/calls"
  case "$1" in
    ps) echo "id";;
    exec)
      "$LOCK_PY" -c 'import fcntl,sys
with open(sys.argv[1]) as backup:
    fcntl.flock(backup, fcntl.LOCK_EX | fcntl.LOCK_NB)' "$STATE/maintenance" || return 1
      [[ $CHANNEL == ok ]];;
    *) exit 2;;
  esac
}
docker() {
  case "$1" in
    inspect) echo "$HEALTH";;
    logs) echo "$LOGS";;
    *) exit 2;;
  esac
}
df() { echo fake fake fake fake 6% /; }
recent() { [[ $BACKUP == fresh ]]; }
python3() { echo "public" >> "$STATE/calls"; [[ $PUBLIC == ok ]]; }
timeout() { echo cert; }
openssl() { read -r certificate; [[ $certificate == cert ]]; }
observe "$2"
"""
    env = dict(**SITE, HEALTH="healthy", CHANNEL="ok", BACKUP="fresh", LOGS="", PUBLIC="ok")
    env.update(STATE=str(tmp_path), PATH=os.defpath, LOCK_PY=sys.executable)
    for overrides in [
        {},
        {"HEALTH": "unhealthy"},
        {"LOGS": "ERROR: sensitive sample"},
        {"BACKUP": "old"},
        {"PUBLIC": "no"},
        {"BACKUP": "old", "CHANNEL": "paused"},
    ]:
        result = subprocess.run(
            ["/bin/bash", "-c", script, "observe", ROOT / "observe", mode],
            env=env | overrides,
            text=True,
            capture_output=True,
        )
        assert result.returncode == int(bool(overrides)), result.stderr
        assert "sensitive" not in result.stdout + result.stderr
        calls = (tmp_path / "calls").read_text()
        assert "--channel-status" in calls and "public" in calls
        assert "restart" not in calls and not (tmp_path / "restarted").exists()
        if "CHANNEL" in overrides:
            assert "Cópia recente" in result.stderr and "Canal local" in result.stderr
        (tmp_path / "calls").unlink()
