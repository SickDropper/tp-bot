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


podmien("tools/check.py",
        '    if kod in (404, 410) or "page not found" in tytul or "nie znaleziono" in tresc:',
        '    brak = ("404", "ups!", "nie znaleziono", "nie została znaleziona",\n'
        '            "page not found", "strona, której szukasz", "not found")\n'
        '    if kod in (404, 410) or any(k in tresc or k in tytul for k in brak):',
        "404 miekkie")

podmien("tools/check.py",
        '    if trafiona or ("trustpilot" in tresc and "recenzj" in tresc):',
        '    mocne = any(k in tresc for k in ("data doświadczenia", "zweryfikowana",\n'
        '                                     "przydatna", "udostępnij", "oznacz jako"))\n'
        '    if trafiona or mocne:',
        "widocznosc scisla")

(ROOT / "tools" / "fixkit" / "reset_post17.py").write_text(
    "# -*- coding: utf-8 -*-\n"
    "import db\n\n"
    "c = db.conn()\n"
    "c.execute(\"UPDATE posts SET state='posted', confirmed_at=NULL, checked_at=NULL,\"\n"
    "          \" check_at=? WHERE id=17\", (db.now(),))\n"
    "c.execute(\"UPDATE targets_state SET done_count=0, next_due_at=? WHERE nr=1\",\n"
    "          (db.now(),))\n"
    "c.execute(\"DELETE FROM reviews WHERE id=(SELECT MAX(id) FROM reviews WHERE nr=1)\")\n"
    "c.execute(\"UPDATE verify_queue SET state='wait', tries=3 WHERE id=1\")\n"
    "c.commit()\n"
    "print('post 17 przywrocony do posted, done_count=0')\n", encoding="utf-8")
zmiany += 1
print("  dodano: reset_post17.py")

print("\nzmian:", zmiany)
