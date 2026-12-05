# -*- coding: utf-8 -*-
"""Usuwa wpisy 2-gwiazdkowe z plikow w bank/."""
import glob
import json
from pathlib import Path

for p in sorted(glob.glob("bank/*.json")):
    d = json.loads(Path(p).read_text("utf-8"))
    zmiany = 0
    for nr in list(d):
        przed = len(d[nr])
        d[nr] = [e for e in d[nr] if e.get("stars") != 2]
        zmiany += przed - len(d[nr])
        if not d[nr]:
            del d[nr]
            print("  pusty klucz", nr, "w", p)
    if zmiany:
        Path(p).write_text(json.dumps(d, ensure_ascii=False, indent=1), "utf-8")
        print(p, "usunieto", zmiany)
print("gotowe")
