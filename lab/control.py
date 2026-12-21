"""Start or stop only the local lab process."""

import os
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import urlopen

os.umask(0o077)
here = Path(__file__).resolve().parent
private = here.parents[1] / "private"
pidfile = private / "server.pid"
server = str(here / "server.py")
url = "http://127.0.0.1:58767/"


def alive():
    if not pidfile.exists():
        return False
    pid = int(pidfile.read_text())
    check = subprocess.run(
        ["/bin/ps", "-p", str(pid), "-o", "command="], capture_output=True, text=True
    )
    return check.stdout.strip().endswith(" " + server)


def main(action):
    if action not in {"start", "stop", "restart", "serve"}:
        raise SystemExit("Ação desconhecida.")
    if action in ("stop", "restart") and alive():
        os.kill(int(pidfile.read_text()), 15)
        for _ in range(320):
            if not alive():
                break
            time.sleep(0.1)
        else:
            raise SystemExit("Aguarde a conclusão do turno.")
    if action == "stop":
        return
    if not alive():
        with (private / "server.log").open("ab") as log:
            proc = subprocess.Popen(
                [sys.executable, server],
                cwd=here,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=log,
                start_new_session=True,
            )
            pidfile.write_text(str(proc.pid))
    for _ in range(120):
        if not alive():
            break
        try:
            with urlopen(url, timeout=1) as r:
                if b'data-lab="livia-5.1"' in r.read() and alive():
                    if action != "serve":
                        subprocess.run(["/usr/bin/open", url + "#nova"], check=True)
                    return
        except OSError:
            pass
        time.sleep(0.1)
    raise SystemExit("Não foi possível abrir o laboratório. Confira server.log.")


if __name__ == "__main__":
    main(sys.argv[1])
