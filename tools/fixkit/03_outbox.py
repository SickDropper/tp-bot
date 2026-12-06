# -*- coding: utf-8 -*-
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
P = ROOT / "outbox.py"
s = P.read_text(encoding="utf-8")

if "def push(oid)" in s and "async def astart" in s:
    raise SystemExit("outbox.py: juz latany")


def sub(old, new, tag):
    global s
    if old not in s:
        raise SystemExit("BLOK: " + tag)
    s = s.replace(old, new, 1)


# push nie zalezy od statusu, zawsze domyka wiersz
sub('''        log.finish(rownum, p.get("status", "pending"), p.get("error", ""),
                   p.get("review_url", ""))
        if p.get("status", "pending") != "pending":
            with db.tx() as c:
                c.execute("UPDATE outbox SET status='sent' WHERE id=?", (oid,))''',
    '''        log.finish(rownum, p.get("status", "pending"), p.get("error", ""),
                   p.get("review_url", ""))
        with db.tx() as c:
            c.execute("UPDATE outbox SET status='sent' WHERE id=?", (oid,))''',
    "push sent")

# start: bez synchronicznego push, z created_at i kluczem idempotencji
sub('''    cur = db.conn().execute(
        "INSERT INTO outbox (payload, status, tries) VALUES (?, 'queued', 0)",
        (json.dumps(p, ensure_ascii=False),))
    db.conn().commit()
    oid = cur.lastrowid
    try:
        push(oid)
    except Exception as e:
        print("[sheet] push start:", type(e).__name__, str(e)[:120])
    return oid''',
    '''    key = str(p.get("nr")) + ":" + str(p.get("email")) + ":" + data
    cur = db.conn().execute(
        "INSERT OR IGNORE INTO outbox (payload, status, tries, created_at, key)"
        " VALUES (?, 'queued', 0, ?, ?)",
        (json.dumps(p, ensure_ascii=False), _now()[0], key))
    db.conn().commit()
    if cur.rowcount:
        return cur.lastrowid
    row = db.conn().execute("SELECT id FROM outbox WHERE key=?", (key,)).fetchone()
    return row["id"] if row else None''',
    "start")

# finish: bez synchronicznego push
sub('''    update(oid, **kw)
    try:
        push(oid)
    except Exception as e:
        print("[sheet] push finish:", type(e).__name__, str(e)[:120])''',
    '''    update(oid, **kw)
    with db.tx() as c:
        c.execute("UPDATE outbox SET status='queued' WHERE id=?", (oid,))''',
    "finish")

# usuwanie wyslanych po dacie
sub('''    conn().execute("DELETE FROM outbox WHERE status='sent' AND substr(payload,"
                   " instr(payload,'\\"data\\": \\"')+9, 10) < ?", (cut[:10],))''',
    '''    conn().execute("DELETE FROM outbox WHERE status='sent'"
                   " AND COALESCE(created_at,'') < ?", (cut[:10],))''',
    "prune")

# flusher: bledy nie zapętlają wiersza w nieskończoność
sub('''                with db.tx() as c:
                    c.execute("UPDATE outbox SET tries=tries+1 WHERE id=?", (row["id"],))
                    c.execute("UPDATE outbox SET status='failed'"
                              " WHERE id=? AND tries>=4", (row["id"],))''',
    '''                with db.tx() as c:
                    c.execute("UPDATE outbox SET tries=tries+1 WHERE id=?", (row["id"],))
                    c.execute("UPDATE outbox SET status='failed'"
                              " WHERE id=? AND tries>=6", (row["id"],))
                    c.execute("UPDATE outbox SET check_at=NULL WHERE 0")''',
    "flush")

P.write_text(s, encoding="utf-8")
print("outbox.py: kolejka bez blokowania, idempotencja, created_at")
