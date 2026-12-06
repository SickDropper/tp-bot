# -*- coding: utf-8 -*-
from pathlib import Path

p = Path("browser.py")
s = p.read_text(encoding="utf-8")
s = s.replace('if db.canvas_seen(obs["canvas"]):',
              'if db.canvas_seen(obs["canvas"], ident["id"]):')
p.write_text(s, encoding="utf-8")
print("browser.py: canvas_seen ze skip")
