"""Optional synthetic Acer benchmark. No live credentials, IP sockets or paid calls.

Run from a disposable Linux copy of the repository, outside the live runtime:
python scripts/benchmark_ycloud.py --output /tmp/ycloud-load.json
This harness deliberately uses the integration suite's fake API/model/witness.
It measures the real ASGI, sealed SQLite, batching and strict outbound pipeline;
it cannot measure the public tunnel, OpenAI or real WhatsApp delivery latency.
"""

import argparse
import json
import resource
import socket
import statistics
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from math import ceil
from pathlib import Path
from time import monotonic, process_time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fastapi.testclient import TestClient  # noqa: E402
from test_ycloud_live import OPERATOR, composition, event, post, process_ready  # noqa: E402

from rj_studio_ai.delivery import OutboundDeliveryRunner  # noqa: E402


def percentile(values, fraction):
    ordered = sorted(values)
    return round(ordered[min(len(ordered) - 1, ceil(len(ordered) * fraction) - 1)], 3)


def summary(values):
    return {
        "samples": len(values),
        "p50_ms": round(statistics.median(values), 3),
        "p95_ms": percentile(values, 0.95),
        "max_ms": round(max(values), 3),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--concurrency", type=int, choices=(2, 4), default=2)
    parser.add_argument("--history-messages", type=int, default=200)
    args = parser.parse_args()
    if not 0 <= args.history_messages <= 500:
        parser.error("history-messages must be between 0 and 500")

    original_socket = socket.socket

    def local_socket(family=socket.AF_INET, *positional, **kwargs):
        if family in (socket.AF_INET, socket.AF_INET6):
            raise AssertionError("synthetic benchmark forbids IP network I/O")
        return original_socket(family, *positional, **kwargs)

    socket.socket = local_socket
    started, cpu_started = monotonic(), process_time()
    participants = tuple(f"+15550002{i:03d}" for i in range(4))
    acknowledgements, errors, first_received = [], [], {}
    with tempfile.TemporaryDirectory(prefix="rj-ycloud-load-") as directory:
        settings, app, generator, api = composition(
            Path(directory), settings_changes={"ycloud_participants": participants}
        )
        try:
            client = TestClient(app)
            auth = {"Authorization": "Bearer " + OPERATOR}
            assert client.post("/ops/activate", headers=auth).status_code == 200
            bodies = (
                "Oii, tudo bem?",
                "Queria fazer uma progressiva",
                "Meu cabelo é longo",
                "Tenho luzes",
                "Quero diminuir o frizz",
            )

            # No TestClient lifespan: production workers are driven below, once
            # per durable batch, so no background worker or external I/O exists.
            def ingest(number):
                customer = participants[number]
                timings, failures = [], []
                first_received[customer] = monotonic()
                local_client = TestClient(app)
                for fragment, body in enumerate(bodies):
                    raw = event(identity=f"load-{number}-{fragment}", text={"body": body})
                    raw["whatsappInboundMessage"]["from"] = customer
                    for _ in range(2):
                        begin = monotonic()
                        response = post(local_client, raw)
                        timings.append((monotonic() - begin) * 1000)
                        if response.status_code != 204:
                            failures.append(response.status_code)
                return timings, failures

            ingress_started = monotonic()
            with ThreadPoolExecutor(max_workers=args.concurrency) as executor:
                for timings, failures in executor.map(ingest, range(4)):
                    acknowledgements.extend(timings)
                    errors.extend(failures)
            ingress_seconds = monotonic() - ingress_started
            print(json.dumps({"phase": "ingress", "ack": summary(acknowledgements)}), flush=True)
            runner = OutboundDeliveryRunner(app.state.store, app.state.sender, 1, provider="ycloud")
            acceptance_ms, delivery_states = [], []
            for _ in range(40):
                if process_ready(app) is None:
                    break
                accepted = runner.run_once()
                delivery_states.append(accepted.state.value if accepted else "not_submitted")
                if accepted is not None and accepted.state.value == "accepted":
                    acceptance_ms.append(
                        (monotonic() - first_received[accepted.recipient_address]) * 1000
                    )
            assert process_ready(app) is None
            with app.state.store._connect() as c:
                initial_rows = c.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
                inbound_rows = c.execute(
                    "SELECT COUNT(*) FROM messages WHERE direction='inbound'"
                ).fetchone()[0]
                memberships = c.execute("SELECT COUNT(*) FROM waha_message_batches").fetchone()[0]
            before_growth = app.state.store._database_path.stat().st_size
            assert not errors
            print(
                json.dumps(
                    {
                        "phase": "drained",
                        "inbound_rows": inbound_rows,
                        "memberships": memberships,
                        "calls": len(generator.contexts),
                        "acceptances": len(api.sent),
                    }
                ),
                flush=True,
            )

            # Preserve all integrity checks while growing an isolated paused DB.
            assert client.post("/ops/pause", headers=auth).status_code == 200
            history_timings = []
            for number in range(args.history_messages):
                raw = event(
                    identity=f"history-{number}", text={"body": "Mensagem histórica sintética."}
                )
                raw["whatsappInboundMessage"]["from"] = participants[number % 4]
                begin = monotonic()
                assert post(client, raw).status_code == 204
                history_timings.append((monotonic() - begin) * 1000)
            ready_timings = []
            for _ in range(10):
                begin = monotonic()
                assert client.get("/ready", headers=auth).status_code == 200
                ready_timings.append((monotonic() - begin) * 1000)
            with app.state.store._connect() as c:
                final_rows = c.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
            result = {
                "measured_at_utc": datetime.now(UTC).isoformat(),
                "kind": "isolated_synthetic_fake_model_provider_witness",
                "external_ip_sockets": "blocked",
                "live_state_modified": False,
                "paid_model_calls": 0,
                "real_messages_sent": 0,
                "conversations": 4,
                "fragments_per_conversation": 5,
                "ingress_concurrency": args.concurrency,
                "http_requests_including_replays": len(acknowledgements),
                "http_errors": errors,
                "acknowledgement": summary(acknowledgements),
                "ingress_phase_wall_seconds": round(ingress_seconds, 3),
                "inbound_to_mock_acceptance": summary(acceptance_ms),
                "generated_replies": len(generator.contexts),
                "mock_provider_acceptances": len(api.sent),
                "observed_delivery_states": delivery_states,
                "hypothetical_calls_without_grouping": 20,
                "model_call_reduction_percent": round(100 * (1 - len(generator.contexts) / 20), 1),
                "initial_message_rows": initial_rows,
                "initial_unique_inbound_rows": inbound_rows,
                "batch_memberships": memberships,
                "dedup_and_batch_invariant": inbound_rows == memberships == 20,
                "additional_history_messages": args.history_messages,
                "final_message_rows": final_rows,
                "paused_history_acknowledgement": summary(history_timings)
                if history_timings
                else None,
                "ready_after_history_growth": summary(ready_timings),
                "sqlite_bytes_before_growth": before_growth,
                "sqlite_bytes_after_growth": app.state.store._database_path.stat().st_size,
                "isolated_state_bytes": sum(
                    p.stat().st_size for p in settings.ycloud_state.rglob("*") if p.is_file()
                ),
                "process_peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                "process_cpu_seconds": round(process_time() - cpu_started, 3),
                "wall_seconds": round(monotonic() - started, 3),
                "limits": [
                    "Debounce clock advanced explicitly; no real-time debounce SLA measured.",
                    "Mock acceptance is not delivery; Internet/model latency is unmeasured.",
                    "Injected generation is free; financial reservations have separate tests.",
                    "Host CPU competition and long-term growth are not isolated by this sample.",
                ],
            }
        finally:
            app.state.journal.close()
            app.state.lease.close()
            socket.socket = original_socket
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
