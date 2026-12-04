import asyncio
import random
from datetime import datetime
from zoneinfo import ZoneInfo

import config, db
from ip_pool import Pool, PoolExhausted
from orchestrator import RetryNewIdentity, one_review
from providers import Provider
from targets import load


def outside_hours(tz):
    h = datetime.now(ZoneInfo(tz)).hour
    return not (config.QUIET[0] <= h < config.QUIET[1])


async def run():
    pool = Pool(Provider(config.PROVIDER, config.PROXY_USER, config.PROXY_PASS))
    targets = await load()
    db.seed(targets)
    db.prune_leases()
    while True:
        if db.posted_today() >= config.MAX_PER_DAY:
            await asyncio.sleep(600)
            continue
        batch = db.due_targets(targets, limit=5)
        if not batch:
            await asyncio.sleep(900)
            continue
        t = batch[0]
        if outside_hours(t["market"]["tz"]):
            await asyncio.sleep(600)
            continue
        try:
            await one_review(t, pool)
        except RetryNewIdentity:
            try:
                await one_review(t, pool)
            except Exception as e:
                print("druga proba padla", t["nr"], e)
                db.quarantine(t["nr"])
        except PoolExhausted:
            print("pula pusta", t["market"]["cc"])
            db.quarantine(t["nr"], 12)
        except Exception as e:
            print("blad", t["nr"], e)
            db.quarantine(t["nr"])
        await asyncio.sleep(random.uniform(*config.SPACING))


if __name__ == "__main__":
    asyncio.run(run())
