# -*- coding: utf-8 -*-
import asyncio

import browser, config, db, verify
from ip_pool import Pool
from providers import Provider
from targets import load


async def main():
    targets = await load()
    pool = Pool(Provider(config.PROVIDER, config.PROXY_USER, config.PROXY_PASS))
    try:
        for vq in db.verify_due(3):
            row = db.conn().execute(
                "select * from identities where id=?", (vq["identity_id"],)).fetchone()
            if not row:
                print("brak konta", vq["id"])
                continue
            t = next((x for x in targets if x["nr"] == row["target_nr"]), None)
            if not t:
                print("brak targetu", vq["id"])
                continue
            print("proba:", vq["mail"], "post", vq["post_id"])
            await verify.run_one(vq, row, t["market"], pool)
    finally:
        await browser.shutdown()
    print("stany:", [dict(r) for r in db.conn().execute(
        "select id,state,note from verify_queue")])


asyncio.run(main())
