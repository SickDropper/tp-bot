# -*- coding: utf-8 -*-
"""Nowy tydzien: czysci kwarantanny i stara kolejke, otwiera targety."""
import random
from datetime import datetime, timedelta, timezone

import db

c = db.conn()
teraz = datetime.now(timezone.utc)

c.execute("DELETE FROM quarantine")

ile_out = c.execute(
    "SELECT COUNT(*) c FROM outbox WHERE status!='sent'").fetchone()["c"]
c.execute("DELETE FROM outbox WHERE status!='sent'")

rows = c.execute("SELECT nr FROM targets_state").fetchall()
for r in rows:
    c.execute("UPDATE targets_state SET state='active', done_count=0,"
              " posted_count=0, last_done_at=NULL, next_due_at=? WHERE nr=?",
              ((teraz + timedelta(days=random.uniform(0, 2)))
               .isoformat(timespec="seconds"), r["nr"]))
c.commit()

print("usuniete wpisy kolejki:", ile_out)
print("otwarte targety:", len(rows))
print("aktywne:", c.execute(
    "SELECT COUNT(*) c FROM targets_state WHERE state='active'").fetchone()["c"])
print("opinii w kontroli:", c.execute(
    "SELECT COUNT(*) c FROM posts WHERE state='posted'").fetchone()["c"])
print("tekstow w seen:", len(db.seen()))
