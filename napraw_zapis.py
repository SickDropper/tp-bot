# -*- coding: utf-8 -*-
"""Poprawia literowke _zapis -> _zapisz w tools/oauthvet.py i czysci dead.txt."""
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DRY = "--dry" in sys.argv
zmiany = 0

p = ROOT / "tools" / "oauthvet.py"
if not p.exists():
    raise SystemExit("brak tools/oauthvet.py")
s = p.read_text(encoding="utf-8")
ile = s.count("xoauth._zapis(")
print("wywolan xoauth._zapis( :", ile)
if ile:
    if DRY:
        print("  [dry] podmienilbym na _zapisz")
    else:
        shutil.copy2(p, p.with_suffix(p.suffix + ".przed-naprawa.bak"))
        p.write_text(s.replace("xoauth._zapis(", "xoauth._zapisz("), encoding="utf-8")
        print("  poprawiono: _zapis -> _zapisz")
        zmiany += 1
else:
    print("  juz poprawione")

# sprawdz, czy nigdzie indziej nie ma zlej nazwy
for f in ROOT.rglob("*.py"):
    if ".venv" in f.parts or "__pycache__" in f.parts:
        continue
    t = f.read_text(encoding="utf-8", errors="replace")
    if "_zapis(" in t and "xoauth._zapis(" in t:
        print("  UWAGA: zostalo xoauth._zapis( w", f.relative_to(ROOT))

# dead.txt: usun linie z tego przebiegu
d = ROOT / "dead.txt"
if d.exists():
    linie = d.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    zle = [l for l in linie if "no attribute '_zapis'" in l]
    if zle:
        print("dead.txt: usuwam", len(zle), "falszywych wpisow")
        if not DRY:
            shutil.copy2(d, d.with_suffix(".txt.przed-naprawa.bak"))
            d.write_text("\n".join(l for l in linie if l not in zle) + "\n",
                         encoding="utf-8")
            zmiany += 1
    else:
        print("dead.txt: brak falszywych wpisow")

print("\nzmian:", zmiany)
if DRY:
    sys.exit(0)

print("\n--- kontrola ---")
try:
    import tools.xoauth as xo
    print("xoauth._zapisz:", "OK" if hasattr(xo, "_zapisz") else "BRAK")
    print("tokenow w data/oauth.json:", len(xo._load()))
except Exception as e:
    print("xoauth: PADL", type(e).__name__, e)
print("\nDalej: .venv\\Scripts\\python.exe -m tools.oauthvet dostawa.txt 20")
