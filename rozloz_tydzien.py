# -*- coding: utf-8 -*-
"""Sciska terminy targetow do 0-3 dni, zeby kazda domena byla reachable w tygodniu.

python rozloz_tydzien.py --dry
python rozloz_tydzien.py
"""
import random
import shutil
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import db

DRY = "--dry" in sys.argv
ROOT = Path(__file__).resolve().parent


def main():
    c = db.conn()
    stare = c.execute(
        "SELECT nr, next_due_at FROM targets_state"
        " WHERE state='active' ORDER BY next_due_at").fetchall()
    print("aktywnych targetow:", len(stare))

    teraz = datetime.now(timezone.utc)
    za7 = (teraz + timedelta(days=7)).isoformat()
    pozno = sum(1 for r in stare if (r["next_due_at"] or "") > za7)
    print("z terminem dalej niz 7 dni:", pozno)

    if DRY:
        print("tryb --dry, nic nie zmieniono")
        return

    p = ROOT / "db.py"
    b = p.with_name(p.name + ".przed-rozlozeniem.bak")
    if not b.exists():
        shutil.copy2(p, b)
    s = p.read_text(encoding="utf-8")
    if "random.randint(0, 3)" in s:
        print("db.seed: juz poprawione")
    else:
        s = s.replace('offset = 0 if t.get("core") else random.randint(0, 30)',
                      'offset = 0 if t.get("core") else random.randint(0, 3)', 1)
        p.write_text(s, encoding="utf-8")
        print("db.seed: offset 0-30 -> 0-3 dni")

    zmienione = 0
    for r in stare:
        godz = random.uniform(0, 72)
        nowy = (teraz + timedelta(hours=godz)).isoformat()
        c.execute("UPDATE targets_state SET next_due_at=? WHERE nr=?",
                  (nowy, r["nr"]))
        zmienione += 1
    c.commit()
    print("przelożone terminy:", zmienione)

    for r in c.execute("SELECT COUNT(*) n FROM targets_state"
                       " WHERE state='active' AND next_due_at<=?",
                       ((teraz + timedelta(days=1)).isoformat(),)):
        print("due w ciagu 24 h:", r["n"])

    import py_compile
    py_compile.compile(ROOT / "db.py", doraise=True)
    print("db.py: skladnia OK")


if __name__ == "__main__":
    main()
