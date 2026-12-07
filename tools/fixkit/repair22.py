# -*- coding: utf-8 -*-
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
zmiany = 0

p = ROOT / "start3.bat"
s = p.read_text(encoding="utf-8")
if "set MAX_PER_DAY=80" in s:
    p.write_text(s.replace("set MAX_PER_DAY=80", "set MAX_PER_DAY=300", 1),
                 encoding="utf-8")
    zmiany += 1
    print("  poprawiono: bat MAX_PER_DAY=300")
elif "set MAX_PER_DAY=300" in s:
    print("  juz jest 300")
else:
    print("  UWAGA: nie znalazlem linii MAX_PER_DAY w start3.bat")

(ROOT / "tools" / "fixkit" / "ramp_reset.py").write_text(
    "# -*- coding: utf-8 -*-\n"
    "import db\n\n"
    "c = db.conn()\n"
    "print('targety:', c.execute('select count(*) from targets_state').fetchone()[0])\n"
    "print('do przestawienia:', c.execute(\n"
    "    'select count(*) from targets_state where first_seen is not null').fetchone()[0])\n"
    "if '--teraz' in __import__('sys').argv:\n"
    "    c.execute('update targets_state set first_seen=?, done_week=0', (db.now(),))\n"
    "    c.commit()\n"
    "    print('first_seen przestawione na teraz - rampa 3/8/15 aktywna')\n"
    "else:\n"
    "    print('dodaj --teraz, zeby wykonac')\n",
    encoding="utf-8")
zmiany += 1
print("  dodano: ramp_reset.py")

print("\nzmian:", zmiany)
