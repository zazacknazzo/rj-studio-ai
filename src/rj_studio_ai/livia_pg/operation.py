"""Only company members receive real messages. Never serialize provider diagnostics wholesale."""

from contextlib import asynccontextmanager
from threading import Thread

import uvicorn

from .gateway import create_gateway


@asynccontextmanager
async def serve_gateway(folder, pumps):
    if folder is None:
        yield
        return
    gateway = create_gateway(folder, {k: p.store for k, p in pumps.items()})
    for key, status in gateway.state.channel_status.items():
        pumps[key].store.gateway_status = status
    async with gateway.router.lifespan_context(gateway):
        server = uvicorn.Server(
            uvicorn.Config(
                gateway,
                host="0.0.0.0",
                port=4186,
                access_log=False,
                proxy_headers=False,
                lifespan="off",
            )
        )
        thread = Thread(target=server.run, daemon=True)
        thread.start()
        try:
            yield
        finally:
            server.should_exit = True
            thread.join()


def overview(channel):
    state = channel.state
    report = state.local_status()
    with state.store._connect() as db:
        rows = db.execute(
            "SELECT m.direction,m.body,m.created_at,d.state FROM messages m "
            "JOIN conversations c ON c.id=m.conversation_id "
            "LEFT JOIN outbound_deliveries d ON d.outbound_message_id=m.id "
            "WHERE c.provider='ycloud' AND c.customer_address=? ORDER BY m.id DESC LIMIT 50",
            (state.store.settings.ycloud_participants[0],),
        ).fetchall()
    return dict(
        revision=report["control_revision"],
        paused=report["paused"],
        active=report["egress"],
        uncertain=report["uncertain_deliveries"],
        pending=report["human_conversations"],
        messages=list(reversed(rows)),
    )
