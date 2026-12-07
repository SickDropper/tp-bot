# -*- coding: utf-8 -*-
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
P = ROOT / "tools" / "fixkit" / "check_now.py"
s = P.read_text(encoding="utf-8")

if "sys.argv[1]" in s:
    raise SystemExit("check_now.py: juz latany")

s = s.replace("import asyncio\n", "import asyncio\nimport sys\n", 1)
s = s.replace(
    '    post = db.conn().execute(\n'
    '        "select * from posts order by id desc limit 1").fetchone()',
    '    pid = int(sys.argv[1]) if len(sys.argv) > 1 else 0\n'
    '    if pid:\n'
    '        post = db.conn().execute("select * from posts where id=?",\n'
    '                                 (pid,)).fetchone()\n'
    '    else:\n'
    '        post = db.conn().execute(\n'
    '            "select * from posts order by id desc limit 1").fetchone()\n'
    '    if not post:\n'
    '        raise SystemExit("brak posta")', 1)

P.write_text(s, encoding="utf-8")
print("check_now.py: przyjmuje numer posta")
