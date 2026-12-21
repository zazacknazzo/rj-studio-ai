"""Read a selected local chat without a running server or model call."""

import json
import sqlite3
import sys
from pathlib import Path

database = Path(__file__).resolve().parents[2] / "private" / "lab.sqlite"
db = sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)
db.row_factory = sqlite3.Row
prefix = sys.argv[1] if len(sys.argv) > 1 else ""
chats = [
    dict(c)
    for c in db.execute("select * from chats order by rowid desc")
    if c["id"].startswith(prefix)
]
if prefix and len(chats) == 1:
    turns = []
    for row in db.execute("select * from turns where chat=? order by rowid", (chats[0]["id"],)):
        t = dict(row)
        for key in ("metric", "trace"):
            t[key] = json.loads(t[key] or "{}")
        turns.append(t)
    chats[0]["turns"] = turns
print(json.dumps(chats, ensure_ascii=False, indent=2))
