"""Linux services for a single V7 installation. Only a private socket faces the proxy."""

import fcntl
import hmac
import ipaddress
import logging
import os
import re
import secrets
import signal
import socket
import stat
import time
from contextlib import closing, contextmanager
from threading import Event

import httpx
import uvicorn
from fastapi import Request, Response
from pydantic import Field
from starlette.concurrency import run_in_threadpool

from rj_studio_ai.livia_pg.identity import Form

from . import (
    activation,
    archive,
    authority,
    dispatch,
    http,
    ingress,
    observe,
    provision,
    scheduler,
    started,
)
from .archive_data import check
from .settings import Settings
from .storage import directory, private

CLIENT = b"x-tribel-client"
CHALLENGE = "x-tribel-challenge"
ANSWER = "x-tribel-proof"
PROBE_HOST = "health.tribel.invalid"
PROBE_PATH = "/_internal/ready"
SLOTS = {"web": 8, "hooks": 6, "worker": 12}


class Hooks(Form):
    hook_origin: str = Field(max_length=255, pattern=r"^https://[a-z0-9][a-z0-9.-]*\.[a-z]{2,}$")


@contextmanager
def shutdown_event():
    stop = Event()

    def stop_service(*_):
        stop.set()

    before = {s: signal.signal(s, stop_service) for s in (signal.SIGINT, signal.SIGTERM)}
    try:
        yield stop
    finally:
        for sig, handler in before.items():
            signal.signal(sig, handler)


def check_database(store):
    with store.control(snapshot=True) as db:
        check(db.execute("SELECT 1 AS ok").fetchone()["ok"] == 1)


class FromSocket:
    """Use only the address replaced by the *private* proxy, never a browser's XFF."""

    def __init__(self, store, app, role):
        check(role in ("web", "hooks"))
        self.role = role
        self.store = store
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        request = Request(scope)

        def reply(status, extra=None):
            return Response(
                status_code=status, headers={"Cache-Control": "no-store", **(extra or {})}
            )(scope, receive, send)

        try:
            (peer,) = request.headers.getlist(CLIENT.decode())
            if "%" in peer:
                raise ValueError
            address = ipaddress.ip_address(peer)
            peer = str(getattr(address, "ipv4_mapped", None) or address)
        except ValueError:
            return await reply(403)
        if scope["path"] == PROBE_PATH:
            if (
                request.headers.getlist("host") != [PROBE_HOST]
                or request.method != "GET"
                or peer != "127.0.0.1"
            ):
                return await reply(403)
            nonce = request.headers.getlist(CHALLENGE)
            if len(nonce) != 1 or not re.fullmatch(r"[a-f0-9]{64}", nonce[0]):
                return await reply(403)
            try:
                await run_in_threadpool(check_database, self.store)
            except Exception:
                return await reply(503)
            signature = self.store.digest("edge-probe:" + self.role, nonce[0])
            return await reply(204, {ANSWER: signature})
        keep = [
            (key, val)
            for key, val in scope["headers"]
            if key.lower() not in (CLIENT, b"forwarded", b"x-real-ip")
            and not key.lower().startswith(b"x-forwarded-")
        ]
        return await self.app(
            dict(scope, client=(peer, 0), scheme="https", headers=keep), receive, send
        )


def point(folder, role):
    check(role in ("web", "hooks") and folder.is_absolute() and folder.resolve() == folder)
    directory(folder)
    path = folder / (role + ".sock")
    check(len(os.fsencode(path)) < 104)
    return path


def mine(path):
    info = path.lstat()
    check(stat.S_ISSOCK(info.st_mode) and info.st_uid == os.getuid() and info.st_nlink == 1)
    return info


@contextmanager
def listen(folder, role):
    path = point(folder, role)
    lock = folder / (role + ".lock")
    with os.fdopen(os.open(lock, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600), "r+b") as guard:
        fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if os.path.lexists(path):
            prior = mine(path)
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as test:
                test.settimeout(1)
                try:
                    test.connect(str(path))
                except ConnectionRefusedError:
                    check(os.path.samestat(prior, mine(path)))
                    path.unlink()
                else:
                    raise OSError("Serviço já iniciado.")
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
            sock.bind(str(path))
            path.chmod(0o600)
            bound = mine(path)
            try:
                sock.setblocking(False)
                sock.listen(128)
                yield sock
            finally:
                if os.path.lexists(path) and os.path.samestat(bound, mine(path)):
                    path.unlink()


