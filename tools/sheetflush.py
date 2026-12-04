# -*- coding: utf-8 -*-
"""Jednorazowe wypchniecie kolejki outbox do arkusza."""
import asyncio
import json

import db
from sheets_log import SheetLog


async def main():
    log = await asyncio.to_thread(SheetLog)
    rows = db.conn().execute(
        "SELECT * FROM outbox WHERE status='queued' ORDER BY id").fetchall()
    print("do wypchniecia:", len(rows))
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
            print("OK", row["id"], "-> wiersz", rownum)
        except Exception as e:
            print("BLAD", row["id"], type(e).__name__, str(e)[:200])


asyncio.run(main())
