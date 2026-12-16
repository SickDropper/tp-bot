# -*- coding: utf-8 -*-
"""Podglad stanu konta i jego wpisow.

python sprawdz_prep.py
python sprawdz_prep.py wpxb2wwh
"""
import sys

import db

wzor = "%" + (sys.argv[1] if len(sys.argv) > 1 else "amyy") + "%"
c = db.conn()

rows = c.execute("SELECT id,email,state,prep_count,prep_tries,prep_at,ready_at"
                 " FROM identities WHERE email LIKE ?", (wzor,)).fetchall()

print("--- konta:", len(rows), "---")
for r in rows:
    print(dict(r))

for r in rows:
    print("--- wpisy:", r["email"], "---")
    wpisy = c.execute("SELECT id,nr,url,at,kind,state FROM posts"
                      " WHERE identity_id=? ORDER BY at", (r["id"],)).fetchall()
    if not wpisy:
        print("   brak")
    for p in wpisy:
        print("   ", dict(p))

print("--- pula ---")
print("warm do prepa:",
      c.execute("SELECT COUNT(*) FROM identities WHERE state='warm'"
                " AND COALESCE(prep_count,0)=0").fetchone()[0])
print("prepped:",
      c.execute("SELECT COUNT(*) FROM identities WHERE state='prepped'").fetchone()[0])
