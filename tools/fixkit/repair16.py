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


podmien("db.py",
        '    _add_col(c, "seen", "tri", "TEXT")',
        '    _add_col(c, "seen", "tri", "TEXT")\n'
        '    _add_col(c, "seen", "burnt", "INTEGER DEFAULT 0")',
        "kolumna seen.burnt")

# usuniecie spala tekst na tej domenie, ale zwalnia go innym
podmien("db.py",
        '    drop_hash(nr, h)\n    conn().execute("DELETE FROM seen WHERE h=?", (h,))',
        '    drop_hash(nr, h)\n'
        '    conn().execute("UPDATE seen SET burnt=1 WHERE h=?", (h,))',
        "mark_deleted spala")

podmien("db.py",
        '            out[r["h"]] = {"sig": json.loads(r["sig"] or "[]"),\n'
        '                           "tri": json.loads(r["tri"] or "[]"),\n'
        '                           "open5": r["open5"]}\n'
        '        except Exception:\n'
        '            out[r["h"]] = {"sig": [], "tri": [], "open5": r["open5"]}',
        '            out[r["h"]] = {"sig": json.loads(r["sig"] or "[]"),\n'
        '                           "tri": json.loads(r["tri"] or "[]"),\n'
        '                           "open5": r["open5"], "nr": r["nr"],\n'
        '                           "burnt": r["burnt"] or 0}\n'
        '        except Exception:\n'
        '            out[r["h"]] = {"sig": [], "tri": [], "open5": r["open5"],\n'
        '                           "nr": r["nr"], "burnt": r["burnt"] or 0}',
        "seen zwraca nr i burnt")

podmien("content.py",
        "def pick(target, seen, recent=None, rnd=None, hist=None):",
        "def _wolny(h, seen, nr):\n"
        "    v = seen.get(h)\n"
        "    if v is None:\n"
        "        return True\n"
        "    if isinstance(v, dict) and v.get(\"burnt\"):\n"
        "        return v.get(\"nr\") != nr\n"
        "    return False\n\n\n"
        "def pick(target, seen, recent=None, rnd=None, hist=None):",
        "funkcja _wolny")

podmien("content.py",
        '    pula = [c for c in wpisy\n'
        '            if c["h"] not in seen and unique(c["text"], seen, tri_f, open_f)]\n'
        '    if not pula:\n'
        '        pula = [c for c in wpisy if c["h"] not in seen]\n'
        '    if not pula:\n'
        '        raise ContentExhausted(target["nr"])',
        '    pula = [c for c in wpisy\n'
        '            if _wolny(c["h"], seen, target["nr"])\n'
        '            and unique(c["text"], seen, tri_f, open_f)]\n'
        '    if not pula:\n'
        '        pula = [c for c in wpisy if _wolny(c["h"], seen, target["nr"])]\n'
        '    if not pula:\n'
        '        pula = [c for c in wpisy if c["h"] not in seen]\n'
        '    if not pula:\n'
        '        raise ContentExhausted(target["nr"])',
        "pick respektuje spalone")

print("\nzmian:", zmiany)
