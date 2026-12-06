# -*- coding: utf-8 -*-
"""Wyrównuje rownum w outbox do faktycznego polozenia wierszy w arkuszu."""
import json, re, sqlite3, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WRITE = "--write" in sys.argv

E = {}
for line in (ROOT / ".env").read_text(encoding="utf-8", errors="replace").splitlines():
    if "=" in line and not line.strip().startswith("#"):
        k, v = line.split("=", 1)
        E[k.strip().upper()] = v.strip().strip('"').strip("'")
sid = [v for k, v in E.items() if "SHEET" in k and "ID" in k
       and re.fullmatch(r"[A-Za-z0-9_-]{20,}", v or "")][0]
tab = E.get("SHEET_TAB") or "Sheet1"

from google.oauth2.service_account import Credentials
import gspread

creds = Credentials.from_service_account_file(
    str(ROOT / "data" / "sa.json"),
    scopes=["https://www.googleapis.com/auth/spreadsheets"])
ws = gspread.authorize(creds).open_by_key(sid).worksheet(tab)
vals = ws.get_all_values()

poz = {}
for i, row in enumerate(vals, 1):
    if len(row) > 5 and row[5].strip() and len(row) > 3 and row[3].strip():
        poz[(row[3].strip().lower(), row[5].strip()[:40])] = i

con = sqlite3.connect(str(ROOT / "data" / "bot.db"))
con.row_factory = sqlite3.Row

zgodne = 0
poprawione = 0
brak = 0
zajete = set()
plan = []
for r in con.execute("SELECT id, rownum, payload FROM outbox ORDER BY id"):
    try:
        p = json.loads(r["payload"])
    except Exception:
        continue
    tekst = (p.get("text") or "").strip()
    mail = (p.get("email") or "").strip().lower()
    n = poz.get((mail, tekst[:40]))
    if n and n not in zajete:
        zajete.add(n)
        if r["rownum"] == n:
            zgodne += 1
        else:
            poprawione += 1
            plan.append((r["id"], n, r["rownum"]))
    else:
        brak += 1
        if r["rownum"]:
            plan.append((r["id"], None, r["rownum"]))

print("wierszy w arkuszu:", len(vals))
print("zgodnych:", zgodne, "| do poprawy:", poprawione, "| bez wiersza:", brak)
for i in plan[:15]:
    print("  id", i[0], "rownum", i[2], "->", i[1])

if WRITE:
    with con:
        for oid, n, _ in plan:
            con.execute("UPDATE outbox SET rownum=? WHERE id=?", (n, oid))
    print("zapisane:", len(plan))
else:
    print("tryb na sucho, dodaj --write")
con.close()
