# -*- coding: utf-8 -*-
"""Ustawia tygodniowy limit 4-5 na wszystkie targety i otwiera zamkniete."""
import random

import db

c = db.conn()
rows = c.execute("SELECT nr, cap, state FROM targets_state").fetchall()
for r in rows:
    c.execute("UPDATE targets_state SET cap=?,"
              " state=CASE WHEN state='done' THEN 'active' ELSE state END"
              " WHERE nr=?", (random.choice((4, 5)), r["nr"]))
c.commit()

rozk = c.execute("SELECT cap, COUNT(*) c FROM targets_state GROUP BY cap").fetchall()
print("zmienione:", len(rows))
for r in rozk:
    print("  cap", r["cap"], "->", r["c"], "targetow")
print("aktywne:", c.execute(
    "SELECT COUNT(*) c FROM targets_state WHERE state='active'").fetchone()["c"])
