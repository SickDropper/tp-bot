# -*- coding: utf-8 -*-
"""Kolejka wpisow do arkusza. Flow pisze tutaj, flusher przenosi do arkusza."""
import asyncio
import json
import os
import time
from datetime import datetime

import config
import db
from sheets_log import SheetLog

LOCK = "data/sheet.lock"


def _v(o, k, d=""):
    if isinstance(o, dict):
        return o.get(k, d)
    return getattr(o, k, d)


def _now():
    n = datetime.now()
    return n.strftime("%Y-%m-%d"), n.strftime("%H:%M")


def _lock(timeout=20.0):
    os.makedirs("data", exist_ok=True)
    koniec = time.time() + timeout
    while True:
        try:
            os.close(os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            return
        except FileExistsError:
            try:
                if time.time() - os.path.getmtime(LOCK) > 180:
                    os.remove(LOCK)
                    continue
            except Exception:
                pass
            if time.time() > koniec:
                raise RuntimeError("blokada arkusza")
            time.sleep(0.2)


def _unlock():
    try:
        os.remove(LOCK)
    except Exception:
        pass


def _payload(oid):
    row = db.conn().execute("SELECT payload FROM outbox WHERE id=?", (oid,)).fetchone()
    return json.loads(row["payload"]) if row else None


def _reserve(oid, log):
    """Numer wiersza: zapisany, albo nowy ponad arkuszem i ponad MAX(rownum)."""
    with db.tx() as c:
        row = c.execute("SELECT rownum FROM outbox WHERE id=?", (oid,)).fetchone()
        if row and row["rownum"]:
            return row["rownum"]
        m = c.execute("SELECT COALESCE(MAX(rownum),0) m FROM outbox").fetchone()["m"]
        n = max(log.last_used() + 1, m + 1, config.FIRST_ROW)
        c.execute("UPDATE outbox SET rownum=? WHERE id=?", (n, oid))
        return n


def _bump(oid, log):
    with db.tx() as c:
        m = c.execute("SELECT COALESCE(MAX(rownum),0) m FROM outbox").fetchone()["m"]
        n = max(log.last_used() + 1, m + 1, config.FIRST_ROW)
        c.execute("UPDATE outbox SET rownum=? WHERE id=?", (n, oid))
        return n


def _zgodne(log, n, p):
    row = log.read_row(n)
    if not row:
        return False
    f = (row[5] if len(row) > 5 else "").strip()
    d = (row[3] if len(row) > 3 else "").strip().lower()
    tekst = (p.get("text") or "").strip()
    mail = (p.get("email") or "").strip().lower()
    if not tekst:
        return d == mail
    return f[:30] == tekst[:30] and d == mail


def push(oid):
    """Wypchniecie jednego wpisu. Blokuje, wolaj z to_thread."""
    log = SheetLog()
    _lock()
    try:
        p = _payload(oid)
        if not p:
            return
        rownum = _reserve(oid, log)
        ok = False
        for _ in range(4):
            log.start(p, rownum)
            if _zgodne(log, rownum, p):
                ok = True
                break
            rownum = _bump(oid, log)
        if not ok:
            raise RuntimeError("wiersz nie zapisal sie, numer " + str(rownum))
        log.finish(rownum, p.get("status", "pending"), p.get("error", ""),
                   p.get("review_url", ""))
        with db.tx() as c:
            c.execute("UPDATE outbox SET status='sent' WHERE id=?", (oid,))
    finally:
        _unlock()


def start(ident, target, lease, body=None, market_key=""):
    body = body or {}
    data, godzina = _now()
    p = {
        "data": data,
        "godzina": godzina,
        "name": _v(ident, "name"),
        "email": _v(ident, "email"),
        "strona": _v(target, "marka") or _v(target, "domain"),
        "text": _v(body, "text"),
        "ip": _v(lease, "ip"),
        "country_actual": market_key or _v(lease, "country_actual") or _v(lease, "cc"),
        "stars": _v(body, "stars", 5),
        "provider": _v(ident, "mail_kind"),
        "status": "pending",
        "error": "",
        "review_url": "",
        "post_id": None,
        "nr": _v(target, "nr", 0),
        "rynek": market_key or _v(target, "market_key"),
    }
    key = str(p.get("nr")) + ":" + str(p.get("email")) + ":" + data
    cur = db.conn().execute(
        "INSERT OR IGNORE INTO outbox (payload, status, tries, created_at, key)"
        " VALUES (?, 'queued', 0, ?, ?)",
        (json.dumps(p, ensure_ascii=False), _now()[0], key))
    db.conn().commit()
    if cur.rowcount:
        return cur.lastrowid
    row = db.conn().execute("SELECT id FROM outbox WHERE key=?", (key,)).fetchone()
    return row["id"] if row else None


def update(oid, **kw):
    with db.tx() as c:
        row = c.execute("SELECT payload FROM outbox WHERE id=?", (oid,)).fetchone()
        if not row:
            return
        p = json.loads(row["payload"])
        p.update(kw)
        c.execute("UPDATE outbox SET payload=? WHERE id=?",
                  (json.dumps(p, ensure_ascii=False), oid))


def finish(oid, status, error="", review_url="", post_id=None):
    kw = {"status": status, "error": error, "review_url": review_url}
    if post_id is not None:
        kw["post_id"] = post_id
    update(oid, **kw)
    with db.tx() as c:
        c.execute("UPDATE outbox SET status='queued' WHERE id=?", (oid,))


def pending():
    return db.conn().execute(
        "SELECT COUNT(*) c FROM outbox WHERE status='queued'").fetchone()["c"]


async def flush(stop):
    log = None
    while not stop.is_set():
        if log is None:
            try:
                log = await asyncio.to_thread(SheetLog)
                print("[sheet] polaczono z arkuszem")
            except Exception as e:
                print("[sheet] brak polaczenia:", type(e).__name__, str(e)[:160])
                await asyncio.sleep(20)
                continue

        rows = db.conn().execute(
            "SELECT id FROM outbox WHERE status='queued' ORDER BY id LIMIT 20").fetchall()
        for row in rows:
            try:
                await asyncio.to_thread(push, row["id"])
            except Exception as e:
                print("[sheet] wiersz", row["id"], type(e).__name__, str(e)[:160])
                with db.tx() as c:
                    c.execute("UPDATE outbox SET tries=tries+1 WHERE id=?", (row["id"],))
                    c.execute("UPDATE outbox SET status='failed'"
                              " WHERE id=? AND tries>=6", (row["id"],))
        await asyncio.sleep(5)


if __name__ == "__main__":
    stop = asyncio.Event()
    try:
        asyncio.run(flush(stop))
    except KeyboardInterrupt:
        stop.set()
