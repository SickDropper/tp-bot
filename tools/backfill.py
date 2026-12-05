# -*- coding: utf-8 -*-
"""Dopisuje do arkusza wiersze dla opinii, ktorych tam brakuje."""
import json

import db
import outbox
from sheets_log import SheetLog

log = SheetLog()
vals = log.ws.get_all_values()
klucze = {(str(r[3]).strip().lower(), str(r[5])[:40])
          for r in vals if len(r) > 5}

wyslane = {}
for r in db.conn().execute("SELECT id, payload FROM outbox"):
    try:
        pid = json.loads(r["payload"]).get("post_id")
    except Exception:
        continue
    if pid:
        wyslane[pid] = r["payload"]

brak = 0
dopisane = 0
for p in db.conn().execute("SELECT * FROM posts ORDER BY id"):
    surowy = wyslane.get(p["id"])
    if not surowy:
        print("brak payloadu dla post", p["id"])
        brak += 1
        continue
    dane = json.loads(surowy)
    klucz = (str(dane.get("email", "")).strip().lower(),
             str(dane.get("text", ""))[:40])
    if klucz in klucze:
        continue
    dane["status"] = "done"
    dane["review_url"] = p["url"] or ""
    dane["error"] = ""
    outbox._lock()
    try:
        row = log.start(dane)
        log.finish(row, "done", "", p["url"] or "")
    finally:
        outbox._unlock()
    print("dopisano post", p["id"], "-> wiersz", row)
    dopisane += 1

print("dopisane:", dopisane, "| bez payloadu:", brak)
