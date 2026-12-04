# -*- coding: utf-8 -*-
"""Podglad pierwszych wolnych kont puli: klucze, flagi, zgodnosc tokenow."""
import json
from pathlib import Path

import tools.xoauth as xoauth

POOL = Path("data/mail_accounts.json")

konta = json.loads(POOL.read_text(encoding="utf-8-sig"))
wolne = [a for a in konta if not a.get("used_at") and not a.get("failed_at")]
print("wolnych:", len(wolne))
print("wszystkie klucze w pliku:", sorted({k for a in konta for k in a}))
print()

for a in wolne[:3]:
    pokaz = {}
    for k, v in a.items():
        if k in ("pass", "password"):
            pokaz[k] = "***" if v else "(puste)"
        else:
            pokaz[k] = v
    print(pokaz)

print()
try:
    tokeny = json.loads(xoauth.STORE.read_text("utf-8"))
    print("tokenow w oauth.json:", len(tokeny))
    klucze = {k.lower() for k in tokeny}
    for a in wolne[:3]:
        print(a["email"], "-> token:", a["email"].lower() in klucze)
except Exception as e:
    print("oauth.json:", type(e).__name__, str(e)[:120])
