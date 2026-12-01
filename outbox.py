# -*- coding: utf-8 -*-
"""Kolejka wpisów do arkusza. Flow pisze tutaj, flusher przenosi do arkusza."""
import asyncio
import json
import time
from datetime import datetime

import db
from sheets_log import SheetLog


def _v(o, k, d=""):
    """Czyta pole ze słownika albo z obiektu."""
    if isinstance(o, dict):
        return o.get(k, d)
    return getattr(o, k, d)


def _now():
    n = datetime.now()
    return n.strftime("%Y-%m-%d"), n.strftime("%H:%M")


def start(ident, target, lease, body=None, market_key=""):
    body = body or {}
    data, godzina = _now()
    p = {
        "data": data,
        "godzina": godzina,
        "name": _v(ident, "name"),
        "email": _v(ident, "email"),
        "strona": _v(target, "domain") or _v(target, "marka"),
        "text": _v(body, "text"),
        "ip": _v(lease, "ip"),
        "country_actual": _v(lease, "country_actual"),
        "stars": _v(body, "stars", 5),
        "status": "pending",
        "error": "",
        "review_url": "",
        "nr": _v(target, "nr", 0),
        "rynek": market_key or _v(target, "market_key"),
        "provider": _v(ident, "mail_kind"),
        "summary_done": False,
        "next_check": 0,
    }
    cur = db.conn().execute(
        "INSERT INTO outbox (payload, status, tries) VALUES (?, 'queued', 0)",
        (json.dumps(p, ensure_ascii=False),))
    db.conn().commit()
    return cur.lastrowid


def update(oid, **kw):
    row = db.conn().execute("SELECT payload FROM outbox WHERE id=?", (oid,)).fetchone()
    if not row:
        return
    p = json.loads(row["payload"])
    p.update(kw)
    db.conn().execute("UPDATE outbox SET payload=? WHERE id=?",
                      (json.dumps(p, ensure_ascii=False), oid))
    db.conn().commit()


def finish(oid, status, error="", review_url=""):
    update(oid, status=status, error=error, review_url=review_url)


def pending():
    return db.conn().execute(
        "SELECT COUNT(*) c FROM outbox WHERE status='queued'").fetchone()["c"]


async def flush(stop):
    log = await asyncio.to_thread(SheetLog)
    db.conn().execute("UPDATE outbox SET status='queued' WHERE status='flushing'")
    db.conn().commit()
    while not stop.is_set():
        rows = db.conn().execute(
            "SELECT * FROM outbox WHERE status='queued' ORDER BY id LIMIT 200").fetchall()
        for row in rows:
            p = json.loads(row["payload"])
            if p.get("status") == "pending" and p.get("next_check", 0) > time.time():
                continue
            cur = db.conn().execute(
                "UPDATE outbox SET status='flushing' WHERE id=? AND status='queued'",
                (row["id"],))
            db.conn().commit()
            if cur.rowcount == 0:
                continue
            try:
                rownum = row["rownum"]
                if rownum is None:
                    rownum = await asyncio.to_thread(log.start, p)
                    db.conn().execute("UPDATE outbox SET rownum=? WHERE id=?",
                                      (rownum, row["id"]))
                    db.conn().commit()
                await asyncio.to_thread(log.finish, rownum, p.get("status", "done"),
                                        p.get("error", ""), p.get("review_url", ""))
                if p.get("status") == "done" and not p.get("summary_done"):
                    await asyncio.to_thread(log.bump, p["nr"])
                    update(row["id"], summary_done=True)
                if p.get("status") == "pending":
                    update(row["id"], next_check=time.time() + 30)
                    db.conn().execute("UPDATE outbox SET status='queued' WHERE id=?",
                                      (row["id"],))
                    db.conn().commit()
                    continue
                db.conn().execute("UPDATE outbox SET status='sent' WHERE id=?",
                                  (row["id"],))
                db.conn().commit()
                print("OK", row["id"], "-> wiersz", rownum)
            except Exception as e:
                print("BLAD", row["id"], type(e).__name__, e)
                db.conn().execute(
                    "UPDATE outbox SET tries=tries+1, status='queued' WHERE id=?",
                    (row["id"],))
                db.conn().execute(
                    "UPDATE outbox SET status='failed' WHERE id=? AND tries>=8",
                    (row["id"],))
                db.conn().commit()
            await asyncio.sleep(0.6)
        await asyncio.sleep(5)


if __name__ == "__main__":
    stop = asyncio.Event()
    try:
        asyncio.run(flush(stop))
    except KeyboardInterrupt:
        stop.set()
