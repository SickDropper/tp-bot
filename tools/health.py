# -*- coding: utf-8 -*-
import sqlite3, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENV = ROOT / ".env"
d = {}
if ENV.exists():
    for line in ENV.read_text(encoding="utf-8", errors="replace").splitlines():
        if "=" in line and not line.strip().startswith("#"):
            k, v = line.split("=", 1)
            d[k.strip().upper()] = v.strip().strip('"').strip("'")

db = None
for k, v in d.items():
    if "DB" in k and v.endswith(".db"):
        p = Path(v)
        p = p if p.is_absolute() else ROOT / v
        if p.exists():
            db = p
            break
if db is None:
    c = sorted((ROOT / "data").glob("*.db"))
    db = c[0] if c else None
print("baza:", db)
if not db:
    raise SystemExit("brak bazy")

con = sqlite3.connect(str(db))
con.row_factory = sqlite3.Row
for t in ("posts", "outbox", "targets", "accounts"):
    try:
        cols = [r[1] for r in con.execute("PRAGMA table_info(%s)" % t)]
    except Exception:
        continue
    print("\n" + t, "kolumny:", cols)
    if "status" in cols:
        for r in con.execute("SELECT status, COUNT(*) c FROM %s GROUP BY status" % t):
            print("   status", r["status"], "=", r["c"])
    print("   razem:", con.execute("SELECT COUNT(*) FROM %s" % t).fetchone()[0])

try:
    stare = con.execute(
        "SELECT COUNT(*) FROM outbox WHERE created_at < ?", (time.time() - 60,)
    ).fetchone()[0]
    print("\noutbox starsze niz 60 s:", stare)
except Exception as e:
    print("\noutbox wiek: nie sprawdzono:", e)

lock = ROOT / "data" / "sheet.lock"
print("sheet.lock istnieje:", lock.exists())
if lock.exists():
    print("   wiek blokady, s:", round(time.time() - lock.stat().st_mtime, 1))

logs = sorted((ROOT / "logs").glob("*.log")) if (ROOT / "logs").exists() else []
for lg in logs:
    print("\n=== log", lg.name)
    for line in lg.read_text(encoding="utf-8", errors="replace").splitlines()[-15:]:
        print("   ", line[:160])
con.close()
