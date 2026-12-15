# -*- coding: utf-8 -*-
"""Co dzisiaj poszlo i co z tego jest w arkuszu. Tylko czyta."""
import json
from datetime import datetime

import config
import db
from sheets_log import SheetLog

dzis = datetime.now().strftime("%Y-%m-%d")
c = db.conn()

print("dzis:", dzis)
print("\n--- outbox dzisiaj wg statusu:")
for r in c.execute("SELECT status, COUNT(*) n FROM outbox"
                   " WHERE created_at=? GROUP BY status", (dzis,)):
    print("   ", r["status"], r["n"])

rows = c.execute("SELECT id, rownum, status, tries, payload FROM outbox"
                 " WHERE created_at=? ORDER BY id", (dzis,)).fetchall()
print("\n--- wiersze dzisiaj:", len(rows))
for r in rows:
    try:
        p = json.loads(r["payload"])
    except Exception:
        p = {}
    print(" id", r["id"], "rownum", r["rownum"], r["status"], "tries", r["tries"],
          "|", p.get("status"), "|", p.get("email"), "|", (p.get("text") or "")[:35])

print("\n--- posts dzisiaj:")
for r in c.execute("SELECT id, nr, stars, state, url FROM posts WHERE at>=?",
                   (dzis,)):
    print(" ", dict(r))

print("\n--- arkusz:")
try:
    log = SheetLog()
    vals = log.ws.get_all_values()
    print(" wierszy:", len(vals), "| last_used:", log.last_used())
    w_arkuszu = 0
    maile = {json.loads(r["payload"]).get("email", "").lower() for r in rows}
    for v in vals:
        if len(v) > 3 and v[0].strip() == dzis:
            w_arkuszu += 1
    print(" wierszy z data", dzis, "w arkuszu:", w_arkuszu)
    brak = [m for m in maile if m and not any(
        len(v) > 3 and v[3].strip().lower() == m for v in vals)]
    print(" adresow z dzisiaj nieobecnych w arkuszu:", len(brak))
    for m in brak[:15]:
        print("   ", m)
except Exception as e:
    print(" arkusz: BLAD", type(e).__name__, str(e)[:150])
