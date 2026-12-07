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


podmien("config.py", 'MAIL_ALERT_AT = tuple(int(x) for x in',
        'DISK_ALERT_GB = float(os.getenv("DISK_ALERT_GB", "25"))\n'
        'MAIL_ALERT_AT = tuple(int(x) for x in', "prog dysku")

podmien("scheduler.py",
        "def sprawdz_maile():",
        "def sprawdz_dysk():\n"
        "    import shutil as _sh\n"
        "    try:\n"
        "        wolne = _sh.disk_usage('.').free / (1024 ** 3)\n"
        "    except Exception:\n"
        "        return\n"
        "    if wolne < config.DISK_ALERT_GB:\n"
        "        alerts.alert(\"disk_low\", \"wolne miejsce: \" + str(round(wolne, 1))\n"
        "                     + \" GB\")\n"
        "    else:\n"
        "        alerts.resolve(\"disk_low\")\n\n\n"
        "def sprawdz_maile():", "sprawdz_dysk")

podmien("scheduler.py", "            sprawdz_maile()\n",
        "            sprawdz_maile()\n            sprawdz_dysk()\n", "wywolanie dysku")

podmien(".env.example", "MAIL_ALERT_AT=200,50,0",
        "MAIL_ALERT_AT=200,50,0\nDISK_ALERT_GB=25", "env dysk")

print("\nzmian:", zmiany)
