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
import time
from contextlib import ExitStack, contextmanager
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
    "guide.yaml",
    "Caddyfile",
    "private.caddy",
    "internet.caddy",
    "manage.py",
    "reader.sh",
    "witness.py",
}


def require(valid):
    if not valid:
        raise ValueError("Check package, local state, task and permissions.")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify(expected, *, emergency=False):
    manifest = BASE / "SHA256SUMS"
    require(re.fullmatch("[0-9a-f]{64}", expected) and digest(manifest) == expected)
    items = set()
    for line in manifest.read_text().splitlines():
        value, name = line.split("  ")
        require(name in FILES and name not in items)
        path = BASE / name
        if not emergency or name == "manage.py":
            require(path.is_file() and not path.is_symlink() and value == digest(path))
        items.add(name)
    require(items == FILES)
    if emergency:
        return None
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
        "source-client",
        "source-socket",
    ]:
        folder = state / name
        folder.mkdir(mode=0o700)
        uid = DB if name in ("db", "source-socket") else APP
        os.chown(folder, uid, uid)
    # Placeholder for a nested read-only mount. The actual server socket
    # comes from a different directory owned by PostgreSQL.
    placeholder = state / "source-client" / ".s.PGSQL.5432"
    placeholder.touch(mode=0o600, exist_ok=False)
    os.chown(placeholder, APP, APP)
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


EMERGENCY = ("status", "stop", "stop-extra")
OPTIONS = {
    "identity": ("--out",),
    "pin": ("--public",),
    "backup-once": ("--out",),
    "record-drill": ("--proof",),
    "import": ("--out",),
    "cut-request": ("--operation", "--out"),
    "cut-apply": ("--decision",),
    "cut-status": ("--decision",),
    "grant-request": ("--form", "--out"),
    "pending": ("--form", "--out"),
    "stage-effect": ("--form",),
    "apply-effect": ("--form",),
    "return-choice": ("--out",),
    "return-retire": ("--decision", "--out"),
}
PLAIN = (
    "layout-local",
    "layout-connected",
    "load",
    "status",
    "stop",
    "init",
    "init-db",
    "prepare-once",
    "database",
    "start",
    "check",
    "worker",
    "backup",
    "alerts",
    "test-alert",
    "drain",
    "retire-drain",
    "upgrade",
    "thaw",
)


def arguments(state, task, args):
    """Only transfer files with simple names can enter the operator ceremony."""
    if task == "stop-extra":
        require(len(args) == 1 and args[0] in OPTIONAL)
    elif task == "freeze":
        require(
            not args
            or len(args) == 2
            and args[0] == "--target"
            and re.fullmatch("[a-f0-9]{64}", args[1])
        )
    elif task == "backup-once" and not args:
        return
    elif task in PLAIN:
        require(not args)
    else:
        require(task in OPTIONS)
        names = OPTIONS[task]
        require(len(args) == 2 * len(names) and set(args[::2]) == set(names))
        private(state / "transfer", folder=True)
        for flag, value in zip(args[::2], args[1::2], strict=True):
            if flag == "--operation":
                require(value in ("preview", "reverted", "released"))
                continue
            require(re.fullmatch(r"/transfer/[a-zA-Z0-9][a-zA-Z0-9_.-]{0,96}", value))
            file = state / "transfer" / Path(value).name
            if flag == "--out":
                require(not os.path.lexists(file))
            else:
                private(file)


def vault(state):
    private(state / "vault.json")
    private(state / "vault-pass")
    config = json.loads((state / "vault.json").read_bytes())
    require(config["password_file"] == "/run/tribel/vault-pass")
    require(config["repository"].startswith("s3:https://"))


def project_ids(project):
    items = call(
        "container",
        "ls",
        "--all",
        "--no-trunc",
        "--quiet",
        "--filter",
        "label=com.docker.compose.project=" + project,
        capture=True,
    ).splitlines()
    require(len(set(items)) == len(items))
    require(all(re.fullmatch("[0-9a-f]{64}", item) for item in items))
    return items


