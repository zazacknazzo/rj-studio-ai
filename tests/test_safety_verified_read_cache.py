"""Skip repeated HMAC work only for identical complete authenticated bytes."""

import pytest

from rj_studio_ai.waha_safety import WahaSafetyError, WahaSafetyJournal


def journal(tmp_path):
    return WahaSafetyJournal(
        tmp_path / "control",
        tmp_path / "witness/head.json",
        key="synthetic-journal-integrity-key-only",
        scope={"test": "read-cache"},
    )


def test_unchanged_full_bytes_need_no_repeated_hmac(tmp_path, monkeypatch):
    safety = journal(tmp_path)
    try:
        safety.change("resume")
        safety.refresh()

        def unexpected(*args, **kwargs):
            raise AssertionError("identical bytes were authenticated again")

        monkeypatch.setattr("rj_studio_ai.waha_safety.hmac.new", unexpected)
        safety.refresh()
        assert not safety.paused
    finally:
        safety.close()


@pytest.mark.parametrize("target", ["journal", "witness", "rollback"])
def test_changed_content_or_witness_is_still_verified_and_rejected(tmp_path, target):
    safety = journal(tmp_path)
    try:
        before = safety.path.read_bytes(), safety.witness.read_bytes()
        safety.change("resume")
        safety.refresh()
        if target == "journal":
            safety.path.write_bytes(safety.path.read_bytes().replace(b"resume", b"resumx"))
        elif target == "witness":
            safety.witness.write_bytes(
                safety.witness.read_bytes().replace(b'"sequence":2', b'"sequence":9')
            )
        else:
            safety.path.write_bytes(before[0])
            safety.witness.write_bytes(before[1])
        with pytest.raises(WahaSafetyError, match="integrity_failed|live_rollback"):
            safety.refresh()
    finally:
        safety.close()
