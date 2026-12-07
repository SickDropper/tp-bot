# -*- coding: utf-8 -*-
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
P = ROOT / "verify.py"
s = P.read_text(encoding="utf-8")
zmiany = 0

if "import asyncio" not in s.split("LINK_RE")[0]:
    s = s.replace("import email\n", "import asyncio\nimport email\n", 1)
    zmiany += 1
    print("  poprawiono: import asyncio")

if "tok = xoauth.token(adres)" in s:
    s = s.replace("tok = xoauth.token(adres)",
                  "tok = asyncio.run(xoauth.token(adres))", 1)
    zmiany += 1
    print("  poprawiono: await tokena w watku")

P.write_text(s, encoding="utf-8")
print("zmian:", zmiany)
