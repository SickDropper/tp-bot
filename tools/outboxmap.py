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
sid = None
for k, v in E.items():
    if "SHEET" in k and "ID" in k and re.fullmatch(r"[A-Za-z0-9_-]{20,}", v or ""):
        sid = v
        break
tab = E.get("SHEET_TAB") or "Sheet1"

from google.oauth2.service_account import Credentials
import gspread

creds = Credentials.from_service_account_file(
    str(ROOT / "data" / "sa.json"),
    scopes=["https://www.googleapis.com/auth/spreadsheets"],
)
ws = gspread.authorize(creds).open_by_key(sid).worksheet(tab)
vals = ws.get_all_values()
print("wierszy w arkuszu:", len(vals))

con = sqlite3.connect(str(ROOT / "data" / "bot.db"))
con.row_factory = sqlite3.Row

print("\n--- tabele:", [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")])

print("\n--- outbox wg statusu:")
for r in con.execute("SELECT status, COUNT(*) c FROM outbox GROUP BY status"):
    print("   ", r["status"], r["c"])
print("rownum NULL:", con.execute("SELECT COUNT(*) FROM outbox WHERE rownum IS NULL").fetchone()[0])
print("rownum 0:", con.execute("SELECT COUNT(*) FROM outbox WHERE rownum = 0").fetchone()[0])
print("rownum niepuste:", con.execute("SELECT COUNT(*) FROM outbox WHERE rownum > 0").fetchone()[0])
print("duplikaty rownum:", con.execute(
    "SELECT COUNT(*) FROM (SELECT rownum FROM outbox WHERE rownum > 0 GROUP BY rownum HAVING COUNT(*) > 1)"
).fetchone()[0])

print("\n--- outbox pierwsze 30:")
for r in con.execute("SELECT id, rownum, status, tries, payload FROM outbox ORDER BY id LIMIT 30"):
    try:
        o = json.loads(r["payload"])
    except Exception:
        o = {}
    print(" id", r["id"], "rownum", r["rownum"], r["status"], "tries", r["tries"],
          "|", repr((o.get("text") or "")[:40]), "|", o.get("mail"))

print("\n--- outbox ostatnie 30:")
for r in con.execute("SELECT id, rownum, status, tries, payload FROM outbox ORDER BY id DESC LIMIT 30"):
    try:
        o = json.loads(r["payload"])
    except Exception:
        o = {}
    print(" id", r["id"], "rownum", r["rownum"], r["status"], "tries", r["tries"],
          "|", repr((o.get("text") or "")[:40]), "|", o.get("mail"))

print("\n--- pelny payload id 1, 2, 30:")
for oid in (1, 2, 30):
    r = con.execute("SELECT payload FROM outbox WHERE id = ?", (oid,)).fetchone()
    if r:
        try:
            print(" id", oid, json.dumps(json.loads(r["payload"]), ensure_ascii=False, indent=1))
        except Exception as e:
            print(" id", oid, "blad:", e)

print("\n--- posts:")
for r in con.execute("SELECT * FROM posts ORDER BY id"):
    print(" ", dict(r))

print("\n--- arkusz wiersze 44-52 (pelne):")
for i in range(43, 52):
    if i < len(vals):
        print(" wiersz", i + 1, repr(vals[i]))
print("\n--- arkusz wiersze 278-292 (pelne):")
for i in range(277, 292):
    if i < len(vals):
        print(" wiersz", i + 1, repr(vals[i]))

puste_k = sum(1 for row in vals if len(row) > 10 and not row[10].strip())
print("\nwierszy z pusta kolumna K:", puste_k)
puste_f = sum(1 for row in vals if len(row) > 5 and not row[5].strip())
print("wierszy z pusta kolumna F:", puste_f)
con.close()
