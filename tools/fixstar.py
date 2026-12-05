# -*- coding: utf-8 -*-
from pathlib import Path

p = Path("content.py")
t = p.read_text("utf-8")
stare = "    if recent is not None and 4 not in recent:"
nowe = "    if recent is not None and len(recent) >= 2 and 4 not in recent:"
if stare not in t:
    raise SystemExit("nie znalazlem warunku w content.py")
p.write_text(t.replace(stare, nowe, 1), "utf-8")
print("warunek poprawiony")
