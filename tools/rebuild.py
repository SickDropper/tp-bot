# -*- coding: utf-8 -*-
import json, re, sqlite3, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WRITE = "--write" in sys.argv
WITH_EMPTY = "--with-empty" in sys.argv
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
print("stan arkusza: wierszy", len(vals))

# zbierz istniejace linki po mailu i poczatku tekstu
links = {}
for row in vals:
    if len(row) > 10 and row[10].strip() and len(row) > 5:
        links[(row[3].strip().lower(), row[5].strip()[:60])] = row[10].strip()
print("zebranych linkow z arkusza:", len(links))

con = sqlite3.connect(str(ROOT / "data" / "bot.db"))
con.row_factory = sqlite3.Row

nowe = []
puste = 0
bez_linku = 0
for r in con.execute("SELECT id, payload FROM outbox ORDER BY id"):
    try:
        o = json.loads(r["payload"])
    except Exception:
        continue
    text = (o.get("text") or "").strip()
    if not text:
        puste += 1
        if not WITH_EMPTY:
            continue
    mail = (o.get("email") or "").strip()
    link = links.get((mail.lower(), text[:60]), "")
    if not link:
        bez_linku += 1
    nowe.append([
        o.get("data") or "",
        o.get("godzina") or "",
        o.get("name") or "",
        mail,
        o.get("strona") or "",
        text,
        o.get("ip") or "",
        o.get("country_actual") or "",
        str(o.get("stars") or ""),
        "done",
        link,
        o.get("error") or "",
        str(o.get("nr") or ""),
        o.get("rynek") or "",
    ])

print("payloadow z tekstem do zapisu:", len(nowe))
print("payloadow z pustym tekstem pominieto:", puste, "(uzyj --with-empty by dodac)")
print("wierszy bez znalezionego linku:", bez_linku)
print("docelowo ostatni wiersz:", 2 + len(nowe))

for w in nowe[:3]:
    print(" PRZYKLAD:", repr(w[:6]), "| K:", w[10])
print(" ...")
for w in nowe[-3:]:
    print(" PRZYKLAD:", repr(w[:6]), "| K:", w[10])

if not WRITE:
    print("\nTRYB NA SUCHO. Dodaj --write aby zapisac.")
    raise SystemExit

bak = ROOT / "data" / ("sheet_backup_%s.json" % time.strftime("%Y%m%d_%H%M%S"))
bak.write_text(json.dumps(vals, ensure_ascii=False), encoding="utf-8")
print("\nkopia arkusza:", bak)

last = 2 + len(nowe)
ws.update("A3:N%d" % last, nowe, value_input_option="RAW")
print("zapisane wierszy:", len(nowe))

vals2 = ws.get_all_values()
dane = sum(1 for row in vals2 if len(row) > 5 and row[5].strip())
lk = sum(1 for row in vals2 if len(row) > 10 and row[10].strip())
print("kontrola: wierszy z tekstem", dane, "| z linkiem", lk)
con.close()
