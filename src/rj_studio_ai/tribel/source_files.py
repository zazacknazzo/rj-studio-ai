"""Read-only continuity check on the stopped V2 host, also shipped as witness.py.

Stdlib only. An independent operator must check custody and transport before
signing. This program neither opens the database nor changes a service.
"""

import fcntl
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import time
from pathlib import Path

DOCKER = ("docker", "--host", "unix:///var/run/docker.sock", "container")
ENV = {"PATH": "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin", "HOME": "/root"}


def require(ok):
    if not ok:
        raise ValueError


def put(h, data):
    raw = json.dumps(data, ensure_ascii=True, separators=(",", ":"), sort_keys=True).encode("ascii")
    h.update(len(raw).to_bytes(8, "big"))
    h.update(raw)


def identity(st):
    return (
        st.st_dev,
        st.st_ino,
        st.st_ctime_ns,
        st.st_mtime_ns,
        st.st_size,
        st.st_mode,
        st.st_uid,
        st.st_gid,
    )


def record(digest, path, label, *, stability=None, tree=None):
    before = path.lstat()
    tag = identity(before)
    if stability is not None:
        put(stability, [label, tag])
    if stat.S_ISDIR(before.st_mode):
        put(digest, ["directory", label])
        if tree is not None:
            tree[os.fsencode(label)] = None
        for item in sorted(path.iterdir()):
            record(digest, item, label + "/" + item.name, stability=stability, tree=tree)
    else:
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1)
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
            require(identity(os.fstat(stream.fileno())) == tag)
            value = hashlib.file_digest(stream, "sha256").hexdigest()
            put(digest, ["file", label, value])
            if tree is not None:
                tree[os.fsencode(label)] = value.encode("ascii")
            require(identity(os.fstat(stream.fileno())) == tag)
    require(identity(path.lstat()) == tag)


def cold_digest(db, *, stability=None):
    """Portable tree format shared with the networkless Linux reader, including empty dirs."""
    require(db.resolve() == db and db.is_dir())
    for name in (
        "postmaster.pid",
        "backup_manifest",
        "backup_label",
        "recovery.signal",
        "standby.signal",
        "tribel.sha256",
        "reader.hba",
    ):
        require(not os.path.lexists(db / name))
    require(stat.S_ISDIR((db / "pg_tblspc").lstat().st_mode))
    require(not any((db / "pg_tblspc").iterdir()))
    tree = {}
    record(hashlib.sha256(), db, ".", stability=stability, tree=tree)
    digest = hashlib.sha256()
    for path in sorted(tree):
        if tree[path] is None:
            digest.update(path + b"\0")
    digest.update(b"\0")
    for path in sorted(tree):
        if tree[path] is not None:
            digest.update(tree[path] + b"  " + path + b"\0")
    return digest.hexdigest()


def delivery(image, config):
    require(re.fullmatch("[a-f0-9]{64}", image))
    h = hashlib.sha256()
    put(h, ["Tribel V7 / cold delivery", image, hashlib.sha256(config).hexdigest()])
    return h.hexdigest()


def package(access, profile, channels, installation, *, stability=None, physical=None):
    h = hashlib.sha256()
    put(h, ["Tribel V7 / sealed V2 files", installation, physical])
    for name, folder in zip(
        ("access", "profile", "channels"), (access, profile, channels), strict=True
    ):
        require(folder.is_absolute() and folder.resolve() == folder and folder.is_dir())
        record(h, folder, name, stability=stability)
    return h.hexdigest()


def query(*args):
    return subprocess.run(
        [*DOCKER, *args],
        env=ENV,
        capture_output=True,
        check=True,
        stdin=subprocess.DEVNULL,
        timeout=30,
        text=True,
    ).stdout.splitlines()


def containers(root, project, revision):
    ids = sorted(
        query(
            "ls",
            "--all",
            "--quiet",
            "--no-trunc",
            "--filter",
            "label=com.docker.compose.project=" + project,
        )
    )
    require(ids and len(ids) <= 32 and all(re.fullmatch("[a-f0-9]{64}", i) for i in ids))
    # Select only identity, shutdown state, revision and expected mounts.
    template = (
        '{{.Id}}|{{index .Config.Labels "com.docker.compose.service"}}|'
        "{{.State.Status}}|{{.State.ExitCode}}|{{.State.FinishedAt}}|"
        "{{.HostConfig.RestartPolicy.Name}}|{{.Image}}|"
        '{{index .Config.Labels "org.opencontainers.image.revision"}}|'
        '{{range .Mounts}}{{if eq .Destination "/var/lib/postgresql/data"}}'
        "{{.Source}}{{end}}{{end}}|"
        '{{range .Mounts}}{{if eq .Destination "/app/.local/linked"}}{{.Source}}{{end}}{{end}}|'
        '{{range .Mounts}}{{if eq .Destination "/run/secrets/agenda.json"}}'
        "{{.Source}}{{end}}{{end}}"
    )
    rows = sorted(query("inspect", "--format", template, *ids))
    require(len(rows) == len(ids))
    services = []
    for i, line in zip(ids, rows, strict=True):
        cid, name, status, code, finished, restart, image, tag, db, linked, config = line.split("|")
        require(cid == i and name in ("edge", "agenda", "postgres", "provision"))
        require(status == "exited" and restart in ("no", "unless-stopped", ""))
        require(finished and image.startswith("sha256:"))
        if name == "postgres":
            require(code == "0" and db == str(root / "db"))
        if name == "agenda":
            require(
                tag == revision
                and linked == str(root / "linked")
                and config == str(root / "agenda.json")
            )
        services.append(name)
    require(services.count("postgres") == services.count("agenda") == 1)
    return rows


