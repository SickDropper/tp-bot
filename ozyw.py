# -*- coding: utf-8 -*-
"""Przywraca konta po prepie ze stanu dead.

python ozyw.py
"""
import db

c = db.conn()
rows = c.execute("SELECT email FROM identities WHERE state='dead'"
                 " AND COALESCE(prep_count,0)>0").fetchall()
print("do ozywienia:", len(rows))
for r in rows:
    print("  ", r["email"])
c.execute("UPDATE identities SET state='prepped', ready_at=?, prep_tries=0"
          " WHERE state='dead' AND COALESCE(prep_count,0)>0", (db.now(),))
c.commit()
print("gotowe do uzycia:",
      c.execute("SELECT COUNT(*) FROM identities WHERE state='prepped'").fetchone()[0])
