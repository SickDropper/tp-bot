# -*- coding: utf-8 -*-
"""Oznacza failed_at konta z dead.txt, zeby nie zajmowaly losowan w puli."""
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
POOL = ROOT / "data" / "mail_accounts.json"
DEAD = ROOT / "dead.txt"

martwe = set()
for l in DEAD.read_text(encoding="utf-8-sig", errors="replace").splitlines():
    e = l.split(" - ")[0].strip().lower()
    if "@" in e:
        martwe.add(e)

konta = [a for a in json.loads(POOL.read_text(encoding="utf-8-sig") or "[]")
         if isinstance(a, dict)]
shutil.copy2(POOL, POOL.with_suffix(".json.przed-naprawa.bak"))
n = 0
for a in konta:
    if str(a.get("email", "")).lower() in martwe and not a.get("failed_at"):
        a["failed_at"] = "dead.txt"
        n += 1
POOL.write_text(json.dumps(konta, ensure_ascii=False, indent=2), "utf-8")
wolne = sum(1 for a in konta if not a.get("used_at") and not a.get("failed_at"))
print("oznaczonych:", n, "| wolnych:", wolne)
