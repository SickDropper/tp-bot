# -*- coding: utf-8 -*-
from pathlib import Path

p = Path("db.py")
s = p.read_text(encoding="utf-8")
s = s.replace('ident["email"].split("@")[-1], now()))',
              'ident["email"], now()))', 1)
p.write_text(s, encoding="utf-8")
print("zapisujemy pelny adres")