def inventory(project):
    """Read only fixed fields, never the container environment or command."""
    items = project_ids(project)
    fields = [
        ".Id",
        ".State.Status",
        ".Image",
        'index .Config.Labels "com.docker.compose.service"',
        'index .Config.Labels "org.tribel.revision"',
        'index .Config.Labels "com.docker.compose.project"',
        ".Config.Image",
        'index .Config.Labels "org.tribel.watch"',
        ".State.StartedAt",
    ]
    template = "|".join("{{" + f + "}}" for f in fields)
    for attempt in range(3):
        if not items:
            return []
        try:
            entries = call("container", "inspect", "--format", template, *items, capture=True)
            break
        except subprocess.CalledProcessError:
            if attempt == 2:
                raise
            current = project_ids(project)
            # Retry a disappearing one-off container, never mask a persistent inspection error.
            if not set(items).difference(current):
                raise
            items = current
    result = []
    for line in entries.splitlines():
        cid, status, image, name, revision, label, requested, watch, started = line.split("|")
        require(label == project and cid in items and re.fullmatch("[a-z0-9_-]+", name))
        require(started and started != "<no value>")
        require(
            status in ("created", "running", "paused", "restarting", "removing", "exited", "dead")
        )
        result.append(
            dict(
                cid=cid,
                status=status,
                image=image,
                name=name,
                revision=revision,
                reference=requested,
                watch=watch == "enabled",
                started=started,
            )
        )
    require(len(result) == len(items) and {row["cid"] for row in result} == set(items))
    return result


def running(project):
    return [row for row in inventory(project) if row["status"] not in ("created", "exited")]


def processes(rows):
    """Both replacement and restart invalidate checks performed on a previous instance."""
    return {(row["name"], row["cid"], row["started"]) for row in rows}


def requested(state, name):
    require(name in OPTIONAL)
    path = state / ("expect-" + name)
    if not os.path.lexists(path):
        return False
    private(path, 0)
    require(path.read_bytes() == b"requested\n")
    return True


def expectation(state, name, enabled):
    """Record intent under the host lock, never start an optional service implicitly."""
    if requested(state, name) == enabled:
        return
    path = state / ("expect-" + name)
    if enabled:
        with path.open("xb") as output:
            output.write(b"requested\n")
            output.flush()
            os.fsync(output.fileno())
        private(path, 0)
    else:
        path.unlink()
    fd = os.open(state, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def coverage(state, seen):
    required = {name for name in OPTIONAL if requested(state, name)}
    return dict(
        checked=sorted(seen),
        excluded=sorted(set(OPTIONAL) - required - seen),
        missing=sorted(required - seen),
    )


def local_control(project, task, args):
    """A lost tag or a broken credential must not disable a local stop."""
    items = inventory(project)
    if task == "status":
        print(
            json.dumps(
                [dict(service=i["name"], status=i["status"], image=i["image"]) for i in items]
            )
        )
        return
    chosen = (
        args
        if task == "stop-extra"
        else ["edge", "worker", "alerts", "backup", "web", "hooks", "prepare", "observe", "reader"]
    )
    failed = False
    for name in chosen:
        for item in items:
            if item["name"] == name and item["status"] not in ("created", "exited"):
                try:
                    call(
                        "container",
                        "stop",
                        "--timeout",
                        str({"worker": 180, "backup": 600}.get(name, 75)),
                        item["cid"],
                        capture=True,
                    )
                except subprocess.CalledProcessError:
                    failed = True
    require(not failed and not any(row["name"] in chosen for row in running(project)))


def compatible(rows, revision, expected, images, *, ready=False, watch=False):
    seen = set()
    for row in rows:
        name = row["name"]
        require(
            row["status"] == "running"
            and name in [*CORE, *OPTIONAL, "postgres"]
            and name not in seen
        )
        seen.add(name)
        require(row["reference"] == images[name])
        if name != "postgres":
            require(row["revision"] == revision)
        if name == "observe" and ready:
            require(row["watch"] == watch)
        if name not in ("postgres", "edge"):
            require(row["image"] == expected)
    if ready:
        require(seen.issuperset([*CORE, "postgres"]))
    return seen


def initializing(state, project, revision):
    """Only resume an empty application whose data directory we prepared."""
    directory = state / "db"
    require(not any((state / "home").iterdir()))
    pending = state / "initializing.json"
    data = json.dumps(
        dict(
            project=project,
            revision=revision,
            db=directory.stat().st_ino,
            home=(state / "home").stat().st_ino,
        )
    ).encode()
    if os.path.lexists(pending):
        private(pending, 0)
        require(pending.read_bytes() == data)
        if any(directory.iterdir()):
            private(directory / "PG_VERSION", DB)
            require((directory / "PG_VERSION").read_text().strip() == "17")
    else:
        require(not any(directory.iterdir()))
        put(pending, data, 0)
        for name in (pending, state):
            fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)


