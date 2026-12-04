# tools/dbcheck.py
# -*- coding: utf-8 -*-
import db

c = db.conn()
print(len(db.seen()), "w seen")
print(c.execute("SELECT COUNT(*) FROM hashes").fetchone()[0], "w hashes")
print([r["name"] for r in c.execute("PRAGMA table_info(identities)")])
print([r["name"] for r in c.execute("PRAGMA table_info(targets_state)")])
print(bool(c.execute("SELECT 1 FROM sqlite_master WHERE name='posts'").fetchone()),
      bool(c.execute("SELECT 1 FROM sqlite_master WHERE name='seen'").fetchone()))
