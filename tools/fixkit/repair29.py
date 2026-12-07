# -*- coding: utf-8 -*-
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
zmiany = 0


def podmien(path, old, new, tag, ile=1):
    global zmiany
    p = ROOT / path
    s = p.read_text(encoding="utf-8")
    if old not in s:
        print("  pomijam (brak bloku):", tag)
        return
    p.write_text(s.replace(old, new, ile), encoding="utf-8")
    zmiany += 1
    print("  poprawiono:", tag)


podmien("config.py", 'UNIQUE_FIRST_ROW = int(os.getenv("UNIQUE_FIRST_ROW", "3"))',
        'UNIQUE_FIRST_ROW = int(os.getenv("UNIQUE_FIRST_ROW", "3"))\n'
        'UNIQUE_DELETED_ROW = int(os.getenv("UNIQUE_DELETED_ROW", "10"))\n'
        'UNIQUE_DELETED_COL = int(os.getenv("UNIQUE_DELETED_COL", "14"))',
        "komorka usunietych")

podmien("unique_log.py", "def bump(domain, delta=1):",
        "def deleted_count():\n"
        "    import db\n"
        "    return db.conn().execute(\n"
        "        \"SELECT COUNT(*) FROM posts WHERE state='deleted'\").fetchone()[0]\n\n\n"
        "def set_deleted(wartosc):\n"
        "    _ws().update_cell(config.UNIQUE_DELETED_ROW,\n"
        "                      config.UNIQUE_DELETED_COL, int(wartosc))\n"
        "    return wartosc\n\n\n"
        "def bump(domain, delta=1):",
        "funkcje usunietych")

podmien("tools/check.py",
        '        _oznacz(post["id"], "deleted", "opinia usunieta")\n',
        '        _oznacz(post["id"], "deleted", "opinia usunieta")\n'
        '        try:\n'
        '            n = await asyncio.to_thread(unique_log.set_deleted,\n'
        '                                        unique_log.deleted_count())\n'
        '            print("   [usuniete]", n)\n'
        '        except Exception as e:\n'
        '            print("   [usuniete]", type(e).__name__, str(e)[:120])\n',
        "zapis licznika usunietych", 2)

(ROOT / "tools" / "fixkit" / "deleted_backfill.py").write_text(
    "# -*- coding: utf-8 -*-\nimport unique_log\n\n"
    "n = unique_log.set_deleted(unique_log.deleted_count())\n"
    "print('N10 ustawione na:', n)\n", encoding="utf-8")
zmiany += 1
print("  dodano: deleted_backfill.py")

print("\nzmian:", zmiany)
