# -*- coding: utf-8 -*-
from pathlib import Path

p = Path("db.py")
s = p.read_text(encoding="utf-8")
if 'identities", "warm_sessions"' not in s:
    s = s.replace('    _add_col(c, "identities", "ready_at", "TEXT")',
                  '    _add_col(c, "identities", "ready_at", "TEXT")\n'
                  '    _add_col(c, "identities", "warm_sessions", "INTEGER DEFAULT 0")\n'
                  '    _add_col(c, "identities", "warm_last_at", "TEXT")\n'
                  '    _add_col(c, "identities", "verify_state", "TEXT DEFAULT \'\'")\n'
                  '    _add_col(c, "identities", "verify_at", "TEXT")')
    p.write_text(s, encoding="utf-8")
    print("db.py: migracja pol weryfikacji dopisana")
else:
    print("db.py: juz jest")
