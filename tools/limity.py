# -*- coding: utf-8 -*-
"""Dopasowuje progi w narzedziach i poprawia powtorzony tytul."""
import json
import re
from pathlib import Path


def podmien(p, wz, na):
    f = Path(p)
    t = f.read_text("utf-8")
    n, ile = re.subn(wz, na, t)
    if n != t:
        f.write_text(n, "utf-8")
    print(p, "zmian:", ile)


podmien("tools/bankcheck.py", r"MIN_WORDS = \d+", "MIN_WORDS = 26")
podmien("tools/bankmerge.py", r"DL_MIN, DL_MAX = \d+, \d+", "DL_MIN, DL_MAX = 165, 1200")

p = Path("bank/p1-pl.json")
d = json.loads(p.read_text("utf-8"))
for e in d.get("24", []):
    if e["title"].lower() == "recepty dla ojca po udarze":
        e["title"] = "Recepty dla ojca po wylewie"
        print("tytul poprawiony:", e["h"])
p.write_text(json.dumps(d, ensure_ascii=False, indent=1), "utf-8")
