# -*- coding: utf-8 -*-
"""Wypisuje fragmenty HTML wokol dopasowan.

python grephtml.py "placeholder|verification" data\debug\plik.html
"""
import re
import sys

wzor, plik = sys.argv[1], sys.argv[2]
s = open(plik, encoding="utf-8", errors="replace").read()
trafienia = list(re.finditer(wzor, s, re.I))[:15]
print("plik:", plik, "| dlugosc:", len(s), "| trafien:", len(trafienia))
for m in trafienia:
    a = max(0, m.start() - 150)
    b = min(len(s), m.end() + 200)
    print("---", m.start())
    print(" ".join(s[a:b].split()))
