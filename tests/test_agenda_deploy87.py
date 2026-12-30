"""Inspect the actual Linux package with synthetic private files and a local curl stand-in."""

import json
import os
import secrets
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1] / "infra" / "agenda"
SITE = dict(SITE="treino", DOMAIN="agenda.example.test", STATE="/var/lib/livia-treino")


def write(path, data):
    path.touch(mode=0o600)
    path.write_text(data)
    return path


def check(action, path, *, success=False, env=None):
    result = subprocess.run(
        [sys.executable, "-I", ROOT / "verify.py", action, path],
        env={**SITE, **(env or {})},
        capture_output=True,
        text=True,
    )
    assert result.stdout == ""
    assert result.returncode == (0 if success else 1), result.stderr
    if success:
        assert not result.stderr
    assert "Traceback" not in result.stderr
    return result.stderr


@pytest.fixture
def deployment(tmp_path):
    token = secrets.token_hex(12)
    password = write(tmp_path / "vault", token)
    common = "".join(f"{name}={value}\n" for name, value in SITE.items())
    write(tmp_path / "monitor.env", common + f"PING=https://hc-ping.com/{token}\n")
    write(
        tmp_path / "backup.env",
        common
        + "RESTIC_REPOSITORY=s3:https://vault.example.test/staff/daily\n"
        + f"RESTIC_PASSWORD_FILE={password}\n"
        + f"AWS_ACCESS_KEY_ID={token}\nAWS_SECRET_ACCESS_KEY={token}\n"
        + "AWS_DEFAULT_REGION=local-test\n",
    )
    return token


def test_service_files_are_distinct_and_not_executed(tmp_path, deployment):
    check("services", tmp_path, success=True)
    monitor = tmp_path / "monitor.env"
    original = monitor.read_text()
    marker = tmp_path / "ran"
    for changed in [
        original + f"AWS_SECRET_ACCESS_KEY={deployment}\n",
        original + "SITE=treino\n",
        original.replace("treino", "oficial"),
        original.replace("hc-ping.com", "hc-ping.com.example.test"),
        original + f"EXTRA=$(touch {marker})\n",
    ]:
        write(monitor, changed)
        assert deployment not in check("services", tmp_path)
        assert not marker.exists()


def test_no_plaintext_storage_or_shared_password_file(tmp_path, deployment):
    backup = tmp_path / "backup.env"
    original = backup.read_text()
    for changed in [
        original.replace("s3:https", "s3:http"),
        original.replace("vault.example.test", f"{deployment}@vault.example.test"),
        original.replace("/daily", ""),
        original.replace("AWS_DEFAULT_REGION", "MISSING"),
    ]:
        write(backup, changed)
        assert deployment not in check("services", tmp_path)
    write(backup, original)
    password = tmp_path / "vault"
    password.chmod(0o644)
    check("services", tmp_path)
    password.chmod(0o600)
    password.rename(tmp_path / "target")
    password.symlink_to(tmp_path / "target")
    check("services", tmp_path)


def test_private_config_is_exact_and_sanitized(tmp_path):
    secret = secrets.token_hex(32)
    private = json.dumps({"origin": "https://" + SITE["DOMAIN"], "mfa_key": secret})
    path = write(tmp_path / "site.json", private)
    check("config", path, success=True)
    for invalid in [
        private[:-2],
        private.replace("https:", "http:"),
        private.replace("agenda.", "different."),
        '{"origin": "https://other.test",' + private[1:],
    ]:
        write(path, invalid)
        assert secret not in check("config", path)
    write(path, private)
    path.chmod(0o640)
    check("config", path)


def test_backup_age_needs_full_id_even_if_timestamp_is_fresh(tmp_path):
    now = int(time.time())
    timestamp = write(tmp_path / "last-copy", str(now))
    check("recent", tmp_path)
    snapshot = write(tmp_path / "snapshot", secrets.token_hex(4))
    check("recent", tmp_path)
    write(snapshot, secrets.token_hex(32))
    check("recent", tmp_path, success=True)
    for invalid in [str(now + 300), str(now - 900), f"{now}-1", ""]:
        write(timestamp, invalid)
        check("recent", tmp_path)


def test_public_probe_requires_https_service_and_denied_guest(tmp_path):
    # The probe cannot fall through to a real curl. No network, Docker or privileged user.
    stand_in = write(
        tmp_path / "curl",
        """#!/bin/sh
test "$1" = -qs && test "$4" = -o && test "$5" = /dev/null || exit 8
case "$8" in
    https://agenda.example.test/health) printf %s "$HEALTH" ;;
    https://agenda.example.test/api/agenda) printf %s "$GUEST"; exit "$FAIL" ;;
    *) exit 9 ;;
esac
""",
    )
    stand_in.chmod(0o700)
    env = dict(PATH=os.fspath(tmp_path), HEALTH="200", GUEST="401", FAIL="0")
    check("public", SITE["DOMAIN"], success=True, env=env)
    for changed in [dict(HEALTH="503"), dict(GUEST="200"), dict(GUEST="302"), dict(FAIL="28")]:
        check("public", SITE["DOMAIN"], env=env | changed)


def test_seal_changes_when_channel_or_credential_changes(tmp_path):
    def seal():
        result = subprocess.run(
            [sys.executable, "-I", ROOT / "verify.py", "seal", tmp_path],
            check=True,
            capture_output=True,
            text=True,
        )
        assert not result.stderr and len(result.stdout.strip()) == 64
        return result.stdout

    marker = write(tmp_path / "profile", secrets.token_hex())
    one = seal()
    journal = write(tmp_path / "journal", secrets.token_hex())
    two = seal()
    assert one != two and two == seal()
    marker.rename(tmp_path / "renamed")
    three = seal()
    assert two != three
    journal.write_text(secrets.token_hex())
    assert seal() != three
    (tmp_path / "other").symlink_to(journal)
    check("seal", tmp_path)
