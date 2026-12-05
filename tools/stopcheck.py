# -*- coding: utf-8 -*-
"""Po zatrzymaniu: dopchnie kolejke, spali osierocone lease, usunie osierocone profile."""
import shutil
from pathlib import Path

import config
import db
import outbox

kolejka = db.conn().execute(
    "SELECT id FROM outbox WHERE status='queued' ORDER BY id").fetchall()
for r in kolejka:
    try:
        outbox.push(r["id"])
        print("wypchnieto", r["id"])
    except Exception as e:
        print("blad kolejki", r["id"], type(e).__name__, str(e)[:100])

osierocone = db.conn().execute(
    "SELECT ip FROM leases WHERE state='bound'").fetchall()
for r in osierocone:
    db.burn(r["ip"])
print("spalono lease:", len(osierocone))

warm = {r["id"] for r in db.conn().execute(
    "SELECT id FROM identities WHERE state='warm'")}
usuniete = 0
for d in Path(config.PROFILE_DIR).glob("*"):
    if d.is_dir() and d.name not in warm:
        shutil.rmtree(d, ignore_errors=True)
        usuniete += 1
print("usunieto profili:", usuniete, "| zachowane warm:", len(warm))
print("zostalo w kolejce:", db.conn().execute(
    "SELECT COUNT(*) c FROM outbox WHERE status='queued'").fetchone()["c"])
