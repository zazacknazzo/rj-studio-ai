"""Local Docker commands for the Mac and the dedicated Linux/WSL host."""

import os
import subprocess
import sys
from pathlib import Path


def docker_environment():
    env = dict(os.environ)
    if sys.platform == "darwin":
        env.setdefault("DOCKER_HOST", "unix://" + str(Path.home() / ".colima/default/docker.sock"))
    return env


def compose_command():
    # The WSL package installs the supported Compose plugin, not docker-compose.
    return ["docker-compose"] if sys.platform == "darwin" else ["docker", "compose"]


def ensure_container_engine():
    if sys.platform == "darwin":
        status = subprocess.run(["colima", "status"], capture_output=True, check=False)
        if status.returncode:
            subprocess.run(
                ["colima", "start", "--cpu", "4", "--memory", "6"],
                capture_output=True,
                check=True,
                timeout=90,
            )
    else:
        # Linux services are owned by systemd. Opening a panel doesn't change them.
        subprocess.run(
            ["docker", "info"],
            env=docker_environment(),
            capture_output=True,
            check=True,
            timeout=10,
        )
