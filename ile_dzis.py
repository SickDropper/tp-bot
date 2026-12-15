# -*- coding: utf-8 -*-
"""Licznik dzisiejszych opinii z rozbiciem na etapy. Tylko czyta."""
import json
from datetime import datetime, timezone

import config
import db
from sheets_log import SheetLog

c = db.conn()
dzis = datetime.now().strftime("%Y-%m-%d")
utc_start = datetime.now(timezone.utc).replace(
    hour=0, minute=0, second=0, microsecond=0).isoformat()

print("dzis (lokalnie):", dzis)

print("\n1. opinie wyslane (tabela posts, doba UTC):")
for r in c.execute("SELECT state, COUNT(*) n FROM posts WHERE at>=? GROUP BY state",
                   (utc_start,)):
    print("   ", r["state"], r["n"])
print("   razem:", c.execute("SELECT COUNT(*) n FROM posts WHERE at>=?",
                             (utc_start,)).fetchone()["n"])
print("   licznik MAX_PER_DAY:", db.posted_today(), "/", config.MAX_PER_DAY)

print("\n2. kolejka outbox dzisiaj (lokalnie) wg statusu zadania:")
for r in c.execute("SELECT status, COUNT(*) n FROM outbox WHERE created_at=?"
                   " GROUP BY status", (dzis,)):
    print("   ", r["status"], r["n"])

print("\n3. wynik zadania w payloadzie:")
w = {}
for r in c.execute("SELECT payload FROM outbox WHERE created_at=?", (dzis,)):
    try:
        s = json.loads(r["payload"]).get("status", "?")
    except Exception:
        s = "?"
    w[s] = w.get(s, 0) + 1
for k, v in sorted(w.items()):
    print("   ", k, v)

print("\n4. potwierdzone linkiem dzisiaj:")
print("   ", c.execute("SELECT COUNT(*) n FROM verify_queue"
                       " WHERE state='done' AND created_at>=?",
                       (utc_start,)).fetchone()["n"])

print("\n5. wiersze z dzisiejsza data w arkuszu:")
try:
    log = SheetLog()
    vals = log.ws.get_all_values()
    print("   ", sum(1 for v in vals if v and v[0].strip() == dzis))
except Exception as e:
    print("    BLAD", type(e).__name__, str(e)[:120])
