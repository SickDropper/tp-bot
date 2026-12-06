# -*- coding: utf-8 -*-
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
P = ROOT / "tools" / "check.py"
s = P.read_text(encoding="utf-8")

if "oczekuje" in s:
    raise SystemExit("check.py: juz latany")


def sub(old, new, tag):
    global s
    if old not in s:
        raise SystemExit("BLOK: " + tag)
    s = s.replace(old, new, 1)


# potwierdzona opinia tez wraca do kontroli
sub('''                rows = db.conn().execute(
                    "SELECT * FROM posts WHERE state='posted'"
                    " ORDER BY check_at LIMIT ?", (a.limit,)).fetchall()''',
    '''                rows = db.conn().execute(
                    "SELECT * FROM posts WHERE state IN ('posted','visible')"
                    " ORDER BY check_at LIMIT ?", (a.limit,)).fetchall()''',
    "once query")

# stan oczekiwania != widocznosc
sub('''    if "trustpilot" in tresc or "recenzj" in tresc or "opini" in tresc:
        db.mark_visible(post["nr"], post["id"])
        _oznacz(post["id"], "done", "")
        return "widoczna"

    return "retry"''',
    '''    if any(k in tresc for k in ("oczekuje na", "pending", "not yet published",
                                "w trakcie weryfikacji", "being verified")):
        nxt = (_now() + timedelta(hours=2)).isoformat(timespec="seconds")
        db.conn().execute("UPDATE posts SET check_at=? WHERE id=?",
                          (nxt, post["id"]))
        db.conn().commit()
        return "oczekuje"

    zaczep = " ".join(_pole(post["id"], ("text", "tresc")).lower().split())[:45]
    trafiona = bool(zaczep) and zaczep in tresc
    if trafiona or ("trustpilot" in tresc and "recenzj" in tresc):
        db.mark_visible(post["nr"], post["id"])
        if not post["confirmed_at"]:
            dni = random.randint(*config.RECHECK_DAYS)
            nxt = (_now() + timedelta(days=dni)).isoformat(timespec="seconds")
            db.conn().execute("UPDATE posts SET check_at=? WHERE id=?",
                              (nxt, post["id"]))
            db.conn().commit()
        _oznacz(post["id"], "done", "")
        return "widoczna"

    return "retry"''',
    "visible")

# po usunieciu: pozny recheck
sub('''        db.mark_deleted(post["nr"], post["h"], post["id"])
        _oznacz(post["id"], "deleted", "opinia usunieta")''',
    '''        db.mark_deleted(post["nr"], post["h"], post["id"])
        _oznacz(post["id"], "deleted", "opinia usunieta")
        nxt = (_now() + timedelta(days=config.RECHECK_DAYS[1])
               ).isoformat(timespec="seconds")
        db.conn().execute("UPDATE posts SET check_at=? WHERE id=?",
                          (nxt, post["id"]))
        db.conn().commit()''',
    "deleted recheck")

sub("import secrets", "import random\nimport secrets", "import")

P.write_text(s, encoding="utf-8")
print("check.py: pending != deleted, scisla widocznosc, pozne rechecki")