class ReaderCleanup(RuntimeError):
    def __init__(self, completed):
        self.completed = completed
        super().__init__("Falha ao conferir a parada do leitor")


@contextmanager
def reader(state, compose):
    """Use an ephemeral cluster from the exact bytes of the stopped PostgreSQL 17."""
    private(state / "origin", folder=True)
    private(state / "linked.json")
    private(state / "source-data", DB, folder=True)
    private(state / "source-client", folder=True)
    private(state / "source-socket", DB, folder=True)
    private(state / "home" / "FREEZE")
    require((state / "home" / "FREEZE").read_bytes() == b"maintenance\n")
    require(not os.path.samefile(state / "source-data", state / "db"))
    require(not any((state / "source-socket").iterdir()))
    placeholder = state / "source-client" / ".s.PGSQL.5432"
    stats = placeholder.lstat()
    require(stat.S_ISREG(stats.st_mode) and stats.st_nlink == 1 and stats.st_size == 0)
    point = state / "source-socket" / ".s.PGSQL.5432"
    cid = compose("run", "--no-deps", "--rm", "--detach", "-T", "reader", capture=True)
    require(re.fullmatch("[0-9a-f]{64}", cid))
    completed = False
    try:
        deadline = time.monotonic() + 300
        while time.monotonic() < deadline:
            require(
                call("container", "inspect", "--format", "{{.State.Running}}", cid, capture=True)
                == "true"
            )
            if os.path.lexists(point):
                info = point.lstat()
                require(stat.S_ISSOCK(info.st_mode) and info.st_uid == DB)
                try:
                    call(
                        "exec",
                        cid,
                        "pg_isready",
                        "--quiet",
                        "-U",
                        "postgres",
                        "-h",
                        "/socket",
                        capture=True,
                    )
                except subprocess.CalledProcessError:
                    pass
                else:
                    digest = call("exec", cid, "cat", "/tmp/checked.digest", capture=True)
                    require(re.fullmatch("[a-f0-9]{64}", digest))
                    yield digest
                    completed = True
                    return
            time.sleep(0.5)
        raise TimeoutError
    finally:
        try:
            call("container", "stop", "--timeout", "60", cid, capture=True)
        except (OSError, subprocess.SubprocessError):
            # --rm may already have reaped a reader that refused the backup.
            try:
                require(
                    cid
                    not in call("container", "ls", "--no-trunc", "-q", capture=True).splitlines()
                )
            except (OSError, ValueError, subprocess.SubprocessError):
                raise ReaderCleanup(completed) from None


