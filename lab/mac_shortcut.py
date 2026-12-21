"""Build a local macOS launcher outside Git without embedding any secrets."""

import json
import shlex
import subprocess
import sys
from pathlib import Path


def build(out):
    if out.exists() or out.suffix != ".app":
        raise ValueError("Use um novo caminho com extensão .app")
    script = Path(__file__).with_name("control.py").resolve()
    command = shlex.join([sys.executable, str(script), "start"])
    subprocess.run(
        [
            "/usr/bin/osacompile",
            "-o",
            str(out),
            "-e",
            "do shell script " + json.dumps(command, ensure_ascii=False),
        ],
        check=True,
    )


if __name__ == "__main__":
    build(Path(sys.argv[1]).resolve())
