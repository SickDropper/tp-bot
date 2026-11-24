# -*- coding: utf-8 -*-
import json, sys
from pathlib import Path

p = Path("data/gmail_accounts.json")
data = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []

user = input("adres gmail: ").strip()
pwd = input("haslo aplikacji (16 znakow): ").strip().replace(" ", "")

if any(a["user"] == user for a in data):
    sys.exit("ten adres juz jest na liscie")
if len(pwd) != 16:
    sys.exit("haslo aplikacji ma 16 znakow")

data.append({"user": user, "pass": pwd, "last_used": None})
p.parent.mkdir(parents=True, exist_ok=True)
p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
print("dodano, kont w puli:", len(data))
