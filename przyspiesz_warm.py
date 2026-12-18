# -*- coding: utf-8 -*-
"""Przestawia termin najstarszego konta warm na teraz i zeruje proby.

python przyspiesz_warm.py
"""
import db

c = db.conn()
r = c.execute("SELECT id, email, ready_at FROM identities WHERE state='warm'"
              " AND COALESCE(prep_count,0)=0 ORDER BY ready_at LIMIT 1").fetchone()
if not r:
    raise SystemExit("brak kont warm")
print("konto:", r["email"], "| termin:", r["ready_at"])
c.execute("UPDATE identities SET ready_at=?, prep_tries=0 WHERE id=?",
          (db.now(), r["id"]))
c.commit()
print("termin na teraz, proby wyzerowane")
