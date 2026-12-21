"""Create the separate Lívia V5.1 launcher on macOS without embedding secrets."""

import json
import shlex
import subprocess
import sys
from pathlib import Path


def build(out):
    if out.exists() or out.suffix != ".app":
        raise ValueError("Use um novo caminho com extensão .app")
    script = Path(__file__).with_name("control.py").resolve()
    if 'data-lab="livia-5.1"' not in script.with_name("index.html").read_text(encoding="utf-8"):
        raise ValueError("Esta pasta não corresponde ao laboratório da Lívia V5.1.")
    command = shlex.join([sys.executable, str(script), "start"])
    subprocess.run(
        [
            "/usr/bin/osacompile",
            "-o",
            str(out),
            "-e",
            "try",
            "-e",
            "do shell script " + json.dumps(command, ensure_ascii=False),
            "-e",
            "on error",
            "-e",
            'display alert "Lívia V5.1 · Laboratório" message '
            '"Não foi possível abrir a conversa. Confira o registro local do laboratório."',
            "-e",
            "end try",
        ],
        check=True,
    )


if __name__ == "__main__":
    build(Path(sys.argv[1]).resolve())
