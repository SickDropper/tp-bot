# -*- coding: utf-8 -*-
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
zmiany = 0


def podmien(path, old, new, tag):
    global zmiany
    p = ROOT / path
    s = p.read_text(encoding="utf-8")
    if old not in s:
        print("  pomijam (brak bloku):", tag)
        return
    p.write_text(s.replace(old, new, 1), encoding="utf-8")
    zmiany += 1
    print("  poprawiono:", tag)


def env_ustaw(klucz, wartosc):
    global zmiany
    p = ROOT / ".env"
    s = p.read_text(encoding="utf-8")
    linie = [l for l in s.splitlines() if not l.startswith(klucz + "=")]
    linie.append(klucz + "=" + wartosc)
    p.write_text("\n".join(linie) + "\n", encoding="utf-8")
    zmiany += 1
    print("  ustawiono .env:", klucz, "=", wartosc)


podmien("scheduler.py",
        "import alerts, config, db, logsetup, verify, warmbrowse",
        "import alerts, config, db, logsetup, mailbox, verify, warmbrowse",
        "import mailbox")

podmien("start3.bat", "set MAX_PER_DAY=30", "set MAX_PER_DAY=300", "bat max")
podmien("start3.bat", "set SPACING_MIN=40", "set SPACING_MIN=10", "bat sp min")
podmien("start3.bat", "set SPACING_MAX=110", "set SPACING_MAX=25", "bat sp max")

env_ustaw("MAX_PER_DAY", "300")
env_ustaw("SPACING_MIN", "10")
env_ustaw("SPACING_MAX", "25")
env_ustaw("GB_ALARM_GB", "120")
env_ustaw("PER_WEEK", "15")
env_ustaw("MIN_GAP_H_MIN", "6")
env_ustaw("MIN_GAP_H_MAX", "11")
env_ustaw("CHECK_PENDING_H", "12")
env_ustaw("MAIL_ALERT_AT", "200,50,0")

print("\nzmian:", zmiany)
