"""Create a single synthetic V2 input on an ephemeral GitHub-hosted Docker runner."""

import os
import subprocess
from pathlib import Path

import pytest
from fixture_migration_v7 import closed, include
from migration_v7 import (
    fresh as fresh,
)
from migration_v7 import (
    mailbox as mailbox,
)
from migration_v7 import (
    offer as offer,
)
from migration_v7 import (
    pytestmark as marks,
)
from migration_v7 import (
    salon as salon,
)
from migration_v7 import (
    sessions as sessions,
)
from migration_v7 import (
    source as source,
)
from migration_v7 import (
    use_numeric_business_account as use_numeric_business_account,
)

from rj_studio_ai.livia_pg import cluster

pytestmark = [
    *marks,
    pytest.mark.skipif(
        any(
            os.getenv(k) != v
            for k, v in {
                "GITHUB_ACTIONS": "true",
                "RUNNER_ENVIRONMENT": "github-hosted",
                "LIVIA_PG_PORT": "56472",
                "LIVIA_COMPOSE": "0",
                "TRIBEL_LAB_SOURCE": "1",
            }.items()
        ),
        reason="disposable Linux package test only",
    ),
]


def test_seed(source, tmp_path):
    folder = Path(os.environ["RUNNER_TEMP"]) / "tribel-input"
    assert folder.is_absolute() and folder.resolve() == folder
    assert cluster.LOCAL["port"] == 56472
    name = "tribel-v2-fixture"
    label = subprocess.check_output(
        ["docker", "inspect", "--format", '{{index .Config.Labels "org.tribel.fixture"}}', name],
        timeout=10,
    )
    assert label.strip() == os.environ["TRIBEL_REVISION"].encode()
    closed(tmp_path, source)
    include(folder, source)
    for args in (
        [
            "pg_basebackup",
            "-U",
            "postgres",
            "--no-password",
            "--checkpoint=fast",
            "--wal-method=stream",
            "--manifest-checksums=SHA256",
            "--pgdata=/physical",
        ],
        ["pg_verifybackup", "--quiet", "/physical"],
    ):
        subprocess.run(
            ["docker", "exec", "--user", "postgres", name, *args],
            check=True,
            timeout=90,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