def private(path):
    st = path.lstat()
    require(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and not st.st_mode & 0o077)
    require(0 < st.st_size <= 65536)
    return path.read_bytes()


def stopped(root, project):
    require(re.fullmatch(r"/[A-Za-z0-9_/-]+", str(root)) and root.resolve() == root)
    require(root.is_dir() and not root.stat().st_mode & 0o077)
    require(not os.path.lexists(root / "RESTORED") and not os.path.lexists(root / "online"))
    revision = private(root / "REVISION").decode("ascii").strip()
    require(re.fullmatch("[a-f0-9]{40}", revision))
    db, linked = root / "db", root / "linked"
    require(linked.resolve() == linked and db.resolve() == db)
    require(not os.path.lexists(db / "postmaster.pid"))
    require(
        stat.S_ISREG((db / "PG_VERSION").lstat().st_mode)
        and (db / "PG_VERSION").stat().st_size < 16
    )
    require((db / "PG_VERSION").read_bytes().strip() == b"17")
    require(stat.S_ISDIR((db / "global").lstat().st_mode))
    require(stat.S_ISREG((db / "global" / "pg_control").lstat().st_mode))
    require(stat.S_ISDIR((linked / "access").lstat().st_mode))
    require(stat.S_ISREG((linked / "access" / "FREEZE").lstat().st_mode))
    return revision, containers(root, project, revision)


def capture(root, project):
    revision, before = stopped(root, project)
    image = cold_digest(root / "db")
    require((revision, before) == stopped(root, project))
    return image


def fingerprint(root, project, req):
    revision, before = stopped(root, project)
    linked = root / "linked"
    stability = hashlib.sha256()
    put(
        stability,
        ["Tribel V7 / stopped V2", req["installation"], str(root), project, revision, before],
    )
    live = hashlib.sha256()
    for name in ("agenda.json", "REVISION"):
        record(live, root / name, name, stability=stability)
    config = private(root / "agenda.json")
    image = cold_digest(root / "db", stability=stability)
    files = package(
        linked / "access",
        linked / "profile",
        linked / "channels",
        req["installation"],
        stability=stability,
        physical=delivery(image, config),
    )
    require(files == req["files"])
    require(config == private(root / "agenda.json"))
    require((revision, before) == stopped(root, project))
    put(stability, [files, live.hexdigest()])
    return revision, stability.hexdigest()


def evidence(root, project, req):
    require(re.fullmatch("[a-z][a-z0-9_-]{0,63}", project))
    require(req["operation"] in ("preview", "released"))
    for name, n in (
        ("installation", 64),
        ("tenant", 32),
        ("ticket", 64),
        ("command", 32),
        ("files", 64),
    ):
        require(re.fullmatch(f"[a-f0-9]{{{n}}}", req[name]))
    require(type(req["issued"]) is int and 0 <= int(time.time()) - req["issued"] <= 600)
    revision, anchor = fingerprint(root, project, req)
    check_at = int(time.time())
    require(0 <= check_at - req["issued"] <= 600)
    if req["operation"] == "released":
        seal = hashlib.sha256(json.dumps([revision, anchor], separators=(",", ":")).encode())
        require(seal.hexdigest() == req["baseline"])
    return dict(
        command=req["command"],
        revision=revision,
        anchor=anchor,
        files=req["files"],
        ticket=req["ticket"],
        observed=check_at,
    )


def run(state, project, request, output):
    require(
        sys.platform == "linux"
        and os.geteuid() == 0
        and re.fullmatch("[a-z][a-z0-9_-]{0,63}", project)
    )
    root = Path(state)
    source, dest = Path(request), Path(output)
    for path in (dest,) if request == "--cold" else (source, dest):
        require(path.is_absolute() and path.resolve() == path and not path.is_relative_to(root))
    require(root.lstat().st_uid == 0 and dest.parent.lstat().st_uid == 0)
    require(not dest.parent.lstat().st_mode & 0o077)
    require(not os.path.lexists(dest))
    lock = Path("/run/lock") / ("livia-" + project + ".lock")
    with os.fdopen(os.open(lock, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as stream:
        st = os.fstat(stream.fileno())
        require(stat.S_ISREG(st.st_mode) and st.st_uid == 0 and st.st_nlink == 1)
        fcntl.flock(stream, fcntl.LOCK_SH | fcntl.LOCK_NB)
        if request == "--cold":
            result = capture(root, project) + "\n"
        else:
            report = evidence(root, project, json.loads(private(source)))
            result = json.dumps(report, sort_keys=True)
        require(os.path.samestat(st, lock.lstat()))
        with dest.open("x") as out:
            out.write(result)
            out.flush()
            os.fsync(out.fileno())


if __name__ == "__main__":
    os.umask(0o077)
    try:
        run(*sys.argv[1:])
    except Exception as error:
        sys.exit("Conferência da origem recusada (" + type(error).__name__ + "). Preserve a pausa.")
