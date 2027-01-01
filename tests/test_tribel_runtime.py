"""Start the packaged entry point with private sockets and disposable PostgreSQL only."""

import json
import secrets
import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx
import pytest

pytest.importorskip("psycopg")
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from tribel_lab import ADMIN, CLIENT, WEB, isolated, platform, platform_fixture, request_company  # noqa: F401

from rj_studio_ai.tribel import command, maintenance, provision, runtime
from rj_studio_ai.tribel.archive_data import durable
from rj_studio_ai.tribel.storage import Storage, private

pytestmark = isolated


def cmd(*args):
    return [sys.executable, "-m", "rj_studio_ai.tribel", *map(str, args)]


def invoke(*args, status=0):
    result = subprocess.run(cmd(*args), capture_output=True, timeout=30, check=False)
    assert result.returncode == status and b"Traceback" not in result.stderr
    return json.loads(result.stderr if status else result.stdout)


def test_runtime_and_cold_commands_are_mutually_exclusive(tmp_path, monkeypatch):
    def create(path, slots):
        assert invoke("--root", path, "init")["initialized"]
        return Storage(path, slots)

    monkeypatch.setattr(provision, "bootstrap", create)
    with platform(tmp_path) as s:
        args = ("--root", s.root)
        assert invoke(*args, "init", status=1)["task"] == "init"
        tenant, _ = request_company(s)
        assert invoke(*args, "prepare", "--once") == {"completed": 1}
        with s.company(tenant) as db:
            assert db.execute("SELECT count(*) FROM agenda_control").fetchone() == (1,)
        result = tmp_path / "identity.json"
        assert invoke(*args, "identity", "--out", result) == {"saved": True}
        assert json.loads(private(result)) == {"installation": s.instance}
        assert invoke(*args, "identity", "--out", result, status=1)["error"] == "FileExistsError"
        with s.serving():
            assert invoke(*args, "freeze", status=1)["error"] == "BlockingIOError"
        assert not invoke(*args, "drain")["paused"]
        assert invoke(*args, "freeze")["schema"] == invoke("schema")["schema"]
        assert invoke(*args, "prepare", "--once", status=1)["task"] == "prepare"
        assert not invoke(*args, "thaw")["frozen"]


def test_private_socket_trusts_only_the_canonical_overwrite():
    target = FastAPI()

    @target.get("/")
    def inspect(req: Request):
        return [
            req.client.host,
            req.url.scheme,
            req.headers.get("x-forwarded-for"),
            req.headers.get("forwarded"),
        ]

    with TestClient(runtime.FromSocket(None, target, "web")) as client:
        peer = "X-Tribel-Client"
        for candidate in ("bad", "198.51.100.8,10.0.0.1", "fe80::1%en0"):
            assert client.get("/", headers={peer: candidate}).status_code == 403
        assert (
            client.get("/", headers=[(peer, "127.0.0.1"), (peer, "127.0.0.2")]).status_code == 403
        )
        assert client.get("/", headers={"X-Forwarded-For": "192.0.2.1"}).status_code == 403
        for raw, canonical in (("2001:0db8::04", "2001:db8::4"), ("::ffff:192.0.2.1", "192.0.2.1")):
            r = client.get(
                "/",
                headers={
                    peer: raw,
                    "X-Forwarded-For": "198.51.100.2",
                    "Forwarded": "for=127.0.0.1",
                },
            )
            assert r.json() == [canonical, "https", None, None]


@contextmanager
def launched(store, role, config):
    with TemporaryDirectory(dir="/tmp") as work:
        folder = Path(work).resolve()
        path = runtime.point(folder, role)
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as abandoned:
            abandoned.bind(str(path))
        args = ("--root", store.root, role, "--config", config, "--sockets", folder)
        with subprocess.Popen(
            cmd(*args), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE
        ) as server:
            try:
                end = time.monotonic() + 20
                while time.monotonic() < end:
                    if server.poll() is not None:
                        pytest.fail("Serviço interrompido na inicialização")
                    try:
                        if runtime.probe(store, folder, role) == {"ready": True}:
                            break
                    except (httpx.HTTPError, ValueError, OSError):
                        time.sleep(0.1)
                else:
                    pytest.fail("Estado de pronto ausente")
                assert not path.stat().st_mode & 0o077
                assert invoke("--root", store.root, "probe", role, "--sockets", folder) == {
                    "ready": True
                }

                # TLS ends at the proxy. Host and Origin are kept on the socket.
                def terminate_tls(request):
                    request.url = request.url.copy_with(scheme="http")

                with httpx.Client(
                    transport=httpx.HTTPTransport(uds=str(path)),
                    trust_env=False,
                    timeout=5,
                    event_hooks={"request": [terminate_tls]},
                ) as client:
                    client.sockets = folder
                    yield client
            finally:
                if server.poll() is None:
                    server.terminate()
                try:
                    out, err = server.communicate(timeout=10)
                except subprocess.TimeoutExpired:
                    server.kill()
                    server.wait(timeout=3)
                    raise
                assert b"Traceback" not in err
                assert (
                    b"canary" not in out + err
                    and b"900002" not in out + err
                    and b"/api/" not in out + err
                )


