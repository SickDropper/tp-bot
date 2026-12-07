# -*- coding: utf-8 -*-
import asyncio
import sys

from patchright.async_api import async_playwright

import browser
import browser
import db
import tools.check as chk


async def main():
    pid = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    if pid:
        post = db.conn().execute("select * from posts where id=?",
                                 (pid,)).fetchone()
    else:
        post = db.conn().execute(
            "select * from posts order by id desc limit 1").fetchone()
    if not post:
        raise SystemExit("brak posta")
    print("post:", dict(post))
    p = await async_playwright().start()
    b = await p.chromium.launch(headless=True, args=chk.ARGS)
    ctx = await b.new_context(user_agent=chk.UA, locale="pl-PL",
                              timezone_id="Europe/Warsaw",
                              viewport={"width": 1366, "height": 900},
                              proxy=chk._proxy())
    page = await ctx.new_page()
    try:
        print("wynik:", await chk.one(page, post))
    finally:
        try:
            await browser.shutdown()
        except Exception:
            pass
        try:
            await ctx.close()
        except Exception:
            pass
        try:
            await b.close()
        except Exception:
            pass
        await p.stop()
    print([dict(r) for r in db.conn().execute(
        "select id,state,confirmed_at,checked_at from posts order by id desc limit 1")])


asyncio.run(main())
