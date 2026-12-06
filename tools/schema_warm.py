# -*- coding: utf-8 -*-
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
con = sqlite3.connect(str(ROOT / "data" / "bot.db"))
cols = [r[1] for r in con.execute("PRAGMA table_info(identities)")]
print("kolumny identities przed:", cols)

for c, typ in (("warm_sessions", "INTEGER DEFAULT 0"),
               ("warm_last_at", "TEXT"),
               ("verify_state", "TEXT DEFAULT ''"),
               ("verify_at", "TEXT")):
    if c not in cols:
        con.execute("ALTER TABLE identities ADD COLUMN %s %s" % (c, typ))
        print("dodano:", c)

con.execute("""
CREATE TABLE IF NOT EXISTS verify_queue (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    identity_id TEXT NOT NULL,
    post_id INTEGER,
    mail TEXT NOT NULL,
    url TEXT,
    created_at TEXT NOT NULL,
    due_at TEXT NOT NULL,
    tries INTEGER DEFAULT 0,
    state TEXT DEFAULT 'wait',
    note TEXT DEFAULT ''
)
""")
con.execute("CREATE INDEX IF NOT EXISTS ix_verify_due ON verify_queue(state, due_at)")
con.commit()
print("kolumny identities po:", [r[1] for r in con.execute("PRAGMA table_info(identities)")])
con.close()