def probe(store, folder, role):
    """Require a fresh response from this installation and this particular service."""
    store.verify("control")
    nonce = secrets.token_hex(32)
    path = point(folder, role)
    check(not mine(path).st_mode & 0o077)
    with httpx.Client(
        transport=httpx.HTTPTransport(uds=str(path)), trust_env=False, timeout=5
    ) as client:
        response = client.get(
            "http://" + PROBE_HOST + PROBE_PATH,
            headers={CLIENT.decode(): "127.0.0.1", CHALLENGE: nonce},
        )
        check(response.status_code == 204)
        check(
            hmac.compare_digest(
                response.headers.get(ANSWER, ""), store.digest("edge-probe:" + role, nonce)
            )
        )
    return {"ready": True}


def serve(store, role, config, folder):
    check_database(store)
    if role == "web":
        app = http.create_app(store, Settings.read(config))
    elif role == "hooks":
        app = ingress.create_hooks(store, Hooks.model_validate_json(private(config)))
    else:
        raise ValueError
    with listen(folder, role) as sock, store.reuse():
        service = uvicorn.Server(
            uvicorn.Config(
                FromSocket(store, app, role),
                proxy_headers=False,
                server_header=False,
                access_log=False,
                ws="none",
                loop="asyncio",
                http="h11",
                log_config=None,
                timeout_keep_alive=5,
                timeout_graceful_shutdown=45,
                limit_concurrency=64,
                h11_max_incomplete_event_size=16384,
            )
        )
        # No application log should contain URLs, request bodies or exception messages.
        logging.getLogger("uvicorn.error").disabled = True
        service.run(sockets=[sock])
        check(service.started)


def remote(store, path):
    return authority.Runtime(
        store.instance, authority.AuthoritySettings.model_validate_json(private(path))
    )


def work(store, *, authority_file, api_file, workers):
    check(not store.draining() and 1 <= workers <= store.slots - 2)
    key = private(api_file).decode("ascii").strip()
    check(16 <= len(key) <= 1024 and all("!" <= char <= "~" for char in key))
    with (
        shutdown_event() as stop,
        closing(remote(store, authority_file)) as target,
        store.reuse(),
        activation.Run(store, target) as running,
        scheduler.Scheduler(dispatch.Dispatcher(running, api_key=key), workers=workers) as pool,
        started.service("worker"),
    ):
        pool.loop(stop)


def prepare(store, stop, *, once=False):
    count = 0
    waiting = None
    while not stop.is_set():
        try:
            made = provision.provision_one(store)
        except provision.Busy:
            if once:
                raise
            now = time.monotonic()
            if waiting is None:
                waiting = now
            with store.control() as db:
                observe.heartbeat(
                    db,
                    "provisioner",
                    "degraded" if now - waiting >= 60 else "ok",
                    dict(completed=count, waiting=True),
                )
            stop.wait(1)
            continue
        waiting = None
        count += int(made)
        with store.control() as db:
            observe.heartbeat(db, "provisioner", "ok", dict(completed=count))
        if once:
            break
        if not made:
            stop.wait(3)
    return dict(completed=count)


@contextmanager
def single(folder):
    """One local scheduler for each private state directory."""
    check(folder.is_absolute() and folder.resolve() == folder)
    directory(folder)
    descriptor = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        check(os.path.samestat(os.fstat(descriptor), folder.lstat()))
        yield
    finally:
        os.close(descriptor)


def snapshots(store, vault, spool, interval, stop):
    check(vault.external and 60 <= interval <= 600)
    with single(spool), started.service("backup"):
        _periodic_capture(store, vault, spool, interval, stop)


def _periodic_capture(store, vault, spool, interval, stop):
    """Wait at most 30s for a local lock. Never immediately replay a started upload."""
    while not stop.is_set():
        start = time.monotonic()
        for turn in range(7):
            if stop.is_set():
                return
            try:
                archive.backup(store, vault, spool)
            except archive.Busy:
                if turn < 6:
                    stop.wait(5)
                    continue
                with store.control() as db:
                    observe.signal(db, "backup.busy")
            except Exception:
                # capture_and_save has marked the failure. If the control DB
                # itself is unavailable, the independent observer sees the gap.
                logging.getLogger("tribel").error("backup.failed")
            break
        stop.wait(max(15, interval - (time.monotonic() - start)))
