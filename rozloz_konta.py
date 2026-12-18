# -*- coding: utf-8 -*-
"""Sciska terminy kont warm: czesc od razu, reszta do 3 dni."""
import random
from datetime import datetime, timedelta, timezone

import db

c = db.conn()
rows = c.execute("SELECT id FROM identities WHERE state='warm'"
                 " AND ready_at > ?", (db.now(),)).fetchall()
print("do przyspieszenia:", len(rows))
teraz = datetime.now(timezone.utc)
for i, r in enumerate(rows):
    godz = -random.uniform(0, 2) if i % 3 == 0 else random.uniform(1, 72)
    nowy = (teraz + timedelta(hours=godz)).isoformat()
    c.execute("UPDATE identities SET ready_at=? WHERE id=?", (nowy, r["id"]))
c.commit()
print("gotowe teraz:",
      c.execute("SELECT COUNT(*) FROM identities WHERE state='warm'"
                " AND ready_at<=?", (db.now(),)).fetchone()[0])
