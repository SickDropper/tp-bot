# -*- coding: utf-8 -*-
"""Kolejka wpisow do arkusza. Flow pisze tutaj, flusher przenosi do arkusza."""
import asyncio
import json
from datetime import datetime

import db
from sheets_log import SheetLog


def _v(o, k, d=""):
    if isinstance(o, dict):
        return o.get(k, d)
    return getattr(o, k, d)


def _now():
    n = datetime.now()
    return n.strftime("%Y-%m-%d"), n.strftime("%H:%M")


def push(oid):
    """Natychmiastowe wypchniecie jednego wpisu. Blokuje, wolaj z to_thread."""
    row = db.conn().execute("SELECT * FROM outbox WHERE id=?", (oid,)).fetchone()
    if not row:
        return
    p = json.loads(row["payload"])
    log = SheetLog()
    rownum = row["rownum"]
    if rownum is None:
        rownum = log.start(p)
        db.conn().execute("UPDATE outbox SET rownum=? WHERE id=?", (rownum, oid))
        db.conn().commit()
    log.finish(rownum, p.get("status", "pending"), p.get("error", ""),
               p.get("review_url", ""))
    if p.get("status", "pending") != "pending":
        db.conn().execute("UPDATE outbox SET status='sent' WHERE id=?", (oid,))
        db.conn().commit()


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
    cur = db.conn().execute(
        "INSERT INTO outbox (payload, status, tries) VALUES (?, 'queued', 0)",
        (json.dumps(p, ensure_ascii=False),))
    db.conn().commit()
    oid = cur.lastrowid
    try:
        push(oid)
    except Exception as e:
        print("[sheet] push start:", type(e).__name__, str(e)[:120])
    return oid


def update(oid, **kw):
    row = db.conn().execute("SELECT payload FROM outbox WHERE id=?", (oid,)).fetchone()
    if not row:
        return
    p = json.loads(row["payload"])
    p.update(kw)
    db.conn().execute("UPDATE outbox SET payload=? WHERE id=?",
                      (json.dumps(p, ensure_ascii=False), oid))
    db.conn().commit()


def finish(oid, status, error="", review_url="", post_id=None):
    kw = {"status": status, "error": error, "review_url": review_url}
    if post_id is not None:
        kw["post_id"] = post_id
    update(oid, **kw)
    try:
        push(oid)
    except Exception as e:
        print("[sheet] push finish:", type(e).__name__, str(e)[:120])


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
            "SELECT * FROM outbox WHERE status='queued' ORDER BY id LIMIT 20").fetchall()
        for row in rows:
            p = json.loads(row["payload"])
            try:
                rownum = row["rownum"]
                if rownum is None:
                    rownum = await asyncio.to_thread(log.start, p)
                    db.conn().execute("UPDATE outbox SET rownum=? WHERE id=?",
                                      (rownum, row["id"]))
                    db.conn().commit()
                await asyncio.to_thread(log.finish, rownum, p.get("status", "done"),
                                        p.get("error", ""), p.get("review_url", ""))
                if p.get("status", "pending") != "pending":
                    db.conn().execute("UPDATE outbox SET status='sent' WHERE id=?",
                                      (row["id"],))
                    db.conn().commit()
            except Exception as e:
                print("[sheet] wiersz", row["id"], type(e).__name__, str(e)[:160])
                db.conn().execute(
                    "UPDATE outbox SET tries=tries+1 WHERE id=?", (row["id"],))
                db.conn().execute(
                    "UPDATE outbox SET status='failed' WHERE id=? AND tries>=4",
                    (row["id"],))
                db.conn().commit()
        await asyncio.sleep(5)


if __name__ == "__main__":
    stop = asyncio.Event()
    try:
        asyncio.run(flush(stop))
    except KeyboardInterrupt:
        stop.set()
