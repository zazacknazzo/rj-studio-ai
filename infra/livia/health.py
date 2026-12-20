"""Local liveness probe. No model, witness or provider requests."""

import os
import socket
from urllib.request import ProxyHandler, build_opener

from rj_studio_ai.livia_pg.cluster import owner

with owner() as db:
    db.execute("SELECT 1")
with build_opener(ProxyHandler({})).open("http://127.0.0.1:4185/", timeout=3) as response:
    if response.status != 200:
        raise SystemExit(1)
if os.getenv("LIVIA_GATEWAY") == "restricted":
    with socket.create_connection(("127.0.0.1", 4186), timeout=2):
        pass
