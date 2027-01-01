"""Local host commands for a verified V7 Linux package. No shell or inherited compose flags."""

import fcntl
import hashlib
import json
import os
import re
import secrets
import stat
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
APP, DB = 10001, 999
ENV = {
    "HOME": "/root",
    "PATH": "/usr/sbin:/usr/bin:/sbin:/bin:/usr/local/bin",
    "COMPOSE_DISABLE_ENV_FILE": "1",
}
DOCKER = ["docker", "--host", "unix:///var/run/docker.sock"]
CORE = ["prepare", "web", "hooks", "edge", "observe"]
OPTIONAL = ["backup", "worker", "alerts"]
FILES = {
    "IMAGE",
    "REVISION",
    "SCHEMA.json",
    "tribel.tar.gz",
    "compose.yaml",
    "connected.yaml",
    "watch.yaml",
    "Caddyfile",
    "private.caddy",
    "internet.caddy",
    "manage.py",
}


def require(valid):
    if not valid:
        raise ValueError("Check package, local state, task and permissions.")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify(expected):
    manifest = BASE / "SHA256SUMS"
    require(re.fullmatch("[0-9a-f]{64}", expected) and digest(manifest) == expected)
    items = set()
    for line in manifest.read_text().splitlines():
        value, name = line.split("  ")
        require(name in FILES and name not in items)
        path = BASE / name
        require(path.is_file() and not path.is_symlink() and value == digest(path))
        items.add(name)
    require(items == FILES)
    revision = (BASE / "REVISION").read_text().strip()
    require(re.fullmatch("[0-9a-f]{40}", revision))
    return revision


def private(path, uid=APP, *, folder=False):
    info = path.lstat()
    require(info.st_uid == uid and info.st_gid == uid)
    if folder:
        require(stat.S_ISDIR(info.st_mode) and stat.S_IMODE(info.st_mode) == 0o700)
    else:
        require(
            stat.S_ISREG(info.st_mode)
            and info.st_nlink == 1
            and info.st_size > 0
            and info.st_size <= 65536
        )
        require(stat.S_IMODE(info.st_mode) in (0o600, 0o400))


def put(path, data, uid):
    with path.open("xb") as file:
        file.write(data)
    os.chown(path, uid, uid)
    private(path, uid)


def layout(state, mode):
    state.mkdir(mode=0o700)
    private(state, 0, folder=True)
    for name in [
        "db",
        "home",
        "transfer",
        "hooks",
        "web",
        "spool",
        "notice",
        "signals",
        "certificates",
        "caddy",
    ]:
        folder = state / name
        folder.mkdir(mode=0o700)
        uid = DB if name == "db" else APP
        os.chown(folder, uid, uid)
    credential = secrets.token_hex(32).encode()
    put(state / "pg-owner", credential, APP)
    put(state / "pg-owner-db", credential, DB)
    put(
        state / "layout.json",
        json.dumps(
            dict(path=str(state), mode=mode, project="tribel-" + secrets.token_hex(12))
        ).encode(),
        0,
    )


def hosts(state, mode):
    def address(obj, key):
        url = obj[key]
        domain = url.removeprefix("https://")
        require(
            url == "https://" + domain
            and len(domain) <= 253
            and re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}", domain)
        )
        require((mode == "local") == domain.endswith(".test"))
        return domain

    private(state / "web.json")
    private(state / "hooks.json")
    web = json.loads((state / "web.json").read_bytes())
    hooks = json.loads((state / "hooks.json").read_bytes())
    first, second = address(web, "origin"), address(hooks, "hook_origin")
    require(first != second and web["hook_origin"] == hooks["hook_origin"])
    if mode == "local":
        require(not web.get("smtp") and not web.get("verify_accounts"))
        require(not web.get("registrations"))
    return first, second


def call(*argv, environment=ENV, capture=False):
    result = subprocess.run(
        [*DOCKER, *argv],
        env=environment,
        cwd=BASE,
        stdin=subprocess.DEVNULL,
        capture_output=capture,
        check=True,
    )
    if capture:
        return result.stdout.decode().strip()


