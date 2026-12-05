# -*- coding: utf-8 -*-
"""Przenosi indeks ix_ident_warm z SCHEMA do _migrate."""
import re
from pathlib import Path

p = Path("db.py")
t = p.read_text("utf-8")

t2, ile = re.subn(r"\nCREATE INDEX IF NOT EXISTS ix_ident_warm[^\n]*\n", "\n", t)
kotwica = '    _add_col(c, "targets_state", "hour_pref", "INTEGER")'
dodatek = (kotwica + "\n"
           '    c.execute("CREATE INDEX IF NOT EXISTS ix_ident_warm"\n'
           '              " ON identities(state, cc, ready_at)")\n'
           "    c.commit()")
if kotwica not in t2:
    raise SystemExit("nie znalazlem kotwicy w _migrate")
t2 = t2.replace(kotwica, dodatek, 1)

p.write_text(t2, "utf-8")
print("usunieto z SCHEMA:", ile)
print("indeks przeniesiony do _migrate")