@pytest.mark.parametrize("role", ["web", "hooks"])
def test_linux_entry_can_serve_a_real_private_socket_and_recovers_after_a_stale_one(
    store, tmp_path, role
):
    config = tmp_path / (role + ".json")
    hooks = "https://hooks.tribel.test"
    data = dict(hook_origin=hooks)
    if role == "web":
        data.update(
            dict(
                origin=WEB,
                admin=ADMIN,
                admin_key=secrets.token_urlsafe(32),
                google_client_id=CLIENT,
            )
        )
    durable(config, json.dumps(data).encode())
    with launched(store, role, config) as client:
        with pytest.raises(BlockingIOError):
            maintenance.freeze(store)
        origin = WEB if role == "web" else hooks
        assert client.get(origin + "/").status_code == 403
        client.headers["X-Tribel-Client"] = "192.0.2.1"
        assert client.get(origin + runtime.PROBE_PATH).status_code == 403
        assert client.get(origin + "/canary").status_code == 404
        if role == "web":
            assert client.get(WEB + "/api/ready").json() == {"ready": True}
            assert client.get(WEB + "/api/login").json() == {"google": True, "email": False}
            assert client.get(hooks + "/api/ready").status_code == 403
            assert "Lívia" in client.get(WEB + "/").text
            assert (
                client.post(
                    WEB + "/v7/whatsapp/" + "9" * 64, json={}, headers={"Origin": WEB}
                ).status_code
                == 404
            )
            assert (
                client.post(
                    WEB + "/api/login/email",
                    json={"email": "canary@studio.test"},
                    headers={"Origin": WEB},
                ).status_code
                == 503
            )
        else:
            assert client.get(hooks + "/api/login").status_code == 404
            assert (
                client.post(
                    hooks + "/v7/whatsapp/" + "9" * 64,
                    json={"phone": "900002"},
                    headers={"YCloud-Signature": "canary"},
                ).status_code
                == 403
            )
    assert maintenance.freeze(store)["frozen"]
    assert not maintenance.thaw(store)["frozen"]


def test_private_configuration_is_never_reflected_on_mistake(store, tmp_path, monkeypatch):
    path = tmp_path / "bad"
    secret = secrets.token_hex(16)
    durable(path, json.dumps({"admin_key": secret}).encode())
    args = ("--root", store.root, "web", "--config", path)
    assert invoke(*args, status=1) == {"task": "web", "error": "ValidationError"}
    path.chmod(0o644)
    assert invoke(*args, status=1) == {"task": "web", "error": "PermissionError"}
    failed = subprocess.run(
        cmd("worker", "--api", secret), capture_output=True, timeout=12, check=False
    )
    assert failed.returncode == 2 and secret.encode() not in failed.stderr + failed.stdout
    monkeypatch.setenv("TRIBEL_PACKAGED", "1")
    with pytest.raises(ValueError):
        command.execute(command.parser().parse_args([str(x) for x in args]))
    with TemporaryDirectory(dir="/tmp") as work:
        folder = Path(work).resolve()
        point = runtime.point(folder, "web")
        point.symlink_to(path)
        with pytest.raises(ValueError), runtime.listen(folder, "web"):
            pass
        assert point.is_symlink() and secret in path.read_text()


class Cycle:
    """No wall-clock minute in tests. Stop at the end of one scheduled interval."""

    def __init__(self, after=None):
        self.done = False
        self.waits = []
        self.after = after

    def is_set(self):
        return self.done

    def wait(self, delay):
        self.waits.append(delay)
        if delay >= 10:
            self.done = True
        elif self.after:
            self.after()
        return self.done


