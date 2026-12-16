# -*- coding: utf-8 -*-
"""Ustawia termin kont po prepie na teraz, zeby dalo sie przetestowac sciezke.

python przyspiesz_prep.py --dry
python przyspiesz_prep.py
"""
import sys

import db

DRY = "--dry" in sys.argv
c = db.conn()

rows = c.execute("SELECT email, ready_at FROM identities"
                 " WHERE state='prepped'").fetchall()
print("konta po prepie:", len(rows))
for r in rows:
    print("  ", r["email"], "| termin:", r["ready_at"])

if not rows:
    print("brak kont po prepie - najpierw preptest")
    raise SystemExit(1)

if DRY:
    print("tryb --dry, nic nie zmieniono")
    raise SystemExit(0)

c.execute("UPDATE identities SET ready_at=? WHERE state='prepped'", (db.now(),))
c.commit()
print("terminy przestawione na teraz")
