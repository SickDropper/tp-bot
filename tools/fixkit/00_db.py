# -*- coding: utf-8 -*-
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
P = ROOT / "db.py"
s = P.read_text(encoding="utf-8")

if "SCHEMA2" in s:
    raise SystemExit("db.py: juz latany")

BLOK = '''
CREATE INDEX IF NOT EXISTS ix_posts_check ON posts(state, check_at);
"""'''
NOWY = BLOK + '''

SCHEMA2 = """
CREATE TABLE IF NOT EXISTS verify_queue (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  identity_id TEXT NOT NULL, post_id INTEGER, mail TEXT NOT NULL,
  url TEXT, created_at TEXT NOT NULL, due_at TEXT NOT NULL,
  tries INTEGER DEFAULT 0, state TEXT DEFAULT 'wait', note TEXT DEFAULT '');
CREATE INDEX IF NOT EXISTS ix_verify_due ON verify_queue(state, due_at);
CREATE TABLE IF NOT EXISTS mail_store (
  email TEXT PRIMARY KEY, provider TEXT NOT NULL, password TEXT,
  oauth INTEGER DEFAULT 0, host TEXT, account_id TEXT,
  until TEXT, created_at TEXT NOT NULL, dead_at TEXT);
CREATE TABLE IF NOT EXISTS gb_usage (day TEXT PRIMARY KEY, mb REAL DEFAULT 0);
"""'''

if BLOK not in s:
    raise SystemExit("db.py: nie znaleziono konca SCHEMA")
s = s.replace(BLOK, NOWY, 1)

STARY = "        _conn.executescript(SCHEMA)\n"
NOWY2 = "        _conn.executescript(SCHEMA)\n        _conn.executescript(SCHEMA2)\n"
if STARY not in s:
    raise SystemExit("db.py: nie znaleziono executescript")
s = s.replace(STARY, NOWY2, 1)

STARY = '    _add_col(c, "identities", "verify_at", "TEXT")\n'
NOWY3 = STARY + '''    _add_col(c, "identities", "mail_id", "TEXT")
    _add_col(c, "identities", "mail_pw", "TEXT")
    _add_col(c, "outbox", "created_at", "TEXT")
    _add_col(c, "outbox", "key", "TEXT")
    _add_col(c, "posts", "confirmed_at", "TEXT")
    _add_col(c, "seen", "tri", "TEXT")
    _add_col(c, "targets_state", "first_seen", "TEXT")
    c.execute("CREATE UNIQUE INDEX IF NOT EXISTS ix_outbox_key ON outbox(key)")
    c.execute("CREATE INDEX IF NOT EXISTS ix_posts_recheck ON posts(state, check_at)")
'''
if STARY not in s:
    raise SystemExit("db.py: nie znaleziono migracji verify_at")
s = s.replace(STARY, NOWY3, 1)

P.write_text(s, encoding="utf-8")
print("db.py: SCHEMA2 + kolumny. Uruchom 01_db_flow.py")