def test_periodic_preparation_survives_a_slow_capture_and_keeps_the_signup(
    store, tmp_path, monkeypatch
):
    from concurrent.futures import ThreadPoolExecutor
    from tempfile import TemporaryDirectory
    from threading import Event

    from rj_studio_ai.tribel import archive, archive_data

    key, _ = request_company(store)
    waiting, release, resumed = Event(), Event(), Event()
    original = archive_data.capture

    def slow(db, subject, folder):
        waiting.set()
        assert release.wait(15)
        return original(db, subject, folder)

    monkeypatch.setattr(archive_data, "capture", slow)

    def handover():
        release.set()
        task.result(10)
        resumed.set()
        stop.done = len(stop.waits) > 1

    stop = Cycle(handover)
    with TemporaryDirectory(dir=tmp_path) as temp, ThreadPoolExecutor(1) as pool:
        task = pool.submit(archive.snapshot, store, Path(temp))
        try:
            assert waiting.wait(10)
            with pytest.raises(BlockingIOError):
                runtime.prepare(store, stop, once=True)
            assert runtime.prepare(store, stop) == dict(completed=1)
            assert resumed.is_set()
        finally:
            release.set()
    with store.control() as db:
        assert db.execute(
            "SELECT state,failures FROM tenants WHERE id=%s", (key,)
        ).fetchone() == dict(state="trial", failures=0)
        assert (
            db.execute(
                "SELECT count(*) AS n FROM admin_events WHERE event='provision.completed'"
            ).fetchone()["n"]
            == 1
        )


def test_timer_retries_only_unstarted_contention_and_never_repeats_uncertain_upload(
    store, tmp_path, monkeypatch
):
    from contextlib import ExitStack
    from types import SimpleNamespace

    from rj_studio_ai.tribel import archive

    attempts = []

    def save(folder, tag):
        assert (folder / "index.json").exists()
        attempts.append(tag)
        raise BlockingIOError("Simulação após a tentativa de upload")

    spool = tmp_path / "spool"
    spool.mkdir(mode=0o700)
    vault = SimpleNamespace(external=True, separate=lambda *_: None, save=save)
    with runtime.single(spool), pytest.raises(BlockingIOError):
        runtime.snapshots(store, vault, spool, 60, Cycle())
    with ExitStack() as lease:
        lease.enter_context(provision.operator(store.root))
        stop = Cycle(lease.close)
        runtime.snapshots(store, vault, spool, 60, stop)
    assert len(attempts) == 1 and len(stop.waits) == 2
    with store.control() as db:
        assert db.execute("SELECT code FROM incidents WHERE resolved_at IS NULL").fetchall() == [
            dict(code="backup.failed")
        ]
    with provision.operator(store.root):
        stop = Cycle()
        runtime.snapshots(store, vault, spool, 60, stop)
        assert len(stop.waits) == 7 and len(attempts) == 1
    with store.control() as db:
        assert {
            x["code"] for x in db.execute("SELECT code FROM incidents WHERE resolved_at IS NULL")
        } == {"backup.failed", "backup.busy"}

    def success(*_):
        attempts.append("next")
        return dict(snapshot="1" * 64, bytes=1, added_bytes=1)

    vault.save = success
    monkeypatch.setattr(archive, "repository_id", lambda *_: "2" * 64)
    runtime.snapshots(store, vault, spool, 60, Cycle())
    assert len(attempts) == 2 and attempts[-1] == "next"
    with store.control() as db:
        assert not db.execute("SELECT 1 FROM incidents WHERE resolved_at IS NULL").fetchone()
    assert not any(spool.iterdir())


def test_service_initialization_is_bound_to_one_live_process(tmp_path, monkeypatch):
    from rj_studio_ai.tribel import started

    monkeypatch.setattr(started, "ROOT", tmp_path)
    monkeypatch.setenv("TRIBEL_PACKAGED", "1")
    with pytest.raises(FileNotFoundError):
        started.initialized("worker")
    for name in started.SERVICES:
        with started.service(name):
            assert started.initialized(name)
            with pytest.raises(BlockingIOError), started.service(name):
                pytest.fail("duplicate process")
        assert not started.initialized(name)
    (tmp_path / "tribel-started-extra").touch()
    with pytest.raises(ValueError):
        started.initialized("extra")
    command = """import sys,time
from pathlib import Path
from rj_studio_ai.tribel import started
started.ROOT=Path(sys.argv[1])
with started.service('backup'):
    print('ready',flush=True)
    time.sleep(20)
"""
    with subprocess.Popen(
        [sys.executable, "-c", command, str(tmp_path)], stdout=subprocess.PIPE, text=True
    ) as child:
        try:
            assert child.stdout.readline() == "ready\n"
            assert started.initialized("backup") and not started.initialized("worker")
        finally:
            child.kill()
            child.wait(5)
    assert not started.initialized("backup")
