# -*- coding: utf-8 -*-
"""Reczne uruchomienie jednej opinii przygotowawczej.

python -m tools.preptest
python -m tools.preptest --nr 1
python -m tools.preptest --id <id konta>
"""
import argparse
import asyncio

import browser, config, db, prep
from ip_pool import Pool
from providers import Provider
from targets import load


def _rozdanie():
    for r in db.conn().execute(
            "SELECT target_nr, COUNT(*) n FROM identities WHERE state='warm'"
            " AND COALESCE(prep_count,0)=0 GROUP BY target_nr ORDER BY target_nr"):
        print("   target", r["target_nr"], "->", r["n"], "konta")


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nr", type=int)
    ap.add_argument("--id")
    a = ap.parse_args()

    if a.id:
        row = db.conn().execute("SELECT * FROM identities WHERE id=?",
                                (a.id,)).fetchone()
        rows = [row] if row else []
    elif a.nr:
        rows = db.conn().execute(
            "SELECT * FROM identities WHERE state='warm' AND target_nr=?"
            " AND COALESCE(prep_count,0)=0 ORDER BY ready_at", (a.nr,)).fetchall()
    else:
        rows = db.prep_ready(8)

    if not rows:
        print("brak konta gotowego do prepa"
              + (" dla targetu " + str(a.nr) if a.nr else ""))
        print("stan puli warm:")
        _rozdanie()
        raise SystemExit(1)

    targets = await load()
    pool = Pool(Provider(config.PROVIDER, config.PROXY_USER, config.PROXY_PASS))
    try:
        for row in rows:
            t = next((x for x in targets if x["nr"] == row["target_nr"]), None)
            if not t:
                print("brak targetu", row["target_nr"], "w arkuszu - pomijam")
                continue
            print("prep dla", row["email"], "| target", t["nr"], "|", t["domain"])
            try:
                print("OK", await prep.run_one(row, t["market"], pool, t))
            except Exception as e:
                print("PADL", type(e).__name__, str(e)[:160])
            return
    finally:
        await browser.shutdown()


if __name__ == "__main__":
    asyncio.run(main())
