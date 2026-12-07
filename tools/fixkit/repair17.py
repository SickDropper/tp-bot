# -*- coding: utf-8 -*-
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
P = ROOT / "db.py"
s = P.read_text(encoding="utf-8")

STARE = 'for r in conn().execute("SELECT h, sig, open5 FROM seen"):'
NOWE = 'for r in conn().execute("SELECT h, sig, open5, tri, nr, burnt FROM seen"):'

if NOWE in s:
    raise SystemExit("db.py: juz latany")
if STARE not in s:
    raise SystemExit("db.py: nie znaleziono SELECT w seen()")

P.write_text(s.replace(STARE, NOWE, 1), encoding="utf-8")
print("db.py: seen() pobiera tri, nr, burnt")
