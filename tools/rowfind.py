# -*- coding: utf-8 -*-
import json, re, sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENV = ROOT / ".env"


def env_map():
    d = {}
    if ENV.exists():
        for line in ENV.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            d[k.strip().upper()] = v.strip().strip('"').strip("'")
    return d


E = env_map()


def find_db():
    for k, v in E.items():
        if "DB" in k and v.endswith(".db"):
            p = Path(v)
            if not p.is_absolute():
                p = ROOT / v
            if p.exists():
                return p
    c = sorted((ROOT / "data").glob("*.db"))
    return c[0] if c else None


def find_sheet():
    sid = None
    for k, v in E.items():
        if "SHEET" in k and "ID" in k and re.fullmatch(r"[A-Za-z0-9_-]{20,}", v or ""):
            sid = v
            break
    tab = E.get("SHEET_TAB") or E.get("SHEET_TAB_NAME") or "Sheet1"
    return sid, tab


sid, tab = find_sheet()
if not sid:
    raise SystemExit("brak sheet_id w .env")
print("sheet_id:", sid, "| zakladka:", tab)

from google.oauth2.service_account import Credentials
import gspread

creds = Credentials.from_service_account_file(
    str(ROOT / "data" / "sa.json"),
    scopes=["https://www.googleapis.com/auth/spreadsheets"],
)
ws = gspread.authorize(creds).open_by_key(sid).worksheet(tab)
vals = ws.get_all_values()
print("wierszy:", len(vals))
if len(vals) > 2:
    print("naglowek 3:", repr(vals[2]))
if len(vals) > 3:
    print("przyklad wiersza 4:", repr(vals[3]))

db = find_db()
print("baza:", db)
if not db:
    raise SystemExit("brak bazy")
con = sqlite3.connect(str(db))
rows = con.execute(
    "SELECT id, payload FROM outbox WHERE payload IS NOT NULL ORDER BY id"
).fetchall()
print("payloadow:", len(rows))

for oid, p in rows:
    try:
        obj = json.loads(p)
    except Exception as e:
        print(oid, "payload nie json:", e)
        continue
    text = (obj.get("text") or obj.get("body") or "").strip()
    mail = (obj.get("mail") or obj.get("email") or "").strip()
    needle = text[:25]
    ht, hm = [], []
    for i, row in enumerate(vals):
        for j, cell in enumerate(row):
            if needle and needle in cell:
                ht.append((i + 1, chr(65 + j) if j < 26 else j, cell[:80]))
            if mail and mail.lower() in cell.lower():
                hm.append((i + 1, chr(65 + j) if j < 26 else j, cell[:80]))
    print("=== payload", oid, "| tekst:", repr(needle), "| mail:", mail)
    print("   tekst trafia w:", ht if ht else "NIGDZIE")
    print("   mail trafia w:", hm if hm else "NIGDZIE")
con.close()
