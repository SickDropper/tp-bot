# -*- coding: utf-8 -*-
"""Dopisuje aliasy do data/gmail_accounts.json na podstawie istniejacych skrzynek.

python dopisz_aliasy.py 15
"""
import json
import secrets
import string
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PLIK = ROOT / "data" / "gmail_accounts.json"
NA_BAZE = int(sys.argv[1]) if len(sys.argv) > 1 else 10
ALF = string.ascii_lowercase + string.digits

dane = json.loads(PLIK.read_text(encoding="utf-8-sig"))
istniejace = {str(x.get("email", "")).lower() for x in dane}

bazy = {}
for x in dane:
    mail = str(x.get("email", "")).lower()
    if "@gmail.com" not in mail or "+" in mail:
        continue
    bazy[mail] = x.get("imap_password", "")
print("skrzynek bazowych:", len(bazy), "| na baze:", NA_BAZE)

dodane = 0
for baza, haslo in bazy.items():
    if not haslo:
        print("  pomijam bez hasla:", baza)
        continue
    lokal, domena = baza.split("@", 1)
    zrobione = 0
    while zrobione < NA_BAZE:
        alias = lokal + "+" + "".join(secrets.choice(ALF) for _ in range(8))
        pelny = alias + "@" + domena
        if pelny in istniejace:
            continue
        dane.append({"email": pelny, "imap_password": haslo})
        istniejace.add(pelny)
        zrobione += 1
        dodane += 1
    print("  ", baza, "->", zrobione)

PLIK.write_text(json.dumps(dane, ensure_ascii=False, indent=2), encoding="utf-8")
print("dopisane:", dodane, "| razem wpisow:", len(dane))
