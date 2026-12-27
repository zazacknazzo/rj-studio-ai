"""Lab-only evidence. The CI job has a disposable Linux Docker engine and no API key."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(
    os.getenv("LIVIA_PG_TEST") != "1" or os.getenv("LIVIA_WORKER_TEST") != "1",
    reason="requires the disposable integration environment",
)


def test_synthetic_lab_and_isolated_database(tmp_path):
    # The regular PostgreSQL fixture owns its own port and password. Never reuse either.
    repo = tmp_path / "checkout"
    repo.mkdir()
    subprocess.run(["git", "checkout-index", "--all", f"--prefix={repo}/"], cwd=ROOT, check=True)
    modules = Path("infra/waha-authority/node_modules")
    (repo / modules).symlink_to(ROOT / modules, target_is_directory=True)
    env = {
        "HOME": os.environ["HOME"],
        "PATH": os.environ["PATH"],
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONPATH": "src:tests:checks/livia",
    }
    subprocess.run(
        [
            sys.executable,
            "-B",
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            "-o",
            "addopts=",
            "--tb=short",
            "checks/livia/test_prova59.py",
            "tests/test_luna_integrated54.py",
            "tests/test_luna_conditional54.py",
            "tests/test_luna_transport54.py",
        ],
        cwd=repo,
        env=env,
        check=True,
    )
    code = """
import os
from pathlib import Path
import prova59 as lab

os.umask(0o077)
assert lab.ROOT == Path.cwd()
lab.NATIVE = lab.ROOT / "absent"
with lab.disposable_db():
    assert (lab.ROOT / ".local/pg-owner").is_file()
    try:
        lab.signed_tests(lab.ROOT)
    except RuntimeError:
        print((lab.ROOT / "booking.log").read_text()[-1600:])
        raise
assert not (lab.ROOT / ".local/pg-owner").exists()
"""
    subprocess.run([sys.executable, "-B", "-c", code], cwd=repo, env=env, check=True)