def handle(state, rev, task, args):
    tag = "tribel:" + rev
    if task == "load":
        require(not args)
        call("image", "load", "--input", str(BASE / "tribel.tar.gz"))
    if task in ("layout-local", "layout-connected"):
        require(not args)
        layout(state, task.split("-")[1])
        return
    private(state, 0, folder=True)
    private(state / "layout.json", 0)
    header = json.loads((state / "layout.json").read_bytes())
    mode, project = header["mode"], header["project"]
    require(header["path"] == str(state) and mode in ("local", "connected"))
    require(re.fullmatch("tribel-[0-9a-f]{24}", project))
    expected = (BASE / "IMAGE").read_text().strip()
    require(re.fullmatch("sha256:[a-f0-9]{64}", expected))
    actual = call("image", "inspect", "--format", "{{.Id}}", tag, capture=True)
    require(actual == expected)
    if task == "load":
        return
    for name in [
        "db",
        "home",
        "transfer",
        "hooks",
        "web",
        "spool",
        "notice",
        "signals",
        "certificates",
        "caddy",
    ]:
        private(state / name, DB if name == "db" else APP, folder=True)
    private(state / "pg-owner-db", DB)
    private(state / "pg-owner")
    require((state / "pg-owner").read_bytes() == (state / "pg-owner-db").read_bytes())
    site, hook = hosts(state, mode)
    env = dict(ENV, STATE=str(state), REVISION=rev, TRIBEL_SITE=site, TRIBEL_HOOK=hook)
    prefix = ["compose", "--env-file", "/dev/null", "--project-name", project, "-f", "compose.yaml"]
    online = mode == "connected"
    if online:
        prefix.extend(["-f", "connected.yaml"])
    if (state / "watch-enabled").exists():
        private(state / "watch-enabled", 0)
        require(online and (state / "watch-enabled").read_bytes() == b"observed\n")
        prefix.extend(["-f", "watch.yaml"])

    def compose(*params, capture=False):
        return call(*prefix, *params, environment=env, capture=capture)

    def run(service, *params):
        compose("run", "--rm", "--no-deps", "-T", service, *params)

    def database():
        compose("up", "-d", "--no-deps", "--wait", "--wait-timeout", "100", "postgres")

    if task == "status":
        require(not args)
        compose("--profile", "*", "ps")
        return
    if task == "stop":
        require(not args)
        compose("--profile", "*", "stop", *OPTIONAL, *CORE)
        return
    if task == "init":
        require(not args and not any((state / "home").iterdir()))
        require(not any((state / "db").iterdir()))
        database()
        run("setup", "init")
        return
    private(state / "home" / "initialized")
    require((state / "db" / "PG_VERSION").read_text().strip() == "17")
    if task == "database":
        require(not args)
        database()
    elif task == "start":
        require(not args)
        require(
            not any(
                os.path.lexists(state / "home" / n)
                for n in (
                    "FREEZE",
                    "QUARANTINE",
                    "upgrade.json",
                    "retired.json",
                    "return.json",
                    "DRAIN",
                )
            )
        )
        current = compose("--profile", "*", "ps", "--status", "running", "--services", capture=True)
        require(set(current.splitlines()) <= {"postgres"})
        database()
        compose("up", "--wait", "--wait-timeout", "150", "-d", *CORE)
    elif task in ("worker", "alerts", "backup"):
        require(online and not args)
        for secret in {
            "alerts": ["alerts.json"],
            "backup": ["vault.json", "vault-pass"],
            "worker": ["authority.json", "model"],
        }[task]:
            private(state / secret)
        if task == "alerts":
            require((state / "watch-enabled").exists())
        compose("up", "--no-deps", "-d", task)
    elif task == "test-alert":
        require(online and not args)
        private(state / "alerts.json")
        run("alerts", "alerts", "--config", "/run/tribel/alerts.json", "--test")
    elif task == "stop-extra":
        require(len(args) == 1 and args[0] in OPTIONAL)
        compose("--profile", "*", "stop", *args)
    elif task == "check":
        require(not args)
        for service in ("web", "hooks"):
            compose("exec", "-T", service, "python", "-m", "rj_studio_ai.tribel", "probe", service)
    elif task == "upgrade":
        require(not args)
        run("setup", "upgrade")
    elif task == "freeze" and args:
        require(online and len(args) == 2 and args[0] == "--target")
        run("capture", task, *args)
    elif task in ("backup-once", "record-drill"):
        require(online)
        run("capture", "backup" if task == "backup-once" else task, *args)
    elif task in ("import", "cut-request", "cut-apply"):
        private(state / "origin", folder=True)
        private(state / "linked.json")
        run("migrate", task, "--origin", "/origin", *args)
    elif task in ("pending", "stage-effect", "apply-effect"):
        require(online)
        private(state / "authority.json")
        run("control", task, *args)
    elif task in (
        "identity",
        "grant-request",
        "freeze",
        "drain",
        "pin",
        "thaw",
        "return-choice",
        "return-retire",
    ):
        run("operate", task, *args)
    else:
        raise ValueError


def main(checksum, path, task, *args):
    os.umask(0o077)
    require(sys.platform == "linux" and os.geteuid() == 0 and os.getegid() == 0)
    state = Path(path)
    require(
        state.is_absolute() and state == state.resolve() and re.fullmatch(r"/[A-Za-z0-9_/-]+", path)
    )
    require(not state.is_relative_to(BASE) and not BASE.is_relative_to(state))
    revision = verify(checksum)
    with Path("/run/lock/tribel-" + hashlib.sha256(str(state).encode()).hexdigest()).open(
        "a"
    ) as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        handle(state, revision, task, list(args))


if __name__ == "__main__":
    try:
        main(*sys.argv[1:])
    except Exception as exc:
        sys.exit(
            "Operação V7 recusada (" + type(exc).__name__ + "). Confira pacote, tarefa e estado."
        )
