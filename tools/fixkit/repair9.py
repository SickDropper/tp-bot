# -*- coding: utf-8 -*-
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
zmiany = 0


def podmien(path, old, new, tag):
    global zmiany
    p = ROOT / path
    s = p.read_text(encoding="utf-8")
    if old not in s:
        print("  pomijaj (brak bloku):", tag)
        return
    p.write_text(s.replace(old, new, 1), encoding="utf-8")
    zmiany += 1
    print("  poprawiono:", tag)


# 1. przesuwanie terminu zamiast natychmiastowej powtorki
podmien("db.py",
        "def verify_due(limit=3):",
        "def verify_delay(vq_id, hours):\n"
        "    due = (datetime.now(timezone.utc) + timedelta(hours=hours)).isoformat()\n"
        "    conn().execute(\"UPDATE verify_queue SET due_at=? WHERE id=?\", (due, vq_id))\n"
        "    conn().commit()\n\n\n"
        "def verify_due(limit=3):",
        "verify_delay")

# 2. brak maila: widoczna -> done, inaczej odstep i wiecej prob
podmien("verify.py",
        "MAX_PROB = 5",
        "MAX_PROB = 8",
        "MAX_PROB")

podmien("verify.py",
        '    if not linki:\n'
        '        if vq["tries"] >= MAX_PROB:\n'
        '            db.verify_set(vq["id"], "failed", "brak linku")\n'
        '        else:\n'
        '            db.verify_set(vq["id"], "wait", "brak linku, powtórka")\n'
        '        return',
        '    if not linki:\n'
        '        stan = db.conn().execute("SELECT state FROM posts WHERE id=?",\n'
        '                                 (vq["post_id"],)).fetchone()\n'
        '        if stan and stan["state"] == "visible":\n'
        '            db.verify_set(vq["id"], "done", "bez maila, opinia widoczna")\n'
        '            db.conn().execute("UPDATE identities SET verify_state=\'done\',"\n'
        '                              " verify_at=? WHERE id=?", (db.now(), row["id"]))\n'
        '            db.conn().commit()\n'
        '            return\n'
        '        if vq["tries"] >= MAX_PROB:\n'
        '            db.verify_set(vq["id"], "failed", "brak linku")\n'
        '        else:\n'
        '            db.verify_delay(vq["id"], 2 ** min(vq["tries"], 3))\n'
        '            db.verify_set(vq["id"], "wait", "brak linku, powtórka")\n'
        '        return',
        "verify backoff")

# 3. foldery: tylko te, ktore istnieja w Outlooku
podmien("verify.py",
        'for folder in ("INBOX", \'"Junk Email"\', \'"Junk"\', \'"Spam"\'):',
        'for folder in ("INBOX", \'"Junk"\', \'"Spam"\', \'"Archive"\'):',
        "foldery")

print("\nzmian:", zmiany)
