# -*- coding: utf-8 -*-
"""Naprawia _next_row: liczy po ostatnim wierszu z danymi i po bazie."""
import re
from pathlib import Path

p = Path("sheets_log.py")
t = p.read_text("utf-8")

nowe = '''    def _next_row(self):
        vals = self.ws.get_all_values()
        ostatni = len(vals)
        try:
            import db
            r = db.conn().execute("SELECT MAX(rownum) m FROM outbox").fetchone()
            if r and r["m"]:
                ostatni = max(ostatni, r["m"])
        except Exception:
            pass
        return max(ostatni + 1, config.FIRST_ROW)
'''

t2, ile = re.subn(r"    def _next_row\(self\):\n        return [^\n]*\n", nowe, t)
if ile != 1:
    raise SystemExit("nie znalazlem _next_row")
p.write_text(t2, "utf-8")
print("_next_row poprawione")
