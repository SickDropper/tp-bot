# -*- coding: utf-8 -*-
from pathlib import Path

p = Path("db.py")
s = p.read_text(encoding="utf-8")

s = s.replace(
    '"SELECT * FROM identities WHERE state=\'warm\' AND cc=? AND ready_at<=?"\n'
    '        " ORDER BY ready_at LIMIT 1", (cc, now())).fetchone()',
    '"SELECT * FROM identities WHERE state=\'warm\' AND cc=? AND ready_at<=?"\n'
    '        " AND COALESCE(warm_sessions,0)>=?"\n'
    '        " ORDER BY ready_at LIMIT 1",\n'
    '        (cc, now(), config.WARM_BROWSE_MIN)).fetchone()')

if "def warm_browsed" not in s:
    s += '''

def warm_browse_candidate(gap_h=6):
    cut = (datetime.now(timezone.utc) - timedelta(hours=gap_h)).isoformat()
    return conn().execute(
        "SELECT * FROM identities WHERE state='warm'"
        " AND COALESCE(warm_sessions,0)<?"
        " AND (warm_last_at IS NULL OR warm_last_at<=?)"
        " ORDER BY COALESCE(warm_last_at,'') LIMIT 1",
        (config.WARM_BROWSE_MIN, cut)).fetchone()


def warm_browsed(ident_id):
    conn().execute("UPDATE identities SET warm_sessions=COALESCE(warm_sessions,0)+1,"
                   " warm_last_at=? WHERE id=?", (now(), ident_id))
    conn().commit()


def verify_add(identity_id, post_id, mail, url):
    due = (datetime.now(timezone.utc)
           + timedelta(hours=random.uniform(*config.VERIFY_DELAY_H))).isoformat()
    conn().execute(
        "INSERT INTO verify_queue(identity_id,post_id,mail,url,created_at,due_at)"
        " VALUES(?,?,?,?,?,?)", (identity_id, post_id, mail, url, now(), due))
    conn().commit()


def verify_due(limit=3):
    return conn().execute(
        "SELECT * FROM verify_queue WHERE state='wait' AND due_at<=?"
        " ORDER BY due_at LIMIT ?", (now(), limit)).fetchall()


def verify_set(vq_id, state, note=""):
    conn().execute("UPDATE verify_queue SET state=?, note=?, tries=tries+1"
                   " WHERE id=?", (state, note, vq_id))
    conn().commit()


def prune_used(keep_days=3):
    """Profile kont uzytych, bez oczekujacej weryfikacji."""
    cut = (datetime.now(timezone.utc) - timedelta(days=keep_days)).isoformat()
    rows = conn().execute(
        "SELECT id FROM identities WHERE state='used' AND created_at<?"
        " AND id NOT IN (SELECT identity_id FROM verify_queue WHERE state='wait')",
        (cut,)).fetchall()
    return [r["id"] for r in rows]
'''
    p.write_text(s, encoding="utf-8")
    print("db.py: bramka sesji, verify_*, prune_used")
else:
    print("db.py: juz jest")
