"""Disposable S3 HTTP workload. Never reuse an operator process or a persistent database."""

import json
import math
import multiprocessing
import resource
import socket
import sqlite3
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime
from pathlib import Path
from threading import Thread

import httpx
import uvicorn

from rj_studio_ai.livia_local.companies import ORIGIN, create_companies

CONTACTS = 6
WAVES = 3


def sample():
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return (
        time.perf_counter(),
        time.process_time(),
        peak / (1024**2 if sys.platform == "darwin" else 1024),
    )


def server(root, pipe):
    with socket.socket() as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("127.0.0.1", 4184))
        app = create_companies(root)
        runner = uvicorn.Server(
            uvicorn.Config(app, proxy_headers=False, log_level="error", access_log=False)
        )
        thread = Thread(target=runner.run, kwargs={"sockets": [sock]})
        thread.start()
        try:
            while not runner.started:
                if not thread.is_alive():
                    raise RuntimeError("boot failed")
                time.sleep(0.05)
            pipe.send(app.state.accounts.tickets)
            while pipe.recv() == "sample":
                pipe.send(sample())
        finally:
            runner.should_exit = True
            thread.join()


def distribution(times):
    return {
        f"p{p}": round(sorted(times)[math.ceil(len(times) * p / 100) - 1] * 1000, 1)
        for p in (50, 95, 100)
    }


def measure(root, pipe):
    tickets = pipe.recv()

    def resources():
        pipe.send("sample")
        return pipe.recv()

    def usage(before, after):
        wall = after[0] - before[0]
        return dict(
            seconds=round(wall, 3),
            cpu_pct_one_core=round((after[1] - before[1]) * 100 / wall, 2),
            peak_rss_mib=round(after[2], 2),
        )

    startup = resources()
    time.sleep(5)
    idle = resources()
    posts = []
    reads = []
    errors = []

    def customer(key):
        with httpx.Client(
            base_url=ORIGIN,
            trust_env=False,
            timeout=12,
            headers={"Authorization": "Bearer " + tickets[key + "-operator"], "Origin": ORIGIN},
        ) as client:

            def call(command=None):
                start = time.perf_counter()
                r = (
                    client.post("/api/action", json=command)
                    if command
                    else client.get("/api/state")
                )
                (posts if command else reads).append(time.perf_counter() - start)
                if r.status_code != 200:
                    errors.append(r.status_code)
                    raise RuntimeError(r.status_code)
                return r.json()

            state = call()
            for wave in range(WAVES):
                for index in range(CONTACTS):
                    state = call(
                        dict(
                            action="customer",
                            admission=state["admission"],
                            operation=f"{wave * CONTACTS + index:032x}",
                            text=f"amostra-{key}-{index} Qual o horário?",
                            id=state["chats"][index]["id"] if wave else None,
                        )
                    )
                deadline = time.monotonic() + 45
                while any(len(chat["messages"]) < 2 * (wave + 1) for chat in state["chats"]):
                    if time.monotonic() > deadline:
                        raise RuntimeError("queue timeout")
                    time.sleep(0.25)
                    state = call()
                for chat in state["chats"]:
                    assert len(chat["messages"]) == 2 * (wave + 1)
                    assert chat["messages"][-1]["text"].endswith("17h." if key == "B" else "18h.")

    with ThreadPoolExecutor(3) as pool:
        list(pool.map(customer, "ABC"))
    end = resources()
    latencies = []
    companies = {}
    for key in "ABC":
        with closing(sqlite3.connect(root / key / "synthetic.sqlite")) as db:
            rows = db.execute(
                "SELECT i.created_at,d.accepted_at,d.attempt_count,d.provider_channel_id "
                "FROM outbound_deliveries d JOIN messages m ON m.id=d.outbound_message_id "
                "JOIN messages i ON i.id=m.in_reply_to_message_id WHERE d.state='accepted'"
            ).fetchall()
            assert len(rows) == CONTACTS * WAVES
            times = []
            for start, finish, count, channel in rows:
                assert count == 1 and channel == "simulation-" + key
                times.append(
                    (datetime.fromisoformat(finish) - datetime.fromisoformat(start)).total_seconds()
                )
            companies[key] = distribution(times)
            latencies.extend(times)
    print(
        json.dumps(
            dict(
                contacts_per_company=CONTACTS,
                waves=WAVES,
                concurrent_clients=3,
                accepted=len(latencies),
                errors=errors,
                gets=len(reads),
                posts=len(posts),
                accepted_per_second=round(len(latencies) / (end[0] - idle[0]), 3),
                idle=usage(startup, idle),
                load=usage(idle, end),
                get_ms=distribution(reads),
                post_ms=distribution(posts),
                inbound_to_capture_ms=distribution(latencies),
                company_ms=companies,
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        parent, child = multiprocessing.Pipe()
        process = multiprocessing.Process(target=server, args=(root, child))
        process.start()
        child.close()
        try:
            measure(root, parent)
        finally:
            if process.is_alive():
                parent.send("stop")
            parent.close()
            process.join(10)
            if process.is_alive():
                process.terminate()
                process.join()