def handle(state, rev, task, args):
    arguments(state, task, args)
    if task in EMERGENCY:
        rev = ""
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
    if task in EMERGENCY:
        local_control(project, task, args)
        if task == "stop-extra":
            expectation(state, args[0], False)
        return
    online = mode == "connected"
    if task in ("backup", "backup-once", "record-drill") or task == "freeze" and args:
        require(online)
        vault(state)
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
    if online:
        prefix.extend(["-f", "connected.yaml"])
    if json.loads((state / "web.json").read_bytes()).get("first_access") is not None:
        require(online)
        private(state / "model")
        private(state / "guide", APP, folder=True)
        prefix.extend(["-f", "guide.yaml"])
    watch = os.path.lexists(state / "watch-enabled")
    if watch:
        private(state / "watch-enabled", 0)
        require(online and (state / "watch-enabled").read_bytes() == b"observed\n")
        prefix.extend(["-f", "watch.yaml"])

    def compose(*params, capture=False):
        return call(*prefix, *params, environment=env, capture=capture)

    def run(service, *params):
        compose("run", "--rm", "--no-deps", "-T", service, *params)

    def database():
        compose("up", "-d", "--no-deps", "--wait", "--wait-timeout", "100", "postgres")

    plan = json.loads(compose("--profile", "*", "config", "--format", "json", capture=True))
    images = {k: v["image"] for k, v in plan["services"].items()}

    def active(ready=False):
        rows = running(project)
        if task == "cut-status":
            rows = [row for row in rows if row["name"] != "reader"]
        return compatible(rows, rev, expected, images, ready=ready, watch=watch), processes(rows)

    current, before = active(task in ("check", "worker", "alerts", "backup"))
    if task in ("init", "init-db", "database", "upgrade", "start", "prepare-once"):
        require(current <= {"postgres"})
    if task in ("init", "init-db"):
        initializing(state, project, rev)
        database()
        if task == "init":
            run("setup", "init", "--cluster", project)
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
        database()
        compose("up", "--wait", "--wait-timeout", "150", "-d", *CORE)
        active(True)
    elif task in ("worker", "alerts", "backup"):
        require(online and not args)
        for secret in {
            "alerts": ["alerts.json"],
            "backup": ["vault.json", "vault-pass"],
            "worker": ["authority.json", "model"],
        }[task]:
            private(state / secret)
        if task == "worker":
            require(not os.path.lexists(state / "home" / "DRAIN"))
        if task == "alerts":
            require((state / "watch-enabled").exists())
        require(task not in current)
        expectation(state, task, True)
        compose("up", "--no-deps", "--wait", "--wait-timeout", "150", "-d", task)
        require(task in active(True)[0])
    elif task == "test-alert":
        require(online and not args)
        private(state / "alerts.json")
        run("alerts", "alerts", "--config", "/run/tribel/alerts.json", "--test")
    elif task == "check":
        require(not args)
        for service in ["observe", "prepare", *OPTIONAL]:
            if service in current:
                compose(
                    "exec", "-T", service, "python", "-m", "rj_studio_ai.tribel.started", service
                )
        for service in ("web", "hooks"):
            compose("exec", "-T", service, "python", "-m", "rj_studio_ai.tribel", "probe", service)
        require((current, before) == active(True))
        report = coverage(state, current)
        print(json.dumps(report))
        require(not report["missing"])
    elif task == "prepare-once":
        private(state / "home" / "DRAIN")
        require((state / "home" / "DRAIN").read_bytes() == b"pausing\n")
        run("setup", "prepare", "--once")
    elif task == "upgrade":
        require(not args)
        run("setup", "upgrade")
    elif task == "freeze" and args:
        require(online and len(args) == 2 and args[0] == "--target")
        run("capture", task, *args)
    elif task in ("backup-once", "record-drill"):
        require(online)
        run("capture", "backup" if task == "backup-once" else task, *args)
    elif task == "cut-status":
        require(current == {"postgres"})
        run("operate", task, *args)
    elif task in ("import", "cut-request", "cut-apply"):
        require(current == {"postgres"})
        with reader(state, compose) as digest:
            compose(
                "run",
                "--rm",
                "--no-deps",
                "-T",
                "-e",
                "TRIBEL_SOURCE_DIGEST=" + digest,
                "migrate",
                task,
                "--origin",
                "/origin",
                "--source-socket",
                "/source",
                *args,
            )
    elif task in ("pending", "stage-effect", "apply-effect", "retire-drain"):
        require(online)
        if task == "retire-drain":
            require(current == {"postgres"})
            private(state / "home" / "DRAIN")
            require((state / "home" / "DRAIN").read_bytes() == b"pausing\n")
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


@contextmanager
def serialized(state, task, folder=Path("/run")):
    # A long upload may finish in parallel with a selective stop. Never
    # let two destructive commands or a start and stop race each other.
    key = "tribel-" + hashlib.sha256(str(state).encode()).hexdigest()
    with ExitStack() as stack:
        locks = []
        if task not in EMERGENCY:
            locks.append("operation")
        if task not in ("status", "backup-once", "record-drill"):
            locks.append("service")
        for name in locks:
            lock = stack.enter_context((folder / (key + "-" + name + ".lock")).open("ab"))
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def main(checksum, path, task, *args):
    os.umask(0o077)
    require(sys.platform == "linux" and os.geteuid() == 0 and os.getegid() == 0)
    state = Path(path)
    require(
        state.is_absolute() and state == state.resolve() and re.fullmatch(r"/[A-Za-z0-9_/-]+", path)
    )
    require(not state.is_relative_to(BASE) and not BASE.is_relative_to(state))
    revision = verify(checksum, emergency=task in EMERGENCY)
    with serialized(state, task):
        handle(state, revision, task, list(args))


if __name__ == "__main__":
    try:
        main(*sys.argv[1:])
    except ReaderCleanup as error:
        state = "Comando concluído." if error.completed else "Resultado incerto."
        sys.exit(
            state
            + " Parada do leitor não confirmada. Mantenha a barreira e confira status e cut-status."
        )
    except Exception as exc:
        if len(sys.argv) > 3 and sys.argv[3] == "cut-apply":
            sys.exit(
                "Resultado incerto. Mantenha a barreira e consulte cut-status antes de repetir."
            )
        sys.exit(
            "Operação V7 recusada (" + type(exc).__name__ + "). Confira pacote, tarefa e estado."
        )
