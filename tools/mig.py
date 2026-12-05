# -*- coding: utf-8 -*-
"""Dokłada brakujace kolumny. Idempotentne."""
import db

COLS = (
    ("identities", "ready_at", "TEXT"),
    ("identities", "viewport", "TEXT"),
    ("identities", "canvas_seed", "INTEGER"),
    ("posts", "stars", "INTEGER"),
    ("targets_state", "hour_pref", "INTEGER"),
)

for tabela, kol, typ in COLS:
    c = db.conn()
    jest = [r["name"] for r in c.execute("PRAGMA table_info(" + tabela + ")")]
    if not jest:
        print("brak tabeli", tabela)
        continue
    if kol in jest:
        print("jest", tabela, kol)
        continue
    c.execute("ALTER TABLE " + tabela + " ADD COLUMN " + kol + " " + typ)
    c.commit()
    print("dodano", tabela, kol)
print("gotowe")
