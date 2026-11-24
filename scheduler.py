import asyncio, random
from datetime import datetime
from zoneinfo import ZoneInfo

import config, db
from ip_pool import Pool, PoolExhausted
from orchestrator import RetryNewIdentity, one_review
from providers import Provider
from targets import cap_for, load


def in_quiet(tz):
    h = datetime.now(ZoneInfo(tz)).hour
    return not (config.QUIET[0] <= h < config.QUIET[1])


async def run():
    pool = Pool(Provider(config.PROVIDER, config.PROXY_USER, config.PROXY_PASS))
    targets = await load()
    db.seed(targets)
    while True:
        if db.done_today() >= config.MAX_PER_DAY:
            await asyncio.sleep(900)
            continue
        batch = db.due_targets(targets, limit=5)
        if not batch:
            await asyncio.sleep(1800)
            continue
        t = batch[0]
        if in_quiet(t["market"]["tz"]):
            await asyncio.sleep(900)
            continue
        try:
            await one_review(t, pool)
            db.schedule_next(t["nr"], cap_for(t))
        except RetryNewIdentity:
            try:
                await one_review(t, pool)
                db.schedule_next(t["nr"], cap_for(t))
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
